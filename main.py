"""PianoEffect 入口。

用法:
    python main.py                 # 使用同目录下的 config.json
    python main.py -c my.json      # 指定配置文件
"""

import argparse
import os
import signal
import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from piano_effect.config import ConfigError, load_config
from piano_effect.listener import KeyboardListener
from piano_effect.overlay import PianoOverlay

_TRAY_COLORS = ["#FF5D73", "#FF9F45", "#FFD93D", "#6BCB77", "#4D96FF", "#9B5DE5", "#F15BB5"]


def make_icon():
    """程序图标/托盘图标：深色底 + 一排彩色长条。"""
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(20, 22, 30))
    p.drawRoundedRect(2, 2, 60, 60, 12, 12)
    x, bw = 8, 6
    for i, name in enumerate(_TRAY_COLORS):
        p.setBrush(QColor(name))
        p.drawRoundedRect(x, 12 + (i % 3) * 5, bw, 44 - (i % 3) * 5, 3, 3)
        x += bw + 2
    p.end()
    return QIcon(pm)


def main():
    # pythonw (无控制台) 下 stdout/stderr 为 None，print 会崩溃
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")

    here = os.path.dirname(os.path.abspath(__file__))
    parser = argparse.ArgumentParser(description="钢琴特效: 按键触发的透明特效覆盖层")
    parser.add_argument("-c", "--config", default=os.path.join(here, "config.json"),
                        help="配置文件路径 (默认: 同目录 config.json)")
    args = parser.parse_args()

    try:
        cfg = load_config(args.config)
    except ConfigError as e:
        print(f"[piano-effect] 配置错误: {e}", file=sys.stderr)
        return 1

    app = QApplication(sys.argv)
    app.setApplicationName("PianoEffect")
    app.setWindowIcon(make_icon())
    app.setQuitOnLastWindowClosed(False)

    try:
        overlay = PianoOverlay(cfg)
    except ValueError as e:
        print(f"[piano-effect] 配置错误: {e}", file=sys.stderr)
        return 1
    overlay.show()

    watch_vks = [kd.vk for kd in cfg.keys]
    if cfg.drag_vk:
        watch_vks.append(cfg.drag_vk)
    listener = KeyboardListener(watch_vks)
    listener.keyPressed.connect(overlay.on_key_press)
    listener.keyReleased.connect(overlay.on_key_release)
    overlay.listeningKeysChanged.connect(listener.update_keys)  # 热重载时同步监听集合
    listener.start()

    tray = QSystemTrayIcon(make_icon())
    tray.setToolTip("PianoEffect 钢琴特效")
    menu = tray.contextMenu()
    if menu is None:
        from PySide6.QtWidgets import QMenu
        menu = QMenu()
        tray.setContextMenu(menu)
    menu.addAction("退出").triggered.connect(app.quit)
    tray.show()

    # 让 Ctrl+C 也能退出 (Qt 事件循环期间定期让 Python 处理信号)
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    keeper = QTimer()
    keeper.timeout.connect(lambda: None)
    keeper.start(300)

    print(f"[piano-effect] 特效窗口 {cfg.window_width}x{cfg.window_height}，"
          f"监听按键: {' '.join(kd.name for kd in cfg.keys)}")
    if cfg.drag_vk:
        print(f"[piano-effect] 按住 {cfg.drag_name} 显示窗口描边，在窗口内按住左键即可拖动位置")
    print("[piano-effect] 修改 config.json 保存后自动热重载；按键会正常传递给其他程序；"
          "应用无音效；托盘图标右键可退出")
    rc = app.exec()
    listener.stop()
    return rc


if __name__ == "__main__":
    sys.exit(main())
