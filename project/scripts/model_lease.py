"""One Windows model lease for every configured 딸깍 checkout."""
from contextlib import contextmanager
from contextvars import ContextVar
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
from uuid import uuid4


SETTING = "DDALKKAK_HANDOFF_DIR"
POLICY = "MODEL_LEASE.json"
LOCK = "model.lease"
_active = ContextVar("active_model_lease", default=None)


class ModelLeaseBusy(RuntimeError):
    """The shared lock is held by an independent model runner."""


def handoff_dir(checkout, explicit=None):
    config_file = Path(checkout).resolve() / ".harness/local.json"
    config = json.loads(config_file.read_text(encoding="utf-8-sig")) if config_file.is_file() else {}
    settings = [value for value in (explicit, os.getenv(SETTING), config.get("handoff_dir")) if value]
    if not settings:
        raise ValueError(f"Set {SETTING} or .harness/local.json handoff_dir before using shared resources.")
    if any(not Path(value).is_absolute() for value in settings):
        raise ValueError("The shared handoff path must be absolute.")
    roots = {Path(value).resolve(strict=True) for value in settings}
    if len(roots) != 1:
        raise ValueError("Shared handoff settings disagree. Use the same path in each setting.")
    return roots.pop()


def lease_policy(shared):
    policy = json.loads((shared / POLICY).read_text(encoding="utf-8-sig"))
    if Path(policy["handoff_dir"]).resolve(strict=True) != shared:
        raise ValueError("The handoff policy belongs to a different shared directory.")
    legacy = Path(policy["legacy_lease_file"])
    if not legacy.is_absolute() or legacy.resolve(strict=True) == (shared / LOCK).resolve():
        raise ValueError("The previous and current coordination paths must be distinct.")
    return policy


@contextmanager
def legacy_read_guard(path):
    """Deny old runners a write handle without editing the old lease or its permissions."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    open_file = kernel.CreateFileW
    open_file.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                          wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    open_file.restype = wintypes.HANDLE
    close = kernel.CloseHandle
    close.argtypes = (wintypes.HANDLE,)
    close.restype = wintypes.BOOL
    # GENERIC_READ, FILE_SHARE_READ, OPEN_EXISTING. Sharing checks are symmetric on Windows.
    handle = open_file(str(path), 0x80000000, 1, None, 3, 0x80, None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield
    finally:
        close(handle)


@contextmanager
def take_model_lease(workspace=None, *, checkout, reuse=False):
    """The positional workspace argument remains accepted by existing evaluators."""
    import msvcrt

    checkout = Path(checkout).resolve()
    shared = handoff_dir(checkout)
    path = shared / LOCK
    active = _active.get()
    if active and reuse and active[:2] == (checkout, path):
        yield active[2]
        return
    policy = lease_policy(shared)
    if policy.get("active") is not True:
        raise RuntimeError("Model execution is paused until both Work checkouts verify the handoff migration.")
    known = {Path(value).resolve() for value in policy["participants"].values()}
    if checkout not in known:
        raise ValueError("This checkout is not registered for the shared model lease.")
    owner = {"checkout": str(checkout), "pid": os.getpid(),
             "run_id": uuid4().hex, "lease_file": str(path)}
    with legacy_read_guard(Path(policy["legacy_lease_file"])):
        with os.fdopen(os.open(path, os.O_RDWR | os.O_CREAT | os.O_BINARY, 0o600), "r+b") as stream:
            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error:
                raise ModelLeaseBusy(f"Another runner holds the shared model lease at {path}.") from error

            def record(status):
                stream.seek(1)
                stream.write((json.dumps({**owner, "status": status}) + "\n").encode("utf-8"))
                stream.truncate()
                stream.flush()

            token = _active.set((checkout, path, owner))
            try:
                record("ACTIVE")
                yield owner
            finally:
                try:
                    record("RELEASED")
                finally:
                    _active.reset(token)
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
