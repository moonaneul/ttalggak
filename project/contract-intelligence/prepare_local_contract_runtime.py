"""Windows-only isolated balanced development model install and synthetic trial.

Pinned to the team baseline, not a production model acceptance. This downloads
public weights and runtime only; model inference stays on authenticated loopback.
Run on the developer PC, not in the restricted agent environment.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import http.client
import json
import os
from pathlib import Path, PurePosixPath
import platform
import secrets
import shutil
import socket
import stat
import subprocess
import sys
import time
from urllib.request import Request, urlopen
from zipfile import ZipFile

import legal_kb as kb
from run_local_contract_trial import hash_file

REPO = "lmstudio-community/Qwen3-4B-Instruct-2507-GGUF"
REVISION = "4edb920b6f14e3b9284d4502a6485103d72cde05"
MODEL_NAME = "Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
# Independently verified on the pinned revision's Hugging Face file page.
MODEL_SHA = "8cdb57cbb880d313736a9bc4e3d3d2485f145b5e19cf33783746e753e82641fc"
RELEASE = "b12925"
MODEL_TREE = f"https://huggingface.co/api/models/{REPO}/tree/{REVISION}?recursive=true"
MODEL_URL = f"https://huggingface.co/{REPO}/resolve/{REVISION}/{MODEL_NAME}"
RELEASE_URL = f"https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/{RELEASE}"
ASSET_NAME = f"llama-{RELEASE}-bin-win-cpu-x64.zip"
ASSET_URL = f"https://github.com/ggml-org/llama.cpp/releases/download/{RELEASE}/{ASSET_NAME}"
HEADERS = {"User-Agent": "ttalggak-contract-local-runtime/1.0", "Accept": "application/json"}
ALIAS = "ttalggak-contract-qwen-balanced"


def metadata(url):
    with urlopen(Request(url, headers=HEADERS), timeout=30) as r:
        raw = r.read(4_000_001)
        kb.need(len(raw) <= 4_000_000, "PUBLIC_METADATA_SIZE_LIMIT")
        return json.loads(raw)


def verified_metadata(tree, release):
    weights = [x for x in tree if x.get("path") == MODEL_NAME]
    kb.need(len(weights) == 1, "PINNED_MODEL_NOT_FOUND")
    w = weights[0]
    kb.need(w.get("lfs", {}).get("oid") == MODEL_SHA and type(w.get("size")) is int
            and 1_000_000_000 <= w["size"] <= 4_000_000_000, "MODEL_METADATA_MISMATCH")
    kb.need(release.get("tag_name") == RELEASE and release.get("draft") is False, "RUNTIME_RELEASE_MISMATCH")
    assets = [x for x in release.get("assets", []) if x.get("name") == ASSET_NAME]
    kb.need(len(assets) == 1, "PINNED_CPU_RUNTIME_NOT_FOUND")
    a = assets[0]; digest = a.get("digest", "")
    import re
    kb.need(type(digest) is str and re.fullmatch(r"sha256:[0-9a-f]{64}", digest) is not None
            and type(a.get("size")) is int and 1_000_000 < a["size"] < 1_000_000_000
            and a.get("browser_download_url") == ASSET_URL, "RUNTIME_DIGEST_OR_ASSET_MISMATCH")
    return w["size"], a["size"], digest[7:]


def check_file(path, size, sha):
    kb.need(path.is_file() and path.stat().st_size == size and hash_file(path) == sha, "ARTIFACT_VERIFICATION_FAILED:" + path.name)
    return path


def download(url, target, size, sha):
    if target.exists(): return check_file(target, size, sha)
    pending = target.with_suffix(target.suffix + ".part")
    kb.need(not pending.exists(), "INCOMPLETE_DOWNLOAD_REQUIRES_REVIEW:" + pending.name)
    n = 0; tick = 128 * 1024 * 1024; digest = hashlib.sha256()
    print(f"[DOWNLOAD] {target.name}: {size:,} bytes", flush=True)
    with urlopen(Request(url, headers={"User-Agent": HEADERS["User-Agent"]}), timeout=90) as r, pending.open("xb") as out:
        for chunk in iter(lambda: r.read(1024 * 1024), b""):
            n += len(chunk); kb.need(n <= size, "DOWNLOAD_EXCEEDS_PINNED_SIZE")
            digest.update(chunk); out.write(chunk)
            if n >= tick:
                print(f"[DOWNLOAD] {target.name}: {n / size:.0%}", flush=True); tick += 128 * 1024 * 1024
    kb.need(n == size and digest.hexdigest() == sha, "DOWNLOADED_ARTIFACT_HASH_MISMATCH:" + target.name)
    pending.rename(target)
    return target


def checked_members(archive, target):
    members = archive.infolist(); seen = set(); total = 0; paths = []
    kb.need(0 < len(members) <= 2000, "RUNTIME_ARCHIVE_MEMBER_LIMIT")
    for info in members:
        name = info.filename; parts = PurePosixPath(name).parts
        kb.need(parts and not name.startswith("/") and "\\" not in name and ":" not in name
                and not any(p in ("..", ".") or p.endswith((".", " ")) for p in parts)
                and not stat.S_ISLNK(info.external_attr >> 16), "UNSAFE_RUNTIME_ARCHIVE_PATH")
        path = (target.joinpath(*parts)).resolve()
        kb.need(path.is_relative_to(target.resolve()) and path != target.resolve(), "RUNTIME_ARCHIVE_ESCAPE")
        key = str(path).casefold(); kb.need(key not in seen, "DUPLICATE_RUNTIME_ARCHIVE_PATH"); seen.add(key)
        total += info.file_size; kb.need(total <= 1_600_000_000, "RUNTIME_ARCHIVE_EXPANSION_LIMIT")
        paths.append((info, path))
    return paths


def install_archive(archive_path, target):
    """Never overwrite another runtime. Re-verify files on reuse against the ZIP."""
    with ZipFile(archive_path) as archive:
        paths = checked_members(archive, target)
        expected = {str(p).casefold() for info, p in paths if not info.is_dir()}
        if target.exists():
            actual = {str(p.resolve()).casefold() for p in target.rglob("*") if p.is_file()}
            kb.need(actual == expected, "EXISTING_RUNTIME_FILE_SET_DIFFERS")
            for info, path in paths:
                if info.is_dir(): continue
                with archive.open(info) as raw:
                    sha = hashlib.file_digest(raw, "sha256").hexdigest()
                check_file(path, info.file_size, sha)
        else:
            target.mkdir(parents=True, exist_ok=False)
            for info, path in paths:
                if info.is_dir(): path.mkdir(parents=True, exist_ok=True); continue
                path.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info) as raw, path.open("xb") as output: shutil.copyfileobj(raw, output, 1024 * 1024)
        servers = [p for info, p in paths if not info.is_dir() and p.name.lower() == "llama-server.exe"]
        kb.need(len(servers) == 1, "EXPECTED_LLAMA_SERVER_NOT_FOUND")
        return servers[0]


def hardware_gate():
    kb.need(sys.platform == "win32" and platform.machine().lower() in ("amd64", "x86_64"), "WINDOWS_X64_REQUIRED")
    class Memory(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in
                    ("totalPhys", "availPhys", "totalPage", "availPage", "totalVirtual", "availVirtual", "extended")]
    mem = Memory(); mem.length = ctypes.sizeof(mem)
    kb.need(bool(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem))), "MEMORY_CHECK_FAILED")
    print(f"[PC] RAM total={mem.totalPhys / 2**30:.1f} GiB available={mem.availPhys / 2**30:.1f} GiB", flush=True)
    kb.need(mem.totalPhys >= 7.5 * 2**30 and mem.availPhys >= 5 * 2**30, "INSUFFICIENT_AVAILABLE_MEMORY_FOR_DEVELOPMENT_TRIAL")


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0)); return sock.getsockname()[1]


def wait_for_server(proc, port, token):
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        kb.need(proc.poll() is None, "LOCAL_MODEL_SERVER_EXITED")
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            conn.request("GET", "/v1/models", headers={"Authorization": "Bearer " + token})
            response = conn.getresponse()
            if response.status == 200:
                result = json.loads(response.read(65536))
                if any(x.get("id") == ALIAS for x in result.get("data", [])): return
        except (OSError, http.client.HTTPException, ValueError): pass
        finally: conn.close()
        time.sleep(0.5)
    raise kb.Blocked("LOCAL_MODEL_SERVER_START_TIMEOUT")


def require_inference_auth(port):
    # Deliberately malformed JSON cannot trigger successful generation. Verify an
    # unauthenticated caller is denied before any synthetic prompt is submitted.
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request("POST", "/v1/chat/completions", b"{", {"Content-Type": "application/json"})
        result = conn.getresponse()
        kb.need(result.status in (401, 403), "MODEL_INFERENCE_AUTH_NOT_CONFIRMED")
    finally: conn.close()


def trial(server, weights, run, *, topic, case="application-saved", workflow="hybrid-source-bound", test_stage="full"):
    token = secrets.token_urlsafe(32); port = free_port()
    kb.need(port != 8097, "INDEPENDENT_PORT_COLLISION")
    # CPU avoids modifying or occupying the team's GPU provider configuration.
    # A single slot + 16K context is a proposed contract-stage development setting.
    cmd = [str(server), "-m", str(weights), "--host", "127.0.0.1", "--port", str(port),
           "--api-key", token, "--alias", ALIAS, "-c", "16384", "-np", "1", "-t", str(min(8, os.cpu_count() or 1)), "-ngl", "0"]
    childenv = os.environ.copy()
    for key in tuple(childenv):
        if key in ("OPENAI_API_KEY", "LAW_API_OC", "AI_LOCAL_MODEL_TOKEN", "CONTRACT_AI_SERVICE_TOKEN"):
            childenv.pop(key, None)
    childenv["CONTRACT_AI_LOCAL_MODEL_TOKEN"] = token
    with (run / "llama.log").open("xb") as log:
        proc = subprocess.Popen(cmd, cwd=server.parent, stdout=log, stderr=log, env=childenv,
                                creationflags=subprocess.CREATE_NO_WINDOW, shell=False)
        try:
            wait_for_server(proc, port, token)
            require_inference_auth(port)
            print(f"[READY] independent loopback model on port {port}; synthetic trial only", flush=True)
            result = subprocess.run([sys.executable, str(kb.HERE / "run_local_contract_trial.py"),
                                     "--confirmed-synthetic-local", "--confirmed-team-artifact-and-independent-server",
                                     "--model-file", str(weights), "--expected-model-sha", MODEL_SHA, "--alias", ALIAS,
                                     "--port", str(port), "--case", case, "--topic", topic, "--workflow", workflow, "--test-stage", test_stage,
                                     "--out", str(run / "result")], env=childenv, cwd=kb.HERE, timeout=1900 if topic == "ALL" else 600, check=False)
            return result.returncode
        finally:
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=8)
                except subprocess.TimeoutExpired: proc.kill(); proc.wait(timeout=8)
            print("[STOPPED] independent model process", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--confirmed-balanced-development-model", action="store_true")
    p.add_argument("--install-and-trial", action="store_true")
    p.add_argument("--verified-cache-only", action="store_true", help="Verify previously installed pinned Windows artifacts without network access")
    p.add_argument("--reuse-model", type=Path, help="Existing, read-only GGUF of the exact pinned SHA")
    p.add_argument("--topic", choices=("PAYMENT", "ALL"), default="PAYMENT")
    p.add_argument("--case", choices=("application-saved", "application-incomplete", "direct-saved", "review-payment-transfer-01", "payment-approval-delay-02"), default="application-saved")
    p.add_argument("--workflow", choices=("direct-draft", "hybrid-v1", "hybrid-v2", "hybrid-v3", "hybrid-v4", "hybrid-source-bound"), default="hybrid-source-bound")
    p.add_argument("--test-stage", choices=("full", "review-legal", "legal-only"), default="full")
    args = p.parse_args()
    lock = None; run = None; status = 1
    try:
        kb.need(args.confirmed_balanced_development_model and args.install_and_trial, "EXPLICIT_LOCAL_TRIAL_APPROVAL_REQUIRED")
        kb.need(args.test_stage == "full" or args.workflow in ("hybrid-source-bound", "hybrid-v3", "hybrid-v4"), "TARGETED_MODE_REQUIRES_CURRENT_HYBRID")
        hardware_gate()
        if args.verified_cache_only:
            kb.need(not args.reuse_model, "CACHE_ONLY_NO_OVERRIDE")
            root = Path.home() / "AppData" / "Local" / "ttalggak-contract-model-b12925"
            size, runtime_size, runtime_sha = 2497280448, 25565854, "bb77c3c30e86952e6d049f3ccfea9b87d7c8a68e43f69cd46be1a24930307c55"
            weights = check_file(root / MODEL_NAME, size, MODEL_SHA)
            archive = check_file(root / ASSET_NAME, runtime_size, runtime_sha)
            kb.need((root / "cpu").is_dir(), "CACHED_RUNTIME_REQUIRED")
        else:
            root = (Path(os.environ["LOCALAPPDATA"]) / "ttalggak-contract-model-b12925").resolve()
            root.mkdir(parents=True, exist_ok=True)
            lock_path = root / "install.lock"
            lock = lock_path.open("x", encoding="ascii"); lock.write(str(os.getpid())); lock.flush()
            size, runtime_size, runtime_sha = verified_metadata(metadata(MODEL_TREE), metadata(RELEASE_URL))
            print(f"[PINNED] {MODEL_NAME}; SHA256={MODEL_SHA}; runtime={RELEASE}", flush=True)
            if args.reuse_model:
                weights = check_file(args.reuse_model.resolve(), size, MODEL_SHA)
            else:
                # Detect the exact pinned named model in team's configured runtime only.
                team = os.getenv("SSAFY_AI_RUNTIME_DIR")
                candidate = Path(team).resolve() / MODEL_NAME if team else None
                if candidate and candidate.is_file(): weights = check_file(candidate, size, MODEL_SHA)
                else:
                    kb.need(shutil.disk_usage(root).free >= size + runtime_size + 2_000_000_000 or (root / MODEL_NAME).is_file(), "INSUFFICIENT_DISK_SPACE")
                    weights = download(MODEL_URL, root / MODEL_NAME, size, MODEL_SHA)
            archive = download(ASSET_URL, root / ASSET_NAME, runtime_size, runtime_sha)
        destination = root / "cpu"
        kb.need(destination.resolve().is_relative_to(root) and destination.resolve() != root, "RUNTIME_DESTINATION_ESCAPE")
        server = install_archive(archive, destination)
        run = kb.HERE / "data" / ("local-qwen-" + time.strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3))
        run.mkdir(parents=True, exist_ok=False)
        (run / "runtime.json").write_bytes(kb.canonical({"teamBaseline": "d47743e", "profile": "balanced", "repo": REPO,
            "revision": REVISION, "artifactSha256": MODEL_SHA, "runtimeRelease": RELEASE, "runtimeArchiveSha256": runtime_sha,
            "modelBytes": size, "runtimeBytes": runtime_size, "inferenceBoundary": "127.0.0.1_SYNTHETIC_ONLY", "externalInferenceCostUsd": 0}))
        status = trial(server, weights, run, topic=args.topic, case=args.case, workflow=args.workflow, test_stage=args.test_stage)
        print(f"LOCAL_CONTRACT_TRIAL_{'COMPLETED' if status == 0 else 'NEEDS_REVIEW'}; folder={run}", flush=True)
    except (kb.Blocked, OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        # No secret-bearing URLs/argv or tracebacks are emitted.
        error = str(exc) if isinstance(exc, kb.Blocked) else type(exc).__name__
        print(f"BLOCKED_LOCAL_RUNTIME: {error}; folder={run or 'not created'}", flush=True)
        status = 1
    finally:
        if lock is not None:
            lock.close(); lock_path.unlink()
    return status


if __name__ == "__main__": raise SystemExit(main())
