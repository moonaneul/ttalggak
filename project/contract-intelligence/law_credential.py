"""User-bound Windows DPAPI storage. The API credential never enters argv or logs."""
import ctypes
from ctypes import wintypes as w
import os
from pathlib import Path
import tempfile


class Blob(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]


def protect(data, decrypt=False):
    src = Blob(len(data), (ctypes.c_ubyte * len(data)).from_buffer_copy(data))
    dst = Blob()
    api = ctypes.windll.crypt32
    call = api.CryptUnprotectData if decrypt else api.CryptProtectData
    if not call(ctypes.byref(src), None, None, None, None, 1, ctypes.byref(dst)):
        raise OSError("LAW_CREDENTIAL_UNAVAILABLE")
    try:
        return ctypes.string_at(dst.data, dst.size)
    finally:
        ctypes.windll.kernel32.LocalFree(dst.data)


def location():
    return Path(os.environ["LOCALAPPDATA"]) / "ttalggak-contract-tools" / "law-api-oc.dpapi"


def read_oc():
    value = os.getenv("LAW_API_OC", "").strip()
    return value or protect(location().read_bytes(), decrypt=True).decode("utf-8")


def setup():
    import tkinter as tk
    from tkinter import simpledialog
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    value = simpledialog.askstring("딸깍 | 법령 자동 검증",
        "국가법령정보센터 Open API의 OC를 한 번 입력해 주세요.\n"
        "확인을 누르면 현재 Windows 계정으로 암호화하여 이 PC에 저장합니다.\n"
        "매일 law.go.kr의 현행 법령 12건을 조회하는 데 사용합니다.",
        show="*", parent=root)
    root.destroy()
    value = (value or "").strip()
    if not value or not value.isprintable() or any(c.isspace() for c in value) or value.startswith(
            ("glpat-", "sk-", "https://", "http://")):
        raise SystemExit("CANCELLED_OR_INVALID")
    path = location()
    path.parent.mkdir(parents=True, exist_ok=True)
    encrypted = protect(value.encode("utf-8"))
    if protect(encrypted, decrypt=True).decode("utf-8") != value:
        raise SystemExit("CREDENTIAL_CHECK_FAILED")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(encrypted)
    os.replace(f.name, path)
    print("WINDOWS_USER_CREDENTIAL_READY")


if __name__ == "__main__":
    setup()
