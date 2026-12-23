import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import unittest
from threading import Event
from unittest.mock import Mock, patch

import main
from actions import execute, validate


class Tests(unittest.TestCase):
    def test_bounds(self):
        for a in [
            dict(action="click", x=True, y=0),
            dict(action="click", x=800, y=0),
            dict(action="scroll", dx=0, dy=99),
            dict(action="type_text", text="a\n"),
            dict(action="press_hotkey", keys=["unknown"]),
        ]:
            with self.assertRaises(ValueError):
                validate(a, (800, 600), False)

    def test_guide(self):
        with self.assertRaises(KeyError):
            validate(dict(action="click", x=1, y=2), (800, 600), True)

    def test_drag_stop(self):
        c = Mock()
        stop = Event()
        c.mouse.press.side_effect = lambda *_: stop.set()
        with self.assertRaises(InterruptedError):
            execute(c, dict(action="drag", x1=1, y1=2, x2=3, y2=4), 0, stop)
        c.mouse.release.assert_called_once()

    def test_ui(self):
        app = main.QApplication.instance() or main.QApplication([])
        with patch.object(main, "Controls"):
            bar = main.App()
            bar.show()
            size = bar.dimensions()
            bar.target = bar.controls.foreground()
            for a in [
                dict(action="note", text="Here", x=10, y=20),
                dict(action="circle", x=1, y=2, r=4),
                *[dict(action=k, x1=3, y1=4, x2=5, y2=6) for k in ("box", "arrow")],
            ]:
                bar.overlay.draw(a, size)
                app.processEvents()
                self.assertFalse(bar.overlay.grab().isNull())
            bar.guide = False
            bar.history = []
            bar.run = Mock()
            click = (size, dict(action="click", x=10, y=600))
            bar.receive(bar.job, click)
            self.assertIsNotNone(bar.pending)
            bar.run.assert_not_called()
            bar.halt()
            bar.receive(bar.job, click)
            bar.approve()
            bar.run.assert_not_called()
            bar.close()

    def test_actions(self):
        for op, args in [
            ("click", dict(x=1, y=2)),
            ("right_click", dict(x=5, y=2)),
            ("double_click", dict(x=2, y=3)),
            ("move_mouse", dict(x=2, y=3)),
            ("drag", dict(x1=0, y1=1, x2=3, y2=4)),
            ("press_hotkey", dict(keys=["ctrl", "a"])),
            ("type_text", dict(text="Hi")),
            ("scroll", dict(dx=1, dy=2)),
        ]:
            a = validate(dict(action=op, **args), (100, 100), False)
            if op == "scroll":
                a["cursor"] = (30, 40)
            c = Mock()
            event = Mock()
            event.wait.return_value = False
            execute(c, a, 0.1, event)
            if op == "double_click":
                self.assertEqual(c.mouse.click.call_count, 2)
            if op == "type_text":
                self.assertEqual(c.keyboard.release.call_count, 2)
            if op == "drag":
                self.assertEqual(c.mouse.position, (3, 4))

    def test_offline_commands(self):
        from offline import CommandError, parse

        size = (1280, 720)
        for guide, examples in [
            (
                True,
                [
                    "circle center",
                    "box center",
                    "arrow center",
                    "note Hello",
                    "circle 1 2 5",
                    "box 10 30 40 50",
                ],
            ),
            (
                False,
                [
                    "type Hello",
                    "press ctrl+a",
                    "click center",
                    "double click 5 6",
                    "right click 2 3",
                    "move mouse 5 8",
                    "drag 1 2 3 4",
                    "scroll down 2",
                ],
            ),
        ]:
            for example in examples:
                validate(parse(example, size, guide), size, guide)
        with self.assertRaises(CommandError):
            parse("click 20 20", size, True)
        self.assertEqual(parse("type Hello", size, False)["text"], "Hello")

    def test_reject_bad_hotkeys(self):
        for keys in (
            [],
            ["ctrl"],
            ["ctrl", "ctrl", "a"],
            ["del", "a"],
            ["a", "b"],
            [{}],
        ):
            with self.assertRaises(ValueError):
                validate(dict(action="press_hotkey", keys=keys), (100, 100), False)

    def test_focus_guard(self):
        from actions import FocusError

        c = Mock()
        c.foreground.return_value = 42
        with self.assertRaises(FocusError):
            execute(c, dict(action="type_text", text="Hi"), 0, Event(), target=43)
        c.keyboard.press.assert_not_called()

    def test_no_upload(self):
        import vision

        screen = Mock()
        for provider in ["OpenAI", "Gemini", "Local server"]:
            with self.assertRaises(vision.SetupError):
                vision.plan(
                    vision.Connection(provider, "test", "fake", False),
                    screen,
                    "task",
                    [],
                    True,
                    Event(),
                )
        screen.read.assert_not_called()
        self.assertNotIn("credential", repr(vision.Connection(key="credential")))

    def test_no_remote_local_endpoint(self):
        import vision

        with self.assertRaises(vision.SetupError):
            vision.Connection(
                "Local server", "test", "", True, "http://example.com/v1"
            ).check()

    def test_providers(self):
        import httpx

        import vision

        for provider, payload in [
            ("OpenAI", {"choices": [{"message": {"content": '{"action":"wait"}'}}]}),
            (
                "Gemini",
                {
                    "candidates": [
                        {"content": {"parts": [{"text": '{"action":"wait"}'}]}}
                    ]
                },
            ),
        ]:
            screen = Mock()
            screen.failed = False
            screen.read.return_value = ((1280, 720), "jpeg")
            with patch.object(
                httpx.AsyncClient,
                "post",
                return_value=httpx.Response(200, json=payload),
            ) as post:
                c = vision.Connection(provider, "test", "fake", True)
                self.assertEqual(
                    vision.plan(c, screen, "task", [], False, Event()),
                    ((1280, 720), {"action": "wait"}),
                )
                body = post.call_args.kwargs["json"]
                self.assertIn("1280", str(body))
                if provider == "OpenAI":
                    self.assertIs(body["store"], False)

    def test_late_response(self):
        import vision

        screen = Mock()
        cancel = Event()
        cancel.set()
        with self.assertRaises(InterruptedError):
            vision.plan(
                vision.Connection("OpenAI", "test", "fake", True),
                screen,
                "task",
                [],
                False,
                cancel,
            )
        screen.read.assert_not_called()

    def test_cancel_inflight(self):
        import asyncio

        import httpx

        import vision

        cancel = Event()

        async def blocked(*args, **kwargs):
            cancel.set()
            await asyncio.sleep(15)

        with patch.object(httpx.AsyncClient, "post", side_effect=blocked):
            with self.assertRaises(InterruptedError):
                asyncio.run(
                    vision.request(
                        vision.Connection("Gemini", "test", "fake", True),
                        "task",
                        "jpeg",
                        cancel,
                    )
                )

    def test_speech(self):
        from media import recognize

        token = Event()

        def emit(_, kind, text):
            if kind == "text":
                token.set()

        stream, rec = Mock(), Mock()
        stream.read.return_value = (bytes(3200), False)
        rec.AcceptWaveform.side_effect = [False, True]
        rec.PartialResult.return_value = '{"partial":"type"}'
        rec.Result.return_value = '{"text":"type hello"}'
        recognize(token, emit, stream, rec)
        self.assertEqual(stream.read.call_count, 2)

    def test_hooks_timeout_stops_both(self):
        from controls import start_hooks

        hooks = [Mock(), Mock()]
        gate = Event()
        hooks[0].wait.side_effect = gate.wait
        try:
            with self.assertRaises(RuntimeError):
                start_hooks(hooks, 0.015)
            for hook in hooks:
                hook.stop.assert_called_once()
        finally:
            gate.set()

    def test_voice_review_required(self):
        app = main.QApplication.instance() or main.QApplication([])
        with patch.object(main, "Controls"), patch.object(main, "Thread"):
            bar = main.App()
            bar.show()
            bar.connection = main.Connection("OpenAI", "test", "fake", True)
            bar.start = Mock()
            bar.run = Mock()
            bar.mic.click()
            token = bar.voice
            bar.hear(token, "ready", None)
            bar.hear(token, "partial", "the")
            self.assertEqual(bar.status.text(), "Listening")
            bar.hear(token, "text", "type surprise")
            self.assertFalse(bar.mic.isChecked())
            self.assertTrue(token.is_set())
            self.assertEqual(bar.draft, "type surprise")
            self.assertIsNone(bar.pending)
            bar.hear(token, "text", "next guess")
            self.assertEqual(bar.draft, "type surprise")
            bar.start.assert_not_called()
            bar.run.assert_not_called()
            bar.no.click()
            bar.yes.click()
            bar.start.assert_not_called()
            bar.mic.click()
            bar.hear(bar.voice, "text", "circle center")
            bar.yes.click()
            bar.start.assert_called_once_with("circle center")
            bar.run.assert_not_called()
            bar.halt()
            bar.close()
            app.processEvents()

    def test_text_stops_voice_and_stale_guesses(self):
        app = main.QApplication.instance() or main.QApplication([])
        with patch.object(main, "Controls"), patch.object(main, "Thread"):
            bar = main.App()
            bar.show()
            bar.mic.click()
            old = bar.voice
            bar.typebtn.click()
            self.assertTrue(old.is_set())
            self.assertFalse(bar.mic.isChecked())
            self.assertFalse(bar.panel.submit.isEnabled())
            bar.panel.edit.setText("circle center")
            bar.hear(old, "text", "type different")
            self.assertEqual(bar.panel.edit.text(), "circle center")
            self.assertIsNone(bar.draft)
            bar.halt()
            bar.close()
            app.processEvents()

    def test_mic_expiry_and_edit(self):
        app = main.QApplication.instance() or main.QApplication([])
        with patch.object(main, "Controls"), patch.object(main, "Thread"):
            bar = main.App()
            bar.show()
            bar.mic.click()
            bar.mic_deadline = 0
            bar.watch()
            self.assertTrue(bar.voice.is_set())
            self.assertIn("No clear command", bar.info.text())
            bar.mic.click()
            bar.hear(bar.voice, "text", "type hello")
            bar.typebtn.click()
            self.assertEqual(bar.panel.edit.text(), "type hello")
            self.assertFalse(bar.busy)
            bar.halt()
            bar.close()
            app.processEvents()

    def test_offline_help(self):
        from offline import parse

        for guide in (False, True):
            result = parse("hello!", (1366, 768), guide)
            self.assertEqual(result["action"], "done")
            self.assertIn("Offline", result["text"])

    def test_only_one_finished_phrase(self):
        from media import recognize

        stream, rec, emit = Mock(), Mock(), Mock()
        stream.read.return_value = (bytes(3200), False)
        rec.AcceptWaveform.side_effect = [False, True, True]
        rec.Result.return_value = '{"text":"circle center"}'
        token = Event()
        recognize(token, emit, stream, rec)
        self.assertEqual(
            [c.args[1] for c in emit.call_args_list],
            ["ready", "level", "level", "text"],
        )
        rec.PartialResult.assert_not_called()
