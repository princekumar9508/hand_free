import array
import json
import math
import os
import sys
from threading import Lock
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget


def recognize(token, emit, stream, rec, frames=1600):
    emit(token, "ready", None)
    while not token.is_set():
        block, overflow = stream.read(frames)
        if token.is_set():
            return
        if overflow:
            raise RuntimeError("Audio overflow")
        data = bytes(block)
        emit(
            token,
            "level",
            min(7, max(map(abs, array.array("h", data)), default=0) // 900),
        )
        if rec.AcceptWaveform(data):
            text = json.loads(rec.Result()).get("text", "").strip()
            if text and not token.is_set():
                emit(token, "text", text)
                return


_model_lock = Lock()


def listen(token, emit):
    path = Path(os.getenv("VOSK_MODEL", Path(__file__).with_name("model")))
    if not (path / "am" / "final.mdl").is_file():
        if os.getenv("VOSK_MODEL"):
            emit(
                token,
                "error",
                "VOSK_MODEL does not contain a speech model. Check that folder.",
            )
            return
        from launch import install_voice

        emit(token, "download", 0)
        try:
            with _model_lock:
                if token.is_set():
                    return
                install_voice(token, lambda mb: emit(token, "download", mb))
        except Exception:
            if not token.is_set():
                emit(
                    token,
                    "error",
                    "Speech download failed. Check internet access or use Text.",
                )
            return
        if token.is_set():
            return
        emit(token, "loading", None)
    try:
        import sounddevice as sd
        from vosk import KaldiRecognizer, Model, SetLogLevel

        SetLogLevel(-1)
        rate = 16000
        try:
            sd.check_input_settings(samplerate=rate, channels=1, dtype="int16")
        except sd.PortAudioError:
            rate = int(sd.query_devices(kind="input")["default_samplerate"])
        rec = KaldiRecognizer(Model(str(path)), rate)
        if token.is_set():
            return
        with sd.RawInputStream(
            samplerate=rate, channels=1, dtype="int16", blocksize=rate // 10
        ) as stream:
            recognize(token, emit, stream, rec, rate // 10)
    except Exception:
        emit(
            token,
            "error",
            "Speech unavailable. Check the default input device and microphone permissions, or use Text.",
        )


class Overlay(QWidget):
    def __init__(self):
        f = Qt.WindowType
        super().__init__(
            None,
            f.Tool
            | (
                f.X11BypassWindowManagerHint
                if sys.platform.startswith("linux")
                else f.Widget
            )
            | f.WindowStaysOnTopHint
            | f.FramelessWindowHint
            | f.WindowTransparentForInput
            | f.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)

    def draw(self, a, size):
        self.a = a
        self.dim = size
        self.setGeometry(self.screen().geometry())
        self.show()
        self.update()

    def paintEvent(self, event):
        if not getattr(self, "a", None):
            return
        a = self.a
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(self.width() / self.dim[0], self.height() / self.dim[1])
        p.setPen(QPen(QColor("#28f3c7"), 4))
        op = a["action"]
        if op == "circle":
            p.drawEllipse(QPoint(a["x"], a["y"]), a["r"], a["r"])
        elif op == "note":
            p.setFont(QFont("Sans", 14))
            rect = QRect(
                min(a["x"], self.dim[0] - 340), min(a["y"], self.dim[1] - 170), 330, 160
            )
            p.fillRect(rect, QColor("#ed111827"))
            p.drawText(rect.adjusted(12, 8, -12, -8), Qt.TextWordWrap, a["text"])
        else:
            start = QPoint(a["x1"], a["y1"])
            end = QPoint(a["x2"], a["y2"])
            if op == "box":
                p.setBrush(QColor(40, 243, 199, 50))
                p.drawRect(QRect(start, end).normalized())
            else:
                p.drawLine(start, end)
                d = start - end
                for offset in (-0.5, 0.5):
                    angle = math.atan2(d.y(), d.x()) + offset
                    p.drawLine(
                        end,
                        end
                        + QPoint(
                            round(20 * math.cos(angle)), round(20 * math.sin(angle))
                        ),
                    )
        p.end()
