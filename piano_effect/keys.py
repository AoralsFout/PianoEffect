"""按键名称与 Windows 虚拟键码 (VK) 的互相映射。

配置文件中 key 字段支持:
- 单个字符: a-z、0-9，以及 , . / ; ' [ ] \\ - = `
- 名称: space / enter / esc / tab / backspace / delete / insert / home / end /
  pageup / pagedown / up / down / left / right / shift / ctrl / alt /
  lshift / rshift / lctrl / rctrl / lalt / ralt / capslock / numlock /
  printscreen / pause / lwin / rwin / f1~f24 / num0~num9 (小键盘) /
  numadd / numsub / nummul / numdiv / numdec (小键盘运算键)
"""

VK_SPECIAL = {
    "space": 0x20, "enter": 0x0D, "esc": 0x1B, "tab": 0x09,
    "backspace": 0x08, "delete": 0x2E, "insert": 0x2D,
    "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "shift": 0x10, "lshift": 0xA0, "rshift": 0xA1,
    "ctrl": 0x11, "lctrl": 0xA2, "rctrl": 0xA3,
    "alt": 0x12, "lalt": 0xA4, "ralt": 0xA5,
    "capslock": 0x14, "numlock": 0x90, "scrolllock": 0x91,
    "printscreen": 0x2C, "pause": 0x13, "menu": 0x5D,
    "lwin": 0x5B, "rwin": 0x5C,
    "numadd": 0x6B, "numsub": 0x6D, "nummul": 0x6A,
    "numdiv": 0x6F, "numdec": 0x6E,
}

# 功能键 F1-F24 与小键盘数字
VK_SPECIAL.update({f"f{i}": 0x6F + i for i in range(1, 25)})
VK_SPECIAL.update({f"num{i}": 0x60 + i for i in range(10)})

# 标点字符对应的 VK
VK_PUNCT = {
    ",": 0xBC, ".": 0xBE, "/": 0xBF, ";": 0xBA, "'": 0xDE,
    "[": 0xDB, "]": 0xDD, "\\": 0xDC, "-": 0xBD, "=": 0xBB, "`": 0xC0,
}

ALIASES = {
    "return": "enter", "escape": "esc", "del": "delete", "ins": "insert",
    "pgup": "pageup", "pgdn": "pagedown", "control": "ctrl",
    "arrowup": "up", "arrowdown": "down", "arrowleft": "left",
    "arrowright": "right", "spacebar": "space", "caps": "capslock",
    "prtsc": "printscreen", "backquote": "`", "grave": "`",
}

_LABELS = {
    "space": "Space", "enter": "Enter", "esc": "Esc", "tab": "Tab",
    "backspace": "BkSp", "delete": "Del", "insert": "Ins", "home": "Home",
    "end": "End", "pageup": "PgUp", "pagedown": "PgDn",
    "up": "↑", "down": "↓", "left": "←", "right": "→",
    "shift": "Shift", "lshift": "LShift", "rshift": "RShift",
    "ctrl": "Ctrl", "lctrl": "LCtrl", "rctrl": "RCtrl",
    "alt": "Alt", "lalt": "LAlt", "ralt": "RAlt",
    "capslock": "Caps", "numlock": "Num", "scrolllock": "ScrLk",
    "printscreen": "PrtSc", "pause": "Pause", "menu": "Menu",
    "lwin": "Win", "rwin": "Win",
    "numadd": "Num+", "numsub": "Num-", "nummul": "Num*",
    "numdiv": "Num/", "numdec": "Num.",
}


def normalize(name):
    """把按键名统一为小写标准写法。"""
    n = str(name).strip().lower()
    return ALIASES.get(n, n)


def key_to_vk(name):
    """按键名 -> 虚拟键码；无法识别时返回 None。"""
    n = normalize(name)
    if len(n) == 1:
        if "a" <= n <= "z":
            return ord(n.upper())
        if "0" <= n <= "9":
            return ord(n)
        return VK_PUNCT.get(n)
    return VK_SPECIAL.get(n)


def display_label(name):
    """底部提示条上显示的短标签。"""
    n = normalize(name)
    if len(n) == 1:
        return n.upper()
    if n in _LABELS:
        return _LABELS[n]
    return n.capitalize()
