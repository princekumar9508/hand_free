"""GlideDesk front end. All widget mutations run on Qt's main thread."""

import os
import sys
from threading import Event, Lock, Thread
from time import monotonic

from PySide6.QtCore import QPoint, QRect, QTimer, Signal
from PySide6.QtWidgets import QApplication, QMessageBox

from actions import FocusError, describe, execute, validate
from bar import Bar, Prompt, Settings
from controls import Controls
from media import Overlay, listen
from offline import CommandError, parse
from vision import Connection, LiveScreen, SetupError, plan


class App(Bar):
    result = Signal(object, object)
    emergency = Signal()
    toggle = Signal()
    audio = Signal(object, str, object)

    def __init__(self):
        super().__init__()
        self.overlay = Overlay()
        self.job = Event()
        self.voice = Event()
        self.voice.set()
        self.busy = False
        self.pending = None
        self.draft = None
        self.panel = None
        self.stream = None
        self.serial = Lock()
        self.actor = None
        self.target = None
        self.result.connect(self.receive)
        self.audio.connect(self.hear)
        self.emergency.connect(self.halt)
        self.toggle.connect(self.flip)
        self.typebtn.clicked.connect(self.typed)
        self.settings.clicked.connect(self.configure)
        self.stop.pressed.connect(self.halt)
        self.quit.clicked.connect(QApplication.quit)
        self.no.clicked.connect(self.halt)
        self.yes.clicked.connect(self.review_click)
        self.mic.toggled.connect(self.listen)
        self.mode.currentIndexChanged.connect(self.halt)
        self.controls = Controls(self.override, self.kill, self.toggle.emit)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.watch)
        self.timer.start(40)
        try:
            self.connection = Connection.from_env()
            self.intro()
        except (SetupError, ValueError) as exc:
            self.connection = Connection()
            self.display("Paused", str(exc))

    def intro(self):
        self.settings.setText(self.connection.provider)
        if self.connection.provider == "Offline":
            self.display(
                "Paused",
                "Try Text → circle center. For AI screen guidance, click Offline to choose a provider.",
            )
        else:
            self.display(
                "Paused",
                "Ready  •  Click Text or Mic to start. Your full screen is shared during AI decisions.",
            )

    def watch(self):
        if not all(h.is_alive() for h in self.controls.hooks):
            self.halt()
            self.timer.stop()
            self.show()
            self.display("Paused", "Global controls unavailable. Restart GlideDesk.")
            for widget in (
                self.mic,
                self.settings,
                self.typebtn,
                self.mode,
                self.speed,
            ):
                widget.setDisabled(True)
        elif (self.busy or self.pending) and self.job.is_set():
            self.halt()
            self.display("Paused", "You took control. Enter a new command to continue.")
        elif self.mic.isChecked() and monotonic() >= self.mic_deadline:
            self.halt()
            self.pause(
                "No clear command received. Check the microphone, try again or use Text."
            )
        elif self.draft is not None or self.pending:
            seconds = self.expires - monotonic()
            if seconds <= 0:
                self.pause("Review expired. Nothing was sent.")
            else:
                self.remaining.setText(f"REVIEW   /   {int(seconds) + 1} s")

    def override(self, key=False):
        if self.busy or (key and self.pending):
            self.job.set()
            self.voice.set()

    def kill(self):
        self.job.set()
        self.voice.set()
        self.emergency.emit()

    def flip(self):
        self.halt()
        self.setVisible(not self.isVisible())

    def discard_stream(self):
        if self.stream:
            self.stream.close()
            self.stream = None

    def pause(self, msg=""):
        self.busy = False
        self.job.set()
        self.discard_stream()
        self.pending = None
        self.draft = None
        self.yes.setText("Approve once")
        self.task = ""
        self.history = []
        self.target = None
        self.overlay.hide()
        self.overlay.a = None
        self.display("Listening" if self.mic.isChecked() else "Paused", msg)

    def halt(self):
        self.job.set()
        self.voice.set()
        self.mic.setChecked(False)
        if self.panel:
            self.panel.reject()
        self.pause()

    def shutdown(self):
        self.halt()
        if self.actor:
            self.actor.join(timeout=1)
        self.controls.close()

    def show_panel(self, panel):
        self.panel = panel
        self.before_panel = self.controls.foreground()
        panel.adjustSize()
        area = self.screen().availableGeometry()
        panel.move(area.center() - panel.rect().center())
        panel.show()
        panel.raise_()
        panel.activateWindow()

    def typed(self):
        draft = self.draft
        # Closing the mic invalidates any queued recognizer signals before editing.
        self.halt()
        panel = Prompt(self.connection.provider, self.mode.currentIndex() == 0)
        if draft is not None:
            panel.edit.setText(draft)
            panel.edit.selectAll()

        def done(ok):
            self.panel = None
            self.controls.restore(self.before_panel)
            text = panel.edit.text().strip()
            panel.edit.clear()
            panel.deleteLater()
            if ok and text and self.isVisible():
                self.start(text, self.before_panel)

        panel.finished.connect(done)
        self.show_panel(panel)

    def configure(self):
        self.halt()
        panel = Settings(self.connection)

        def done(ok):
            self.panel = None
            self.controls.restore(self.before_panel)
            if ok:
                self.connection = panel.connection
            panel.key.clear()
            panel.deleteLater()
            self.intro()

        panel.finished.connect(done)
        self.show_panel(panel)

    def start(self, text, expected=None):
        self.pause()
        if self.panel or not self.isVisible() or not self.timer.isActive():
            return
        if len(QApplication.screens()) != 1:
            return self.pause("Use a single display for this session.")
        self.job = Event()
        self.expected = expected
        self.task = text
        self.guide = self.mode.currentIndex() == 0
        self.busy = True
        self.display("Acting")
        # Let the command panel unmap and the former target regain focus.
        token = self.job
        QTimer.singleShot(220, lambda: self.next_step() if not token.is_set() else None)

    def dimensions(self):
        size = self.screen().geometry().size()
        ratio = self.screen().devicePixelRatio()
        return round(size.width() * ratio), round(size.height() * ratio)

    def next_step(self):
        if self.job.is_set():
            return
        if len(self.history) >= 20:
            return self.pause("Step limit reached.")
        if self.connection.provider == "Offline":
            if self.history:
                return self.pause("Done  •  One approved action completed.")
            try:
                action = parse(self.task, self.dimensions(), self.guide)
            except CommandError as exc:
                return self.pause(str(exc))
            if action["action"] == "done":
                return self.pause(action["text"])
        if not self.guide:
            self.target = self.controls.foreground()
            if self.expected and self.target != self.expected:
                return self.pause("Focus changed while entering a command. Try again.")
            self.expected = None
            if not self.target or self.target == int(self.winId()):
                return self.pause(
                    "Focus the app you want to control before sending your command."
                )
        if self.connection.provider == "Offline":
            return self.receive(self.job, (self.dimensions(), action))
        if self.stream is None:
            self.stream = LiveScreen(self.job)
        self.run(
            plan,
            self.connection,
            self.stream,
            self.task,
            self.history.copy(),
            self.guide,
        )

    def run(self, fn, *args):
        token = self.job
        self.busy = True
        message = (
            f"Waiting for {self.connection.provider} • Step {len(self.history) + 1} of 20. Stop cancels the request."
            if fn is plan
            else "Running the approved action. Move the pointer to interrupt."
        )
        self.display("Acting", message)
        target = self.target

        def worker():
            try:
                if token.is_set():
                    return
                if fn is execute:
                    with self.serial:
                        value = execute(*args, token, target=target)
                else:
                    value = fn(*args, token)
            except (SetupError, FocusError) as exc:
                value = exc.with_traceback(None)
            except Exception:
                value = RuntimeError()
            if not token.is_set():
                self.result.emit(token, value)

        thread = Thread(target=worker, daemon=True)
        if fn is execute:
            self.actor = thread
        thread.start()

    def receive(self, token, value):
        if token is not self.job or token.is_set():
            return
        if isinstance(value, SetupError):
            return self.pause(str(value))
        if isinstance(value, FocusError):
            return self.pause("Window focus changed. Action canceled.")
        if isinstance(value, Exception):
            return self.pause("Action failed. Check display and input permissions.")
        if value is None:
            return self.next_step()
        try:
            size, a = value
            validate(a, size, self.guide)
        except (TypeError, KeyError, ValueError):
            return self.pause(
                "Invalid action. Check coordinates, key names and text length (160 max)."
            )
        op = a["action"]
        if op == "done":
            return self.pause(a["text"])
        if self.guide:
            self.pause("Guide  •  Stop clears the annotation.")
            self.overlay.draw(a, size)
            return
        if op == "wait":
            self.history.append(a)
            QTimer.singleShot(
                800, lambda: self.next_step() if not token.is_set() else None
            )
            return
        self.discard_stream()
        if size != self.dimensions() or self.controls.foreground() != self.target:
            return self.pause("Display or window changed. Please try again.")
        self.busy = False
        if op == "scroll":
            x, y = self.controls.mouse.position
            if self.blocked({"x": x, "y": y}):
                x, y = size[0] // 2, size[1] // 2
            a = dict(a, cursor=(x, y))
        self.expires = monotonic() + 20
        self.pending = (a, size)
        self.remaining.setText("REVIEW   /   20 s")
        self.display("Paused", describe(a), True)
        if self.blocked(a):
            return self.pause(
                "The target overlaps GlideDesk. Drag the bar away and retry."
            )
        if "x1" in a:
            self.overlay.draw(dict(a, action="arrow"), size)
        elif "x" in a or "cursor" in a:
            x, y = a["cursor"] if "cursor" in a else (a["x"], a["y"])
            self.overlay.draw(dict(action="circle", x=x, y=y, r=20), size)

    def blocked(self, a):
        ratio = self.screen().devicePixelRatio()

        def point(x, y):
            return QPoint(round(x / ratio), round(y / ratio))

        rect = self.geometry().adjusted(-2, -2, 2, 2)
        if "x1" in a:
            return rect.intersects(
                QRect(point(a["x1"], a["y1"]), point(a["x2"], a["y2"])).normalized()
            )
        if "cursor" in a:
            return rect.contains(point(*a["cursor"]))
        return "x" in a and rect.contains(point(a["x"], a["y"]))

    def review_click(self):
        if self.draft is not None:
            if monotonic() >= self.expires:
                return self.pause("Review expired. Nothing was sent.")
            self.start(self.draft)
            return
        self.approve()

    def approve(self):
        if not self.pending or self.job.is_set():
            return
        a, size = self.pending
        self.pending = None
        self.overlay.hide()
        self.overlay.a = None
        if monotonic() >= self.expires:
            return self.pause("Approval expired.")
        if (
            len(QApplication.screens()) != 1
            or size != self.dimensions()
            or self.blocked(a)
        ):
            return self.pause("Display or controls changed. Action canceled.")
        if (
            not self.target
            or self.controls.foreground() != self.target
            or self.isActiveWindow()
        ):
            return self.pause("Window focus changed. Action canceled.")
        self.history.append({k: v for k, v in a.items() if k != "cursor"})
        self.run(
            execute, self.controls, a, [0.11, 0.05, 0.018][self.speed.currentIndex()]
        )

    def listen(self, on):
        self.voice.set()
        self.wave.clear()
        self.pause()
        if on:
            if self.panel:
                self.panel.reject()
            self.voice = Event()
            self.mic_deadline = monotonic() + 30
            self.display(
                "Starting",
                "Opening the microphone. Wait for Listening before speaking.",
            )
            Thread(
                target=listen, args=(self.voice, self.audio.emit), daemon=True
            ).start()

    def hear(self, token, kind, v):
        if token is not self.voice or token.is_set():
            return
        if kind == "level":
            self.wave.feed(v)
        elif kind == "download":
            self.mic_deadline = monotonic() + 90
            self.display(
                "Setup",
                f"Downloading English speech recognition ({v} / 40 MB). Mic is off until ready.",
            )
        elif kind == "loading":
            self.mic_deadline = monotonic() + 30
            self.display(
                "Starting", "Loading speech recognition. Please wait for Listening."
            )
        elif kind == "ready":
            self.mic_deadline = monotonic() + 20
            self.display(
                "Listening",
                "Say one command, then pause. You can review it before sending.",
            )
        elif kind == "error":
            self.halt()
            self.pause(v)
        elif kind == "text" and v.strip():
            self.halt()
            if v.strip().lower() in ("stop", "cancel", "pause"):
                self.pause("Stopped. Microphone off.")
                return
            if len(v) > 160 or not v.isprintable():
                self.pause("Please try a shorter command or use Text.")
                return
            self.draft = v.strip()
            self.expires = monotonic() + 20
            self.remaining.setText("REVIEW   /   20 s")
            self.yes.setText("Send command")
            self.display(
                "Review",
                f"Mic off  •  Heard “{self.draft}”  •  Use Text to edit or Cancel to discard.",
                True,
            )


if __name__ == "__main__":
    if sys.platform.startswith("linux") and (
        os.getenv("XDG_SESSION_TYPE") == "wayland" or not os.getenv("DISPLAY")
    ):
        sys.exit("GlideDesk requires an Xorg desktop session. Select Xorg at login.")
    app = QApplication(sys.argv)
    app.setApplicationName("GlideDesk")
    app.setQuitOnLastWindowClosed(False)
    try:
        bar = App()
    except Exception as exc:
        print(
            f"Input controls failed to start ({type(exc).__name__}). Check desktop permissions.",
            flush=True,
        )
        QMessageBox.critical(
            None,
            "GlideDesk",
            f"Cannot start global input controls ({type(exc).__name__}). Check desktop permissions and use Windows or X11.",
        )
        sys.exit(1)
    bar.show()
    print(
        "GlideDesk is open. Click Text on the floating bar. Keep this window open.",
        flush=True,
    )
    app.aboutToQuit.connect(bar.shutdown)
    sys.exit(app.exec())
