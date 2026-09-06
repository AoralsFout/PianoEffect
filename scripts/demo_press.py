"""模拟按一遍配置文件中的按键，用于预览特效。

注意: 这会向系统注入真实按键事件，当前处于前台的窗口会收到这些按键。

用法:
    python scripts/demo_press.py
    python scripts/demo_press.py --keys a s d f --hold 1.5 --gap 0.4
"""

import argparse
import ctypes
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from piano_effect.config import load_config
from piano_effect.keys import key_to_vk

KEYEVENTF_KEYUP = 0x0002
user32 = ctypes.windll.user32


def main():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    parser = argparse.ArgumentParser(description="模拟按键演示钢琴特效")
    parser.add_argument("-c", "--config", default=os.path.join(here, "config.json"))
    parser.add_argument("--keys", nargs="*", help="只演示这些按键 (默认: 配置里的全部)")
    parser.add_argument("--gap", type=float, default=0.35, help="相邻两次按下间隔秒数")
    parser.add_argument("--hold", type=float, default=1.0, help="全部按下后保持秒数")
    parser.add_argument("--release-gap", type=float, default=0.3, help="相邻两次松开间隔秒数")
    args = parser.parse_args()

    cfg = load_config(args.config)
    names = args.keys if args.keys else [kd.name for kd in cfg.keys]
    seq = []
    for name in names:
        vk = key_to_vk(name)
        if vk is None:
            print(f"无法识别按键 {name!r}，跳过")
            continue
        seq.append((name, vk))
    if not seq:
        print("没有可演示的按键")
        return 1

    print("演示开始:", " ".join(name for name, _ in seq))
    for _, vk in seq:
        user32.keybd_event(vk, 0, 0, 0)
        time.sleep(args.gap)
    time.sleep(args.hold)
    for _, vk in reversed(seq):
        user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(args.release_gap)
    print("演示结束")
    return 0


if __name__ == "__main__":
    sys.exit(main())
