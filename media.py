import array
import json
import math
import os
import sys
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget


def recognize(token, emit, stream, rec):
    emit(token, "ready", None)
    while not token.is_set():
        block, overflow = stream.read(1600)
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
        final = rec.AcceptWaveform(data)
        kind = "text" if final else "partial"
        text = json.loads(rec.Result() if final else rec.PartialResult()).get(kind, "")
        if text:
            emit(token, kind, text)


def listen(token, emit):
    path = Path(os.getenv("VOSK_MODEL", Path(__file__).with_name("model")))
    if not (path / "am" / "final.mdl").is_file():
        emit(
            token,
            "error",
            "Speech model missing. Run python launch.py --voice to install it.",
        )
        return
    try:
        import sounddevice as sd
        from vosk import KaldiRecognizer, Model, SetLogLevel

        SetLogLevel(-1)
        rec = KaldiRecognizer(Model(str(path)), 16000)
        if token.is_set():
            return
        with sd.RawInputStream(
            samplerate=16000, channels=1, dtype="int16", blocksize=1600
        ) as stream:
            recognize(token, emit, stream, rec)
    except Exception:
        emit(
            token,
            "error",
            "Speech unavailable. Check microphone access, PortAudio and the 16 kHz input device.",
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
