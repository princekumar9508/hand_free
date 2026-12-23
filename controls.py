"""Global input callbacks only cancel work and signal Qt. They never call the model."""

import sys
from collections import deque
from threading import Lock
from time import monotonic


class Controls:
    def __init__(self, pause, stop, toggle):
        from pynput import keyboard, mouse

        self.mouse = mouse.Controller()
        self.keyboard = keyboard.Controller()
        self.K = keyboard.Key
        self.B = mouse.Button
        self.expected = deque(maxlen=64)
        self.lock = Lock()
        self.last = -1
        self.ctrl = False
        if sys.platform == "win32":
            import ctypes

            self.foreground = ctypes.windll.user32.GetForegroundWindow
            self.foreground.restype = ctypes.c_void_p
        else:
            from Xlib.display import Display

            self.display = Display()
            self.active = self.display.intern_atom("_NET_ACTIVE_WINDOW")
            self.foreground = self._focus

        def press(key, injected=False):
            if injected:
                return
            if key == self.K.esc:
                now = monotonic()
                if now - self.last < 0.45:
                    stop()
                    self.last = -1
                    return
                self.last = now
            if self.match(str(key)):
                return
            pause(True)
            if key in (self.K.ctrl, self.K.ctrl_l, self.K.ctrl_r):
                self.ctrl = True
            if self.ctrl and key == self.K.space:
                toggle()

        def release(key, injected=False):
            if not injected and key in (self.K.ctrl, self.K.ctrl_l, self.K.ctrl_r):
                self.ctrl = False

        def move(x, y, injected=False):
            if not injected and not self.match((x, y)):
                pause(False)

        self.hooks = [
            keyboard.Listener(on_press=press, on_release=release),
            mouse.Listener(on_move=move),
        ]
        for hook in self.hooks:
            hook.start()
            hook.wait()

    def _focus(self):
        prop = self.display.screen().root.get_full_property(self.active, 0)
        if prop is not None and len(prop.value):
            return int(prop.value[0]) or None
        window = self.display.get_input_focus().focus
        return getattr(window, "id", None)

    def restore(self, target):
        """Return focus to the window that was active before our temporary dialog."""
        if not target:
            return
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.user32.SetForegroundWindow(ctypes.c_void_p(target))
        else:
            from Xlib import X, protocol

            event = protocol.event.ClientMessage(
                window=target,
                client_type=self.active,
                data=(32, [1, X.CurrentTime, 0, 0, 0]),
            )
            self.display.screen().root.send_event(
                event, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask
            )
            self.display.flush()

    def close(self):
        for hook in self.hooks:
            hook.stop()
        if hasattr(self, "display"):
            self.display.close()

    def match(self, value):
        with self.lock:
            while self.expected and self.expected[0][0] < monotonic():
                self.expected.popleft()
            for item in self.expected:
                if item[1] == value:
                    self.expected.remove(item)
                    return True
        return False

    def expect(self, value):
        # XTest motion and special key events lack the injected flag. Ordinary
        # XSendEvent text is already marked. Never mask Esc or unrelated input.
        if isinstance(value, tuple) or (
            sys.platform.startswith("linux") and value.startswith("Key.")
        ):
            with self.lock:
                self.expected.append((monotonic() + 0.12, value))
