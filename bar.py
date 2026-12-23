"""Qt surfaces for a non-activating toolbar and temporary, focusable dialogs."""

from collections import deque

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from vision import MODELS, Connection, SetupError

F = Qt.WindowType
FLAGS = F.Tool | F.FramelessWindowHint | F.WindowStaysOnTopHint
STYLE = """
QWidget { color:#eef1f9; font-family:"Segoe UI","DejaVu Sans"; font-size:13px; }
QFrame#shell { background:#131925; border:1px solid #374153; border-radius:17px; }
QLabel, QCheckBox { background:transparent; }
QLabel#eyebrow { color:#6be7c3; font-weight:600; font-size:11px; letter-spacing:1px; }
QLabel#heading { font-size:20px; font-weight:600; }
QLabel#hint { color:#aebad0; font-size:12px; }
QPushButton,QComboBox { border:1px solid #333e53; background:#222c3d; border-radius:9px; padding:7px 10px; min-height:16px; }
QPushButton:hover,QComboBox:hover { background:#303e54; border-color:#536279; }
QPushButton:checked { background:#154e49; color:#92ffde; border-color:#2bb796; }
QPushButton:disabled { color:#697994; }
QPushButton#accept { color:#06281f; background:#67e6bd; font-weight:600; border-color:#67e6bd; }
QPushButton#accept:hover { background:#93f7da; }
QPushButton#stop { color:#fff; background:#d63550; font-weight:600; border-color:#ef4563; }
QPushButton#stop:hover { background:#ed435f; }
QPushButton#close { font-size:18px; color:#b6c5de; background:transparent; border:0; padding:3px 5px; }
QPushButton#close:hover { color:#fff; background:#3d495e; }
QComboBox QAbstractItemView { background:#1f293b; selection-background-color:#265b56; border:1px solid #44506a; }
QLineEdit { background:#0d121e; border-radius:9px; border:1px solid #374153; padding:10px; }
QLineEdit:focus { border-color:#64dab8; }
QCheckBox::indicator { width:16px; height:16px; border:1px solid #8395ae; background:#0b121f; border-radius:5px; }
QCheckBox::indicator:checked { background:#67e6bd; border:3px solid #266655; width:12px;height:12px; }
QComboBox::drop-down {border:none; width:16px;}
QComboBox::down-arrow {width:0px; height:0px;}
"""


def label(text, style=""):
    w = QLabel(text)
    w.setObjectName(style)
    w.setTextFormat(Qt.PlainText)
    return w


def button(text, style="", tip=""):
    b = QPushButton(text)
    b.setObjectName(style)
    b.setCursor(Qt.PointingHandCursor)
    b.setToolTip(tip)
    b.setAutoDefault(False)
    b.setFocusPolicy(Qt.NoFocus)
    return b


def shell(parent, margin):
    parent.setStyleSheet(STYLE)
    parent.setAttribute(Qt.WA_TranslucentBackground)
    out = QVBoxLayout(parent)
    out.setContentsMargins(0, 0, 0, 0)
    frame = QFrame()
    frame.setObjectName("shell")
    out.addWidget(frame)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(margin, margin, margin, margin)
    layout.setSpacing(10)
    return layout


class Picker(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#adc1da"), 1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        x, y = self.width() - 11, self.height() / 2
        p.drawPolyline(
            [QPointF(x - 3, y - 1), QPointF(x, y + 2), QPointF(x + 3, y - 1)]
        )
        p.end()


class Logo(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(30, 32)
        self.setCursor(Qt.SizeAllCursor)
        self.setToolTip("Drag GlideDesk  •  Ctrl + Space to hide")

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        g = QLinearGradient(5, 3, 22, 27)
        g.setColorAt(0, QColor("#79ffcf"))
        g.setColorAt(1, QColor("#54a0ff"))
        p.setPen(QPen(g, 3.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolyline(
            [
                QPointF(5, 11),
                QPointF(14, 6),
                QPointF(24, 11),
                QPointF(14, 16),
                QPointF(5, 11),
            ]
        )
        p.drawPolyline([QPointF(5, 19), QPointF(14, 24), QPointF(24, 19)])
        p.end()


class Wave(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(56, 30)
        self.levels = deque([0] * 13, maxlen=13)

    def feed(self, v):
        self.levels.append(v)
        self.update()

    def clear(self):
        self.levels = deque([0] * 13, maxlen=13)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        for i, v in enumerate(self.levels):
            h = 1 + 1.55 * v
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#72e6bf" if v else "#687993"))
            p.drawRoundedRect(QRectF(2 + i * 4, 15 - h, 2.5, 2 * h), 1.25, 1.25)
        p.end()


class Panel(QDialog):
    def __init__(self, title, width):
        super().__init__(None, FLAGS)
        self.setWindowTitle("GlideDesk • " + title)
        self.setFixedWidth(width)
        self.stack = shell(self, 20)
        self.stack.addWidget(label("GLIDEDESK", "eyebrow"))
        self.stack.addWidget(label(title, "heading"))
        self.error = label("", "hint")
        self.error.setWordWrap(True)
        self.error.hide()

    def footer(self, submit):
        self.stack.addWidget(self.error)
        row = QHBoxLayout()
        self.stack.addLayout(row)
        row.addStretch()
        cancel = button("Cancel")
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        self.submit = button(submit, "accept")
        self.submit.setDefault(True)
        self.submit.clicked.connect(self.accept)
        row.addWidget(self.submit)

    def mousePressEvent(self, e):
        self.windowHandle().startSystemMove()


class Prompt(Panel):
    def __init__(self, provider, guide):
        super().__init__("Where should I point?" if guide else "What should I do?", 480)
        self.edit = QLineEdit()
        self.edit.setMaxLength(1000)
        self.stack.addWidget(self.edit)
        if provider == "Offline":
            examples = (
                ["circle center", "arrow center", "note Hello"]
                if guide
                else ["type Hello", "press ctrl+a", "scroll down"]
            )
            row = QHBoxLayout()
            for example in examples:
                choice = button(example)
                choice.clicked.connect(lambda _, x=example: self.edit.setText(x))
                row.addWidget(choice)
            self.stack.addLayout(row)
            self.edit.setPlaceholderText("Try an offline command below")
        else:
            self.edit.setPlaceholderText(
                "Show me the search box" if guide else "Click the search field"
            )
        self.stack.addWidget(
            label(
                f"{provider}   /   "
                + ("Guide only" if guide else "Each action needs approval"),
                "hint",
            )
        )
        self.footer("Send")
        self.submit.setEnabled(False)
        self.edit.textChanged.connect(
            lambda value: self.submit.setEnabled(bool(value.strip()))
        )
        self.edit.setFocus()


class Settings(Panel):
    def __init__(self, c):
        super().__init__("Screen vision", 490)
        self.connection = c
        self.choice = Picker()
        self.choice.addItems(list(MODELS))
        self.stack.addWidget(self.choice)
        self.summary = label("", "hint")
        self.summary.setWordWrap(True)
        self.stack.addWidget(self.summary)
        self.model = QLineEdit()
        self.model.setPlaceholderText("Vision model ID")
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.Password)
        self.url = QLineEdit()
        self.url.setText(c.url)
        self.verify = QCheckBox("I verified zero retention and allow screen sharing.")
        for w in (self.url, self.model, self.key, self.verify):
            self.stack.addWidget(w)
        self.footer("Use for this session")
        self.choice.setCurrentText(c.provider)
        self.choice.currentTextChanged.connect(self.change)
        self.change(c.provider)
        self.model.setText(c.model)
        self.key.setText(c.key)
        self.verify.setChecked(c.verified)
        self.url.textEdited.connect(lambda: self.verify.setChecked(False))
        self.model.textEdited.connect(lambda: self.verify.setChecked(False))
        self.key.textEdited.connect(lambda: self.verify.setChecked(False))

    def change(self, name):
        offline = name == "Offline"
        local = name == "Local server"
        self.model.setText(MODELS[name])
        self.key.clear()
        self.key.setPlaceholderText(
            "Local token, if required" if local else "API key • held in memory"
        )
        self.verify.setChecked(False)
        self.summary.setText(
            "Try built-in commands without sharing your screen. Choose OpenAI, Gemini or a local vision server for natural language."
            if offline
            else "Uses a local OpenAI-compatible vision server. Check that it runs locally without logging or forwarding requests."
            if local
            else f"Each decision sends your full display, command and recent actions to {name}. Usage may cost money. Confirm your account excludes storage and abuse logs first."
        )
        self.url.setVisible(local)
        for w in (self.model, self.key, self.verify):
            w.setVisible(not offline)
        self.error.hide()
        self.adjustSize()

    def accept(self):
        c = Connection(
            self.choice.currentText(),
            self.model.text().strip(),
            self.key.text().strip(),
            self.verify.isChecked(),
            self.url.text().strip(),
        )
        try:
            c.check()
        except (SetupError, ValueError) as err:
            self.error.setText(str(err))
            self.error.show()
            return
        self.connection = c
        super().accept()


class Bar(QWidget):
    def __init__(self):
        super().__init__(None, FLAGS | F.WindowDoesNotAcceptFocus)
        self.setWindowTitle("GlideDesk")
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        stack = shell(self, 10)
        row = QHBoxLayout()
        row.setSpacing(6)
        stack.addLayout(row)
        self.status = label("Paused")
        self.status.setFixedWidth(76)
        self.status.setCursor(Qt.SizeAllCursor)
        self.wave = Wave()
        self.mic = button(
            "Mic",
            "",
            "Record one command locally. First use downloads the 40 MB English model.",
        )
        self.mic.setCheckable(True)
        self.typebtn = button("Text", "", "Type a command")
        self.mode = Picker()
        self.mode.addItems(["Guide", "Act"])
        self.mode.setToolTip("Draw a guide or approve desktop actions")
        self.speed = Picker()
        self.speed.addItems(["Slow", "Balanced", "Fast"])
        self.speed.setCurrentIndex(1)
        self.speed.setToolTip("Mouse and keyboard speed")
        self.settings = button("Offline", "", "Choose your vision provider")
        self.settings.setFixedWidth(104)
        self.stop = button("■  Stop", "stop", "Stop all work and mic • Esc twice")
        self.quit = button("×", "close", "Quit GlideDesk")
        for w in (
            Logo(),
            self.status,
            self.wave,
            self.mic,
            self.typebtn,
            self.mode,
            self.speed,
            self.settings,
            self.stop,
            self.quit,
        ):
            row.addWidget(w)
        self.info = label("", "hint")
        self.info.setWordWrap(True)
        self.info.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        stack.addWidget(self.info)
        self.buttons = QWidget()
        r = QHBoxLayout(self.buttons)
        r.setContentsMargins(0, 0, 0, 0)
        self.yes = button("Approve once", "accept")
        self.no = button("Cancel")
        self.remaining = label("", "eyebrow")
        r.addWidget(self.remaining)
        r.addStretch()
        r.addWidget(self.no)
        r.addWidget(self.yes)
        stack.addWidget(self.buttons)
        self.display("Paused")
        self.setFixedWidth(row.sizeHint().width() + 24)
        self.move(
            self.screen().availableGeometry().center().x() - self.width() // 2,
            self.screen().availableGeometry().top() + 14,
        )

    def display(self, state, msg="", ask=False):
        self.status.setText(state)
        self.status.setStyleSheet(
            "color:"
            + ("#ffcd78" if ask else "#73e4c2" if state != "Paused" else "#bbc8dc")
        )
        # Keep long approval strings visible even when they contain no spaces.
        if ask:
            import re

            msg = re.sub(r"\S{48}", lambda match: match[0] + "\u200b", msg)
        self.info.setText(msg)
        self.info.setVisible(bool(msg))
        self.buttons.setVisible(ask)
        height = 56
        if msg:
            height += 10 + max(
                self.info.heightForWidth(max(600, self.width() - 24)), 18
            )
        if ask:
            height += 46
        self.setFixedHeight(height)
        self.adjustSize()

    def mousePressEvent(self, e):
        self.windowHandle().startSystemMove()
