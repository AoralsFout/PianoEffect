"""透明、置顶、鼠标穿透的特效覆盖窗口。

- 按下按键: 从底部升起一条向上滚动的对应颜色长条，头部带光晕
- 按住期间: 长条持续向上流动，按键上方有呼吸闪光、扩散圆环与上升火花
- 松开按键: 长条脱离底部，整体继续向上飞出窗口，完全离开窗口后销毁
- 通过 WS_EX_TRANSPARENT | WS_EX_LAYERED | WS_EX_NOACTIVATE 实现鼠标穿透
"""

import ctypes
import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QGuiApplication,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QWidget

from .config import Config

# ---- Windows API: 鼠标穿透与置顶 ----
_GWL_EXSTYLE = -20
_WS_EX_LAYERED = 0x00080000
_WS_EX_TRANSPARENT = 0x00000020
_WS_EX_NOACTIVATE = 0x08000000
_WS_EX_TOOLWINDOW = 0x00000080
_HWND_TOPMOST = -1
_SWP_FLAGS = 0x0001 | 0x0002 | 0x0010  # SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE

_user32 = ctypes.windll.user32


def _apply_click_through(hwnd):
    """给窗口加上鼠标穿透 / 不抢焦点 / 工具窗口扩展样式。"""
    if hasattr(_user32, "SetWindowLongPtrW"):
        _user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
        _user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
        _user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        _user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        style = _user32.GetWindowLongPtrW(hwnd, _GWL_EXSTYLE)
        _user32.SetWindowLongPtrW(
            hwnd, _GWL_EXSTYLE,
            style | _WS_EX_LAYERED | _WS_EX_TRANSPARENT | _WS_EX_NOACTIVATE | _WS_EX_TOOLWINDOW,
        )
    else:  # 32 位 Python 回退
        _user32.GetWindowLongW.restype = ctypes.c_long
        _user32.SetWindowLongW.restype = ctypes.c_long
        style = _user32.GetWindowLongW(hwnd, _GWL_EXSTYLE)
        _user32.SetWindowLongW(
            hwnd, _GWL_EXSTYLE,
            style | _WS_EX_LAYERED | _WS_EX_TRANSPARENT | _WS_EX_NOACTIVATE | _WS_EX_TOOLWINDOW,
        )
    _user32.SetWindowPos(hwnd, _HWND_TOPMOST, 0, 0, 0, 0, _SWP_FLAGS)
    try:  # 关闭 Win11 对无框窗口的自动圆角，失败也不影响
        pref = ctypes.c_int(1)  # DWMWCP_DONOTROUND
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd, 33, ctypes.byref(pref), ctypes.sizeof(pref)
        )
    except Exception:
        pass


class _KeyState:
    """单个按键槽位的运行时状态。"""

    __slots__ = ("index", "color", "label", "held", "press_t", "release_t")

    def __init__(self, index, color, label):
        self.index = index
        self.color = color
        self.label = label
        self.held = False
        self.press_t = 0.0
        self.release_t = None


class PianoOverlay(QWidget):
    FRAME_INTERVAL_MS = 16  # 约 60fps

    def __init__(self, cfg):
        super().__init__(
            None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.cfg = cfg
        self.setWindowTitle("PianoEffect")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        self.resize(cfg.window_width, cfg.window_height)
        self._move_to_position()
        self._bottom = self.height() - (
            cfg.key_hint_height if cfg.show_key_hints and cfg.key_hint_height >= 4 else 0
        )

        self._states = []
        for i, kd in enumerate(cfg.keys):
            color = QColor(kd.color)
            if not color.isValid():
                raise ValueError(f"按键 {kd.name!r} 的颜色 {kd.color!r} 无法识别")
            self._states.append(_KeyState(i, color, kd.label))
        self._vk_index = {kd.vk: i for i, kd in enumerate(cfg.keys)}

        self._sparks = []
        self._spawn_acc = 0.0
        self._flying = []  # 松开后脱离底部、正在向上飞出窗口的长条
        self._label_font = QFont("Segoe UI", 8)
        self._label_font.setBold(True)
        self._last_t = time.perf_counter()
        self._was_active = False

        self._timer = QTimer(self)
        self._timer.setInterval(self.FRAME_INTERVAL_MS)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    # ---- 布局 ----

    def _move_to_position(self):
        pos = self.cfg.position
        if isinstance(pos, dict):
            self.move(pos["x"], pos["y"])
            return
        screens = QGuiApplication.screens()
        if not screens:
            return
        idx = max(0, min(self.cfg.monitor, len(screens) - 1))
        geo = screens[idx].availableGeometry()
        vertical, horizontal = pos.split("_", 1)
        x, y = geo.x(), geo.y()
        if horizontal == "center":
            x += (geo.width() - self.width()) // 2
        elif horizontal == "right":
            x += geo.width() - self.width()
        if vertical == "bottom":
            y += geo.height() - self.height()
        x = max(geo.x(), min(x, geo.x() + geo.width() - self.width()))
        y = max(geo.y(), min(y, geo.y() + geo.height() - self.height()))
        self.move(x, y)

    def _slot_x(self, index):
        return self.cfg.key_gap + index * (self.cfg.key_width + self.cfg.key_gap)

    def _slot_center_x(self, index):
        return self._slot_x(index) + self.cfg.key_width / 2.0

    # ---- 按键事件 (由 listener 的信号驱动) ----

    def on_key_press(self, vk):
        i = self._vk_index.get(vk)
        if i is None:
            return
        st = self._states[i]
        if not st.held:
            st.held = True
            st.press_t = time.perf_counter()
            st.release_t = None

    def on_key_release(self, vk):
        i = self._vk_index.get(vk)
        if i is None:
            return
        st = self._states[i]
        if st.held:
            now = time.perf_counter()
            st.held = False
            st.release_t = now
            hold_t = now - st.press_t
            head0 = self._bottom - min(hold_t * self.cfg.bar_speed, self._bottom - 6.0)
            self._flying.append(
                {"slot": st.index, "head0": head0, "release_t": now, "hold_t": hold_t}
            )

    # ---- 动画循环 ----

    def showEvent(self, event):
        super().showEvent(event)
        try:
            _apply_click_through(int(self.winId()))
            print("[piano-effect] 已启用鼠标穿透 (WS_EX_TRANSPARENT | LAYERED | NOACTIVATE)")
        except Exception as e:
            print(f"[piano-effect] 警告: 设置鼠标穿透失败: {e}")

    def _tick(self):
        now = time.perf_counter()
        dt = min(now - self._last_t, 0.05)
        self._last_t = now
        self._spawn_sparks(dt)
        self._advance_flying(now)
        self._advance_sparks(dt)
        active = self._is_active(now)
        if active or self._was_active:
            self.update()
        self._was_active = active

    def _advance_flying(self, now):
        """飞出窗口(顶部)的长条在此销毁。"""
        if not self._flying:
            return
        limit = self._bottom / self.cfg.bar_speed + 0.05
        self._flying = [b for b in self._flying if now - b["release_t"] < limit]

    def _is_active(self, now):
        if self._flying or any(st.held for st in self._states):
            return True
        for st in self._states:  # 松开瞬间的闪光余晖
            if st.release_t is not None and now - st.release_t < 0.15:
                return True
        return bool(self._sparks)

    # ---- 火花粒子 ----

    def _spawn_sparks(self, dt):
        cfg = self.cfg
        if not (cfg.flash.enabled and cfg.flash.sparks):
            return
        held = [st for st in self._states if st.held]
        if not held:
            return
        self._spawn_acc += dt * cfg.flash.spark_rate
        kw = cfg.key_width
        while self._spawn_acc >= 1.0:
            self._spawn_acc -= 1.0
            st = random.choice(held)
            self._sparks.append({
                "x": self._slot_center_x(st.index) + random.uniform(-kw * 0.38, kw * 0.38),
                "y": self._bottom - random.uniform(0.0, 12.0),
                "vx": random.uniform(-22.0, 22.0),
                "vy": random.uniform(-150.0, -55.0),
                "age": 0.0,
                "life": random.uniform(0.45, 0.9),
                "size": random.uniform(1.4, 3.4),
                "color": st.color,
            })

    def _advance_sparks(self, dt):
        if not self._sparks:
            return
        alive = []
        for s in self._sparks:
            s["age"] += dt
            if s["age"] >= s["life"] or s["y"] < 4:
                continue
            s["x"] += s["vx"] * dt
            s["y"] += s["vy"] * dt
            s["vy"] += 26.0 * dt  # 上升逐渐减速
            alive.append(s)
        self._sparks = alive

    # ---- 绘制 ----

    def paintEvent(self, event):
        cfg = self.cfg
        now = time.perf_counter()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()

        if cfg.background_opacity > 0:
            p.setPen(Qt.NoPen)
            bg = QColor(8, 10, 18)
            bg.setAlphaF(cfg.background_opacity)
            p.setBrush(bg)
            p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 12.0, 12.0)

        for st in self._states:
            self._paint_key(p, st, now)
        self._paint_sparks(p)
        p.end()

    def _paint_key(self, p, st, now):
        cfg = self.cfg
        x0 = self._slot_x(st.index)
        kw = cfg.key_width
        bw = kw * cfg.bar_width_ratio
        bx = x0 + (kw - bw) / 2.0
        cx = self._slot_center_x(st.index)

        # 松开后脱离底部的长条：整体继续向上飞，直到完全离开窗口
        for b in self._flying:
            if b["slot"] != st.index:
                continue
            off = (now - b["release_t"]) * cfg.bar_speed
            bottom_y = self._bottom - off
            head_y = b["head0"] - off
            if bottom_y <= 0.5:
                continue
            bar = QRectF(bx, head_y, bw, bottom_y - head_y)
            if bar.height() > 0.5:
                self._paint_bar(p, st, bar, b["hold_t"] + (now - b["release_t"]))
                self._paint_head_glow(p, st, cx, head_y)

        # 按住中：长条从底部持续向上生长，内部条纹向上滚动
        if st.held:
            t = now - st.press_t
            head_y = self._bottom - min(t * cfg.bar_speed, self._bottom - 6.0)
            bar = QRectF(bx, head_y, bw, self._bottom - head_y)
            if bar.height() > 0.5:
                self._paint_bar(p, st, bar, t)
                self._paint_head_glow(p, st, cx, head_y)

        if cfg.flash.enabled:
            if st.held:
                self._paint_flash(p, st, now - st.press_t, 1.0)
            elif st.release_t is not None and now - st.release_t < 0.12:
                self._paint_flash(
                    p, st, st.release_t - st.press_t,
                    1.0 - (now - st.release_t) / 0.12,
                )

        if cfg.show_key_hints and cfg.key_hint_height >= 4:
            self._paint_hint(p, st, x0, st.held, 1.0)

    def _paint_bar(self, p, st, bar, t):
        cfg = self.cfg
        path = QPainterPath()
        path.addRoundedRect(bar, cfg.corner_radius, cfg.corner_radius)

        p.save()
        p.setClipPath(path)
        grad = QLinearGradient(bar.left(), bar.top(), bar.left(), bar.bottom())
        top_c = QColor(st.color).lighter(140)
        top_c.setAlpha(235)
        mid_c = QColor(st.color)
        mid_c.setAlpha(215)
        low_c = QColor(st.color).darker(125)
        low_c.setAlpha(205)
        grad.setColorAt(0.0, top_c)
        grad.setColorAt(0.55, mid_c)
        grad.setColorAt(1.0, low_c)
        p.setPen(Qt.NoPen)
        p.fillRect(bar, QBrush(grad))

        # 向上滚动的亮条纹，体现"流动"感
        stripe = cfg.stripe_height
        off = (t * cfg.bar_speed) % (stripe * 2.0)
        y = bar.top() - off
        band = QColor(255, 255, 255, 26)
        while y < bar.bottom():
            p.fillRect(QRectF(bar.left(), y, bar.width(), stripe), band)
            y += stripe * 2.0
        p.restore()

        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 48), 1.0))
        p.drawPath(path)

    def _paint_head_glow(self, p, st, cx, head_y):
        # 长条顶部的柔和光晕（叠加模式，强度刻意调低避免刺眼）
        r = self.cfg.key_width * 0.75
        p.save()
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        rg = QRadialGradient(cx, head_y, r)
        core = QColor(st.color).lighter(140)
        core.setAlpha(85)
        mid = QColor(st.color)
        mid.setAlpha(40)
        edge = QColor(st.color)
        edge.setAlpha(0)
        rg.setColorAt(0.0, core)
        rg.setColorAt(0.4, mid)
        rg.setColorAt(1.0, edge)
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(rg))
        p.drawEllipse(QPointF(cx, head_y), r, r)
        p.restore()

    def _paint_flash(self, p, st, t, opacity):
        cfg = self.cfg
        cx = self._slot_center_x(st.index)
        cy = self._bottom - cfg.key_hint_height * 0.5 - 6.0
        r = cfg.flash.radius
        pulse = 0.72 + 0.28 * math.sin(2.0 * math.pi * cfg.flash.pulse_speed * t)

        p.save()
        p.setOpacity(opacity)
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        p.setPen(Qt.NoPen)
        glow = QRadialGradient(cx, cy, r)
        core = QColor(255, 255, 255, int(210 * pulse))
        mid = QColor(st.color)
        mid.setAlpha(int(160 * pulse))
        edge = QColor(st.color)
        edge.setAlpha(0)
        glow.setColorAt(0.0, core)
        glow.setColorAt(0.4, mid)
        glow.setColorAt(1.0, edge)
        p.setBrush(QBrush(glow))
        p.drawEllipse(QPointF(cx, cy), r, r)

        # 扩散圆环
        ph = (t % 0.9) / 0.9
        ring = QColor(255, 255, 255, int(110 * (1.0 - ph)))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(ring, 2.0))
        ring_r = r * (0.35 + 0.95 * ph)
        p.drawEllipse(QPointF(cx, cy), ring_r, ring_r)
        p.restore()

    def _paint_hint(self, p, st, x0, active, alpha):
        cfg = self.cfg
        rect = QRectF(
            x0 + 1.0,
            self.height() - cfg.key_hint_height - 1.0,
            cfg.key_width - 2.0,
            cfg.key_hint_height,
        )
        base = QColor(st.color)
        base.setAlpha(int((215 if active else 80) * alpha))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(base))
        p.drawRoundedRect(rect, 5.0, 5.0)
        if cfg.show_key_labels:
            if active:
                p.setPen(QColor(255, 255, 255, int(235 * alpha)))
            else:
                p.setPen(QColor(255, 255, 255, 150))
            p.setFont(self._label_font)
            p.drawText(rect, Qt.AlignCenter, st.label)

    def _paint_sparks(self, p):
        if not self._sparks:
            return
        p.save()
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        p.setPen(Qt.NoPen)
        for s in self._sparks:
            k = 1.0 - s["age"] / s["life"]
            c = QColor(s["color"])
            c.setAlpha(int(230 * k))
            p.setBrush(QBrush(c))
            p.drawEllipse(QPointF(s["x"], s["y"]), s["size"], s["size"])
        p.restore()
