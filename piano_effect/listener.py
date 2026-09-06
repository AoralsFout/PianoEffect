"""Windows 全局键盘监听 (WH_KEYBOARD_LL 低级钩子)。

只匹配配置中出现的按键；所有事件始终通过 CallNextHookEx 继续传递，
不会拦截或吞掉任何按键，其他程序不受影响。钩子安装在后台线程，
事件通过 Qt 信号跨线程送回主线程。
"""

import ctypes
import threading
from ctypes import wintypes

from PySide6.QtCore import QObject, Signal

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_QUIT = 0x0012

LRESULT = ctypes.c_ssize_t


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


HOOKPROC = ctypes.WINFUNCTYPE(
    LRESULT, ctypes.c_int, wintypes.WPARAM, ctypes.POINTER(KBDLLHOOKSTRUCT)
)

user32.SetWindowsHookExW.restype = ctypes.c_void_p
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HMODULE, wintypes.DWORD]
user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.CallNextHookEx.restype = LRESULT
user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wintypes.WPARAM, ctypes.c_void_p]
kernel32.GetCurrentThreadId.restype = wintypes.DWORD


class KeyboardListener(QObject):
    """后台线程低级键盘钩子；keyPressed/keyReleased 携带虚拟键码。"""

    keyPressed = Signal(int)
    keyReleased = Signal(int)

    def __init__(self, vk_codes, parent=None):
        super().__init__(parent)
        self._vk_set = frozenset(vk_codes)
        self._down = set()
        self._proc = HOOKPROC(self._hook_proc)  # 持有引用，防止回调被 GC
        self._thread_id = 0
        self._hook = None

    def start(self):
        t = threading.Thread(target=self._run, name="piano-keyboard-hook", daemon=True)
        t.start()

    def stop(self):
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)

    def update_keys(self, vk_codes):
        """热重载: 更新监听的按键集合。"""
        self._vk_set = frozenset(vk_codes)
        self._down.intersection_update(self._vk_set)

    def _run(self):
        self._thread_id = kernel32.GetCurrentThreadId()
        self._hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._proc, None, 0)
        if not self._hook:
            err = ctypes.get_last_error()
            print(f"[piano-effect] 键盘钩子安装失败 (WinError {err})，特效将无法响应按键")
            return
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        user32.UnhookWindowsHookEx(self._hook)
        self._hook = None

    def _hook_proc(self, ncode, wparam, lparam):
        # 关键约束: 每个按键事件都必须调用 CallNextHookEx 把消息继续传下去，
        # 且回调内绝不能让异常逃逸，否则全系统键盘输入会被卡住
        try:
            if ncode == 0:
                vk = lparam.contents.vkCode
                if vk in self._vk_set:
                    if wparam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                        if vk not in self._down:  # 忽略按住不放产生的自动重复
                            self._down.add(vk)
                            self.keyPressed.emit(vk)
                    elif wparam in (WM_KEYUP, WM_SYSKEYUP):
                        self._down.discard(vk)
                        self.keyReleased.emit(vk)
        except Exception:
            pass
        try:
            return user32.CallNextHookEx(
                None, ncode, wparam, ctypes.cast(lparam, ctypes.c_void_p)
            )
        except Exception:
            return 0
