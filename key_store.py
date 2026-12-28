"""Optional current-user Windows DPAPI key storage. Never expose secrets over HTTP."""

import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
from getpass import getpass
import os


class Blob(c.Structure):
    _fields_ = [("size", w.DWORD), ("ptr", c.c_void_p)]


def convert(raw, decode=False):
    buf = c.create_string_buffer(raw)
    data = Blob(len(raw), c.addressof(buf))
    result = Blob()
    func = (
        c.windll.crypt32.CryptUnprotectData
        if decode
        else c.windll.crypt32.CryptProtectData
    )
    if not func(c.byref(data), None, None, None, None, 1, c.byref(result)):
        raise OSError("DPAPI")
    try:
        return c.string_at(result.ptr, result.size)
    finally:
        c.windll.kernel32.LocalFree(c.c_void_p(result.ptr))


KEYS = {"SAUCENAO_API_KEY": "SauceNAO", "TRACE_MOE_KEY": "trace.moe"}


def location(k):
    return Path(__file__).resolve().parent / "data" / (k + ".bin")


values = {}


def load_keys():
    for k in KEYS:
        f = location(k)
        if os.environ.get(k):
            values[k] = os.environ.pop(k)
        elif f.exists():
            try:
                values[k] = convert(f.read_bytes(), True).decode()
            except Exception:
                print(KEYS[k] + " 密钥读取失败，请重新设置。")


if __name__ == "__main__":
    for k, name in KEYS.items():
        f = location(k)
        value = getpass(name + " Key（输入隐藏，直接回车保留，输入 - 移除）> ").strip()
        if value == "-":
            f.unlink(missing_ok=True)
        elif value:
            if not value.isascii() or not value.isprintable():
                print("无效字符，未保存")
                continue
            f.parent.mkdir(exist_ok=True)
            f.write_bytes(convert(value.encode()))
            print("已由当前 Windows 用户加密保存")
    print("重新启动工作台后生效")
