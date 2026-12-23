"""Integration check. Always create a private Xvfb desktop before importing Qt or pynput."""

import base64
import io
import json
import os
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer


def exercise():
    from unittest.mock import patch

    from PIL import Image
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication, QLineEdit
    from Xlib import XK, X, display
    from Xlib.ext import xtest

    from main import App
    from vision import Connection

    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    editor = QLineEdit()
    editor.setGeometry(300, 400, 550, 48)
    editor.show()
    editor.activateWindow()
    bar = App()
    bar.show()
    display_conn = display.Display()

    def wait(ms):
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def until(cond):
        end = time.monotonic() + 6
        while not cond():
            if time.monotonic() > end:
                raise AssertionError(
                    (
                        bar.status.text(),
                        bar.info.text(),
                        bar.controls.foreground(),
                        int(editor.winId()),
                        editor.text(),
                    )
                )
            wait(50)

    def move(x, y):
        xtest.fake_input(display_conn, X.MotionNotify, x=x, y=y)
        display_conn.sync()

    def click(widget):
        # Pending state can be set before the X11 resize and Qt layout finish.
        until(lambda: widget.isVisible() and widget.isEnabled())
        wait(200)
        point = widget.mapToGlobal(widget.rect().center())
        move(point.x(), point.y())
        wait(90)
        assert widget.underMouse(), (widget.text(), point, widget.geometry())
        xtest.fake_input(display_conn, X.ButtonPress, 1)
        xtest.fake_input(display_conn, X.ButtonRelease, 1)
        display_conn.sync()
        wait(160)

    def key(name, pressed):
        xtest.fake_input(
            display_conn,
            X.KeyPress if pressed else X.KeyRelease,
            display_conn.keysym_to_keycode(XK.string_to_keysym(name)),
        )
        display_conn.sync()

    def command(text):
        click(bar.typebtn)
        assert bar.panel
        bar.panel.edit.setText(text)
        click(bar.panel.submit)

    calls = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            parts = body["messages"][0]["content"]
            raw = base64.b64decode(parts[1]["image_url"]["url"].split(",")[1])
            assert Image.open(io.BytesIO(raw)).size == (1366, 768)
            calls.append(True)
            action = [
                dict(action="wait"),
                dict(action="click", x=500, y=420),
                dict(action="type_text", text="Hello"),
                dict(action="done", text="Success"),
            ][len(calls) - 1]
            data = json.dumps(
                {"choices": [{"message": {"content": json.dumps(action)}}]}
            ).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        wait(750)
        command("circle center")
        until(bar.overlay.isVisible)
        wait(750)
        click(bar.stop)
        assert not bar.overlay.isVisible()
        print("PASS: guide, click-through and stop", flush=True)
        bar.mode.setCurrentIndex(1)

        def simulate_mic(token, emit):
            emit(token, "ready", None)
            emit(token, "text", "type unexpected")
            emit(token, "text", "type late")

        with patch("main.listen", simulate_mic):
            click(bar.mic)
            until(lambda: bar.draft is not None)
            assert bar.draft == "type unexpected" and not bar.mic.isChecked()
            assert not bar.pending and not editor.text() and not calls
            click(bar.no)
            assert not bar.draft and not editor.text()
            click(bar.mic)
            until(lambda: bar.draft is not None)
            click(bar.yes)
            until(lambda: bar.pending)
            assert not editor.text() and bar.yes.text() == "Approve once"
            click(bar.no)
            assert not editor.text()
        print(
            "PASS: mic draft, late speech rejection and separate desktop approval",
            flush=True,
        )
        command("type Hi there")
        until(lambda: bar.pending)
        assert not editor.text()
        click(bar.yes)
        until(lambda: not bar.busy and editor.text() == "Hi there")
        print(
            "PASS: typed command, target focus, approval and keyboard input", flush=True
        )
        click(bar.typebtn)
        bar.panel.edit.setText("press ctrl+a")
        key("Return", True)
        key("Return", False)
        until(lambda: bar.pending)
        click(bar.yes)
        until(lambda: not bar.busy and editor.selectedText() == "Hi there")
        print("PASS: hotkey", flush=True)
        editor.clear()
        bar.connection = Connection(
            "Local server",
            "mock",
            "",
            True,
            f"http://127.0.0.1:{server.server_port}/v1",
        )
        command("Use the editor")
        for op in ("click", "type_text"):
            until(lambda: bar.pending)
            assert bar.pending[0]["action"] == op
            click(bar.yes)
        until(lambda: bar.info.text() == "Success")
        assert editor.text() == "Hello" and len(calls) == 4
        print(
            "PASS: live capture, local HTTP vision loop, wait, click, type, completion",
            flush=True,
        )
        bar.connection = Connection()
        bar.speed.setCurrentIndex(0)
        command("type " + "p" * 80)
        until(lambda: bar.pending)
        click(bar.yes)
        until(lambda: "p" in editor.text())
        move(200, 201)
        until(lambda: not bar.busy)
        count = editor.text().count("p")
        wait(400)
        assert 0 < count < 80 and count == editor.text().count("p")
        print("PASS: mouse takeover during typing", flush=True)
        emergency = []
        bar.emergency.connect(lambda: emergency.append(True))
        command("type never")
        until(lambda: bar.pending)
        for _ in range(2):
            key("Escape", True)
            key("Escape", False)
            wait(50)
        until(lambda: not bar.pending)
        assert "never" not in editor.text() and emergency
        for expected in (False, True):
            key("Control_L", True)
            key("space", True)
            key("space", False)
            key("Control_L", False)
            until(lambda expected=expected: bar.isVisible() == expected)
        print("PASS: Esc cancellation and Ctrl+Space toggle", flush=True)
    finally:
        bar.shutdown()
        display_conn.close()
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    # Avoid sharing a user's X11 session or window manager settings.
    with tempfile.TemporaryDirectory() as folder:
        os.environ.update(
            HOME=folder,
            XDG_CONFIG_HOME=folder,
            QT_QPA_PLATFORM="xcb",
            PROVIDER="offline",
        )
        os.environ.pop("WAYLAND_DISPLAY", None)
        os.environ.pop("DBUS_SESSION_BUS_ADDRESS", None)
        number = str(220 + secrets.randbelow(5000))
        with subprocess.Popen(
            ["Xvfb", ":" + number, "-screen", "0", "1366x768x24", "-nolisten", "tcp"],
            stdout=subprocess.PIPE,
        ) as xvfb:
            try:
                time.sleep(0.6)
                if xvfb.poll() is not None:
                    raise RuntimeError("Isolated desktop failed")
                os.environ["DISPLAY"] = ":" + number
                wm = subprocess.Popen(["xfwm4", "--compositor=on"])
                try:
                    for _ in range(100):
                        if b"window id" in subprocess.check_output(
                            ["xprop", "-root", "_NET_SUPPORTING_WM_CHECK"]
                        ):
                            break
                        time.sleep(0.1)
                    time.sleep(0.4)
                    if wm.poll() is not None:
                        raise RuntimeError("xfwm4 did not start")
                    subprocess.run(
                        [
                            sys.executable,
                            "-c",
                            "from x11_smoke import exercise;exercise()",
                        ],
                        check=True,
                    )
                finally:
                    wm.terminate()
                    wm.wait(timeout=5)
            finally:
                xvfb.terminate()
