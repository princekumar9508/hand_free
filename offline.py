"""Small deterministic command language. Never takes screenshots or uses a network."""

import re


class CommandError(ValueError):
    pass


def parse(text, size, guide):
    w, h = size
    cx, cy = w // 2, h // 2
    task = " ".join(text.lower().split()).replace("centre", "center")
    if task.rstrip("!?.") in {
        "hello",
        "hi",
        "hey",
        "help",
        "test",
        "are you there",
        "what can you do",
    }:
        hint = (
            'Try "circle center" to mark the screen.'
            if guide
            else 'Try "type Hello" in a blank editor.'
        )
        return dict(
            action="done",
            text="GlideDesk is ready in Offline mode. "
            + hint
            + " Click Offline for AI.",
        )
    if guide:
        if task in {"circle", "circle center", "circle the center"}:
            return dict(action="circle", x=cx, y=cy, r=68)
        if task in {"box", "box center", "highlight center"}:
            return dict(action="box", x1=cx - 115, y1=cy - 50, x2=cx + 115, y2=cy + 50)
        if task in {"arrow", "arrow center", "point to the center"}:
            return dict(action="arrow", x1=cx - 128, y1=cy + 100, x2=cx, y2=cy)
        if task.startswith("note "):
            return dict(action="note", x=cx - 165, y=cy, text=text[5:].strip())
        shapes = {"circle": "x y r", "arrow": "x1 y1 x2 y2", "box": "x1 y1 x2 y2"}
    else:
        if task.startswith("type "):
            return dict(action="type_text", text=text[5:])
        if task.startswith("press "):
            keys = (
                task[6:]
                .replace("control", "ctrl")
                .replace(" plus ", " ")
                .replace("+", " ")
                .split()
            )
            return dict(action="press_hotkey", keys=keys)
        match = re.fullmatch(r"scroll (up|down|left|right)(?: (\d+))?", task)
        if match:
            d = match[1]
            n = int(match[2] or 3) * (1 if d in ("up", "right") else -1)
            return dict(
                action="scroll",
                dx=n if d in ("right", "left") else 0,
                dy=n if d in ("up", "down") else 0,
            )
        shapes = {
            "click": "x y",
            "double click": "x y",
            "right click": "x y",
            "move mouse": "x y",
            "drag": "x1 y1 x2 y2",
        }
    for op, fields in shapes.items():
        if task.startswith(op + " "):
            tail = task[len(op) :].strip().replace("center", f"{cx} {cy}")
            parts = tail.replace(",", " ").split()
            if len(parts) == len(fields.split()) and all(n.isdecimal() for n in parts):
                return dict(
                    action=op.replace(" ", "_"),
                    **dict(zip(fields.split(), map(int, parts), strict=True)),
                )
    example = (
        "circle center, box center, arrow center or note Hello"
        if guide
        else "type Hello, press ctrl+a, scroll down or click 400 300"
    )
    raise CommandError(
        f"Offline only supports built-in commands. Try {example}. Click Offline to connect AI."
    )
