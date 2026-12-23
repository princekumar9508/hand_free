class FocusError(Exception):
    pass


GUIDE = dict(circle="x y r", box="x1 y1 x2 y2", arrow="x1 y1 x2 y2", note="x y text")
ACT = dict(
    click="x y",
    double_click="x y",
    right_click="x y",
    move_mouse="x y",
    drag="x1 y1 x2 y2",
    type_text="text",
    press_hotkey="keys",
    scroll="dx dy",
    wait="",
)
KEYS = set(
    [
        "ctrl",
        "shift",
        "alt",
        "enter",
        "space",
        "tab",
        "backspace",
        "delete",
        "home",
        "end",
        "up",
        "down",
        "left",
        "right",
        "page_up",
        "page_down",
    ]
) | set("abcdefghijklmnopqrstuvwxyz0123456789")


def validate(a, size, guide):
    fields = {**(GUIDE if guide else ACT), "done": "text"}[a["action"]].split()
    if set(a) != {"action", *fields}:
        raise ValueError
    for k in fields:
        v = a[k]
        if k == "keys":
            ok = (
                isinstance(v, list)
                and 1 <= len(v) <= 4
                and all(isinstance(i, str) and i in KEYS for i in v)
                and len(set(v)) == len(v)
                and v[-1] not in {"ctrl", "shift", "alt"}
                and all(i in {"ctrl", "shift", "alt"} for i in v[:-1])
            )
        elif k == "text":
            ok = isinstance(v, str) and v.isprintable() and 0 < len(v) <= 160
        elif type(v) is not int:
            ok = False
        elif k.startswith("d"):
            ok = abs(v) <= 10
        elif k == "r":
            ok = 1 <= v <= max(size)
        else:
            ok = 0 <= v < size[int(k.startswith("y"))]
        if not ok:
            raise ValueError(k)
    return a


def execute(c, a, delay, event, *, target=None):
    m, b = c.mouse, c.keyboard
    op = a["action"]

    def check(seconds=0):
        if event.wait(seconds):
            raise InterruptedError

    def move(p):
        check()
        c.expect(p)
        m.position = p

    def press(k):
        check()
        c.expect(str(k) if not isinstance(k, str) else repr(k))
        b.press(k)

    check(delay * 4)

    def guard():
        check()
        if target is not None and c.foreground() != target:
            raise FocusError

    guard()
    if op == "type_text":
        for char in a["text"]:
            guard()
            press(char)
            b.release(char)
            check(delay)
    elif op == "press_hotkey":
        held = []
        try:
            for name in a["keys"]:
                key = getattr(c.K, name, name)
                guard()
                press(key)
                held.append(key)
        finally:
            for key in reversed(held):
                b.release(key)
    elif op == "scroll":
        move(a["cursor"])
        check(delay)
        m.scroll(a["dx"], a["dy"])
    elif op == "drag":
        x, y = a["x1"], a["y1"]
        move((x, y))
        check(delay)
        m.press(c.B.left)
        try:
            for i in range(1, 25):
                check(delay / 2)
                move(
                    (
                        round(x + (a["x2"] - x) * i / 24),
                        round(y + (a["y2"] - y) * i / 24),
                    )
                )
        finally:
            m.release(c.B.left)
    else:
        move((a["x"], a["y"]))
        if op != "move_mouse":
            for _ in range(2 if op == "double_click" else 1):
                check(delay)
                m.click(c.B.right if op == "right_click" else c.B.left)
    check(0.25)


def describe(a):
    op = a["action"]
    if op == "type_text":
        return f"Type “{a['text']}” in the focused window"
    if op == "press_hotkey":
        return "Press " + " + ".join(k.upper() for k in a["keys"])
    if op == "scroll":
        return (
            f"Scroll at the marked point  ·  horizontal {a['dx']}, vertical {a['dy']}"
        )
    if op == "drag":
        return f"Drag from ({a['x1']}, {a['y1']}) to ({a['x2']}, {a['y2']})"
    return f"{op.replace('_', ' ').capitalize()} at ({a['x']}, {a['y']})"
