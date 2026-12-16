"""配置文件加载、默认值与校验。"""

import json
import os
import re

from .keys import display_label, key_to_vk

DEFAULT_CONFIG = {
    "effect_area_height": 380,
    "key_width": 52,
    "key_gap": 8,
    "bar_speed": 320,
    "bar_width_ratio": 0.7,
    "corner_radius": 10,
    "stripe_height": 20,
    "background_opacity": 0.12,
    "key_hint_height": 16,
    "show_key_hints": True,
    "show_key_labels": True,
    "flash": {
        "enabled": True,
        "radius": 44,
        "pulse_speed": 2.0,
        "sparks": True,
        "spark_rate": 36,
    },
    "position": "bottom_center",
    "monitor": 0,
    "drag_key": "F2",
    "drag_outline_color": "#FFFFFF",
    "keys": [
        {"key": "a", "color": "#FF5D73"},
        {"key": "s", "color": "#FF9F45"},
        {"key": "d", "color": "#FFD93D"},
        {"key": "f", "color": "#6BCB77"},
        {"key": "g", "color": "#4D96FF"},
        {"key": "h", "color": "#9B5DE5"},
        {"key": "j", "color": "#F15BB5"},
    ],
}

DEFAULT_PALETTE = [
    "#FF5D73", "#FF9F45", "#FFD93D", "#6BCB77",
    "#4D96FF", "#9B5DE5", "#F15BB5",
]

POSITIONS = {
    "bottom_left", "bottom_center", "bottom_right",
    "top_left", "top_center", "top_right",
}

_HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?$")


class ConfigError(Exception):
    """配置文件内容不合法。"""


class FlashConfig:
    """按键上方闪光特效参数。"""

    __slots__ = ("enabled", "radius", "pulse_speed", "sparks", "spark_rate")

    def __init__(self, enabled, radius, pulse_speed, sparks, spark_rate):
        self.enabled = enabled
        self.radius = radius
        self.pulse_speed = pulse_speed
        self.sparks = sparks
        self.spark_rate = spark_rate


class KeyDef:
    """一个被监听的按键：名称、虚拟键码、颜色、提示标签。"""

    __slots__ = ("name", "vk", "color", "label")

    def __init__(self, name, vk, color, label):
        self.name = name
        self.vk = vk
        self.color = color
        self.label = label


class Config:
    """解析后的完整配置。"""

    def __init__(self, data, source_path):
        def num(field, default, lo, hi):
            v = data.get(field, default)
            try:
                v = type(default)(v)
            except (TypeError, ValueError):
                raise ConfigError(f"字段 {field} 应为数字，实际为 {v!r}") from None
            if not lo <= v <= hi:
                raise ConfigError(f"字段 {field} 超出允许范围 [{lo}, {hi}]: {v}")
            return v

        def bool_(field, default):
            v = data.get(field, default)
            if not isinstance(v, bool):
                raise ConfigError(f"字段 {field} 应为 true/false，实际为 {v!r}")
            return v

        self.source_path = source_path
        self.effect_area_height = int(num("effect_area_height", 380, 80, 4000))
        self.key_width = int(num("key_width", 52, 10, 300))
        self.key_gap = int(num("key_gap", 8, 0, 120))
        self.bar_speed = num("bar_speed", 320.0, 10, 3000)
        self.bar_width_ratio = num("bar_width_ratio", 0.7, 0.2, 1.0)
        self.corner_radius = num("corner_radius", 10, 0, 60)
        self.stripe_height = num("stripe_height", 20, 4, 200)
        self.background_opacity = num("background_opacity", 0.12, 0.0, 1.0)
        self.key_hint_height = int(num("key_hint_height", 16, 0, 80))
        self.show_key_hints = bool_("show_key_hints", True)
        self.show_key_labels = bool_("show_key_labels", True)

        flash = data.get("flash", {})
        if flash is None:
            flash = {}
        if not isinstance(flash, dict):
            raise ConfigError('"flash" 应为对象 { ... }')

        def fnum(field, default, lo, hi):
            v = flash.get(field, default)
            try:
                v = float(v)
            except (TypeError, ValueError):
                raise ConfigError(f"字段 flash.{field} 应为数字，实际为 {v!r}") from None
            if not lo <= v <= hi:
                raise ConfigError(f"字段 flash.{field} 超出允许范围 [{lo}, {hi}]: {v}")
            return v

        self.flash = FlashConfig(
            enabled=bool(flash.get("enabled", True)),
            radius=fnum("radius", 44.0, 4, 400),
            pulse_speed=fnum("pulse_speed", 2.0, 0.1, 10),
            sparks=bool(flash.get("sparks", True)),
            spark_rate=fnum("spark_rate", 36.0, 0, 500),
        )

        pos = data.get("position", "bottom_center")
        if isinstance(pos, dict):
            if "x" not in pos or "y" not in pos:
                raise ConfigError('position 为对象时必须包含 "x" 和 "y"')
            try:
                self.position = {"x": int(pos["x"]), "y": int(pos["y"])}
            except (TypeError, ValueError):
                raise ConfigError("position.x / position.y 应为整数像素坐标") from None
        elif isinstance(pos, str) and pos in POSITIONS:
            self.position = pos
        else:
            raise ConfigError(
                'position 应为 bottom_left / bottom_center / bottom_right / '
                'top_left / top_center / top_right 或 {"x": .., "y": ..}'
            )

        self.monitor = int(num("monitor", 0, 0, 8))

        raw_keys = data.get("keys")
        if not isinstance(raw_keys, list) or not raw_keys:
            raise ConfigError('"keys" 必须是非空数组，每项形如 {"key": "a", "color": "#FF5D73"}')

        self.keys = []
        seen = set()
        for i, item in enumerate(raw_keys):
            if isinstance(item, str):
                item = {"key": item}
            if not isinstance(item, dict) or "key" not in item:
                raise ConfigError(f'keys[{i}] 缺少 "key" 字段')
            name = str(item["key"])
            vk = key_to_vk(name)
            if vk is None:
                print(f"[piano-effect] 警告: 无法识别按键名 {name!r} (keys[{i}])，已忽略")
                continue
            if vk in seen:
                print(f"[piano-effect] 警告: 按键 {name!r} 重复配置，已忽略")
                continue
            seen.add(vk)
            color = item.get("color", DEFAULT_PALETTE[len(self.keys) % len(DEFAULT_PALETTE)])
            if not isinstance(color, str):
                raise ConfigError(f"keys[{i}] 的颜色应为字符串，例如 \"#FF5D73\"")
            if color.startswith("#") and not _HEX_COLOR.match(color):
                raise ConfigError(f'keys[{i}] 颜色 {color!r} 不合法，应为 #RRGGBB 或 #RRGGBBAA')
            self.keys.append(KeyDef(name, vk, color, display_label(name)))

        if not self.keys:
            raise ConfigError("配置中没有可识别的按键")

        drag_name = data.get("drag_key", "F2")
        if drag_name is None or (isinstance(drag_name, str) and not drag_name.strip()):
            self.drag_name = None
            self.drag_vk = None
        else:
            self.drag_name = str(drag_name).strip()
            self.drag_vk = key_to_vk(self.drag_name)
            if self.drag_vk is None:
                raise ConfigError(f"drag_key {self.drag_name!r} 无法识别（参考 README 按键名称对照）")
            if self.drag_vk in {kd.vk for kd in self.keys}:
                raise ConfigError(f"drag_key ({self.drag_name}) 不能与 keys 中的监听按键重复")

        outline = data.get("drag_outline_color", "#FFFFFF")
        if not isinstance(outline, str) or (outline.startswith("#") and not _HEX_COLOR.match(outline)):
            raise ConfigError('drag_outline_color 应为颜色字符串，例如 "#FFFFFF"')
        self.drag_outline_color = outline

        # 窗口尺寸完全由按键数量与特效区高度决定
        n = len(self.keys)
        self.window_width = n * self.key_width + (n + 1) * self.key_gap
        self.window_height = self.effect_area_height


def create_default_config(path):
    """把默认配置写入 path。"""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(DEFAULT_CONFIG, f, ensure_ascii=False, indent=2)
        f.write("\n")


def load_config(path):
    """读取并解析配置文件；文件不存在时自动生成默认配置。"""
    if not os.path.exists(path):
        create_default_config(path)
        print(f"[piano-effect] 未找到配置文件，已生成默认配置: {path}")
    with open(path, "r", encoding="utf-8-sig") as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError as e:
            raise ConfigError(f"配置文件 {path} 不是合法 JSON: {e}") from None
    if not isinstance(data, dict):
        raise ConfigError("配置文件顶层应为 JSON 对象 { ... }")
    return Config(data, os.path.abspath(path))
