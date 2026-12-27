"""Run the integrated peer UI against an existing *local demo* v3 database."""
import argparse
from contextlib import closing
from datetime import datetime, timedelta, timezone
import http.client
import importlib.util
import json
import os
import re
from pathlib import Path
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time

from start_team import PROJECT, free_local_port, maven_command

CONTRACT = PROJECT / "contract-intelligence"
FRONT = PROJECT / "frontend-vue"
VITE = FRONT / "node_modules/vite/bin/vite.js"
sys.path.insert(0, str(CONTRACT))


def database(path):
    allowed = {"DB_HOST", "DB_PORT", "DB_USERNAME", "DB_PASSWORD", "V3_DB_NAME",
               "APP_DATABASE_EXPECTED_PACKAGE_VERSION"}
    values = {}
    if path:
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, sep, value = line.partition("=")
            if sep and key.strip() in allowed:
                values[key.strip()] = value.strip()
    else:
        values = {k: os.environ[k] for k in allowed if k in os.environ}
    if values.get("DB_HOST", "127.0.0.1") not in ("localhost", "127.0.0.1"):
        raise ValueError("DB_HOST는 로컬 주소만 지원합니다.")
    for key in ("DB_USERNAME", "DB_PASSWORD", "V3_DB_NAME"):
        if not values.get(key):
            raise ValueError(key + " 설정이 필요합니다.")
    if not values.get("DB_PORT", "3307").isdigit() or not 0 < int(values.get("DB_PORT", "3307")) <= 65535:
        raise ValueError("DB_PORT 설정을 확인하세요.")
    if not values["V3_DB_NAME"].isascii() or not values["V3_DB_NAME"].replace("_", "").isalnum():
        raise ValueError("V3_DB_NAME에는 영문, 숫자와 밑줄만 사용하세요.")
    if values["DB_USERNAME"].lower() == "root":
        raise ValueError("시연용 DB의 제한된 애플리케이션 계정을 사용하세요.")
    return values


def social_settings(path, port, signup=False, host="127.0.0.1"):
    """Only pass explicitly selected, local provider settings to the Java process."""
    if not path:
        if signup:
            raise ValueError("--social-signup-test에는 --social-env 파일이 필요합니다.")
        return {"APP_SOCIAL_ENABLED": "false"}
    if host not in ("127.0.0.1", "localhost"):
        raise ValueError("로컬 시연 주소만 지원합니다.")
    raw = path.expanduser().read_bytes()
    if path.suffix == ".dpapi":
        from law_credential import protect
        raw = protect(raw, decrypt=True)
    values = {}
    for line in raw.decode("utf-8-sig").splitlines():
        name, sep, value = line.partition("=")
        if sep and name.strip().startswith("APP_SOCIAL_"):
            values[name.strip()] = value.strip().strip('"').strip("'")
    settings = {}
    for provider in ("kakao", "naver"):
        prefix = f"APP_SOCIAL_{provider.upper()}_"
        client, secret, redirect = (prefix + key for key in ("CLIENT_ID", "CLIENT_SECRET", "REDIRECT_URI"))
        if not (values.get(client) or values.get(secret)):
            continue
        if not (values.get(client) and values.get(secret)):
            raise ValueError(f"{provider} CLIENT_ID와 CLIENT_SECRET을 모두 설정하세요.")
        callback = f"http://{host}:{port}/api/v1/social/callback/{provider}"
        if values.get(redirect) and values[redirect] != callback:
            raise ValueError(f"{redirect}와 등록한 콜백 주소를 {callback}으로 맞춰 주세요.")
        settings.update({client: values[client], secret: values[secret], redirect: callback})
    if not settings:
        raise ValueError("카카오 또는 네이버 앱 설정을 확인하세요.")
    return dict(settings, APP_SOCIAL_ENABLED="true")


def clean_env():
    names = {"PATH", "HOME", "USER", "LANG", "JAVA_HOME", "USERPROFILE", "WINDIR",
             "SYSTEMROOT", "COMSPEC", "PATHEXT", "TMPDIR", "TMP", "TEMP", "APPDATA",
             "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES", "HOMEDRIVE", "HOMEPATH"}
    return {k: v for k, v in os.environ.items() if k.upper() in names}


def wait_http(proc, port, path, status=200, seconds=90):
    end = time.monotonic() + seconds
    while proc.poll() is None and time.monotonic() < end:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            conn.request("GET", path)
            if conn.getresponse().status == status:
                return
        except (OSError, http.client.HTTPException):
            pass
        finally:
            conn.close()
        time.sleep(.4)
    raise RuntimeError("서버 준비 실패 " + path)


def bind_windows_demo_tree():
    """Keep this CLI and its descendants together, including Maven's forked JVM."""
    import ctypes as c
    from ctypes import wintypes as w

    class BasicLimits(c.Structure):
        _fields_ = [
            ("process_time", c.c_int64), ("job_time", c.c_int64), ("flags", w.DWORD),
            ("min_working_set", c.c_size_t), ("max_working_set", c.c_size_t),
            ("active_processes", w.DWORD), ("affinity", c.c_size_t),
            ("priority", w.DWORD), ("scheduling", w.DWORD),
        ]

    class ExtendedLimits(c.Structure):
        _fields_ = [("basic", BasicLimits), ("io_counters", c.c_uint64 * 6),
                    ("memory_limits_and_peaks", c.c_size_t * 4)]

    kernel = c.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateJobObjectW
    create.argtypes, create.restype = (c.c_void_p, w.LPCWSTR), w.HANDLE
    configure = kernel.SetInformationJobObject
    configure.argtypes, configure.restype = (w.HANDLE, c.c_int, c.c_void_p, w.DWORD), w.BOOL
    assign = kernel.AssignProcessToJobObject
    assign.argtypes, assign.restype = (w.HANDLE, w.HANDLE), w.BOOL
    kernel.GetCurrentProcess.restype = w.HANDLE
    job = create(None, None)
    if not job:
        raise c.WinError(c.get_last_error())
    limits = ExtendedLimits()
    limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not configure(job, 9, c.byref(limits), c.sizeof(limits)) or not assign(job, kernel.GetCurrentProcess()):
        error = c.get_last_error()
        kernel.CloseHandle(w.HANDLE(job))
        raise c.WinError(error)
    # The handle is non-inheritable. Keep it until this CLI exits so even a
    # wrapper that exits before stop() cannot leave a worker polling the DB.


def stop(proc):
    if proc.poll() is not None:
        return
    if os.name == "nt":
        proc.terminate()  # The job closes remaining descendants when the CLI exits.
    else:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
    try:
        proc.wait(timeout=12)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def legal_basis(index, requested, today):
    if requested is None:
        if index.as_of != today:
            raise ValueError("오늘 검증된 자료가 필요합니다. 과거 자료는 --demo-law-date로 기준일을 명시하세요.")
        return ""
    if requested != index.as_of or requested > today:
        raise ValueError("시연 기준일은 검증된 법령 자료의 날짜와 같고 오늘보다 늦지 않아야 합니다.")
    return requested


def select_device(listing, requested):
    """Choose a dedicated GPU, never the first adapter by ordinal or shared RAM size."""
    devices = {}
    for match in re.finditer(r"^\s*((?:Vulkan|CUDA|Metal)\d+): (.+?) \(\d+ MiB, (\d+) MiB free\)\s*$",
                             listing, re.MULTILINE):
        device, label, free = match.groups()
        devices[device] = (int(free), label)
    if requested != "auto":
        if requested not in devices:
            raise ValueError("--device 장치가 없습니다. 지정한 llama-server의 --list-devices 결과를 확인하세요.")
        return requested, devices[requested][0]
    candidates = [(free, device) for device, (free, label) in devices.items()
                  if free >= 4096 and re.search(r"NVIDIA|GeForce|Radeon (?:Pro |RX )|Intel.*Arc A\d", label, re.I)]
    free, device = max(candidates, default=(0, "cpu"))
    return device, free


def detect_device(server, requested):
    if requested == "cpu":
        return "cpu", 0
    try:
        result = subprocess.run([str(server), "--list-devices"], cwd=server.parent, env=clean_env(),
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=12,
                                encoding="utf-8", errors="replace", check=True)
    except (subprocess.SubprocessError, OSError) as exc:
        if requested != "auto":
            raise ValueError("GPU 장치 목록 확인 실패") from exc
        return "cpu", 0
    return select_device(result.stdout, requested)


def inference_options(device, free_mib, context, dual):
    if device == "cpu":
        return ["-ngl", "0"]
    # The two independent servers load the same weights but must keep separate
    # credentials and KV state. Let llama.cpp reduce offload, never context.
    options = ["--device", device, "-sm", "none", "-ngl", "auto", "-fit", "on",
               "-fitc", str(context), "-fitt", "512", "-ub", "128"]
    if dual and context > 8192 and free_mib < 9600:
        options += ["-fa", "on", "-ctk", "q8_0", "-ctv", "q8_0"]
    return options


def warm_gpu(port, token):
    """Compile GPU kernels locally during Java startup without any user input."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=35)
    try:
        body = json.dumps({"prompt": "local startup test " * 100, "n_predict": 2,
                           "temperature": 0, "cache_prompt": False})
        conn.request("POST", "/completion", body,
                     {"Authorization": "Bearer " + token, "Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError("GPU 예열 실패. 로컬 모델 서비스 설정을 확인하세요.")
        response.read(65536)
    except (OSError, http.client.HTTPException):
        raise RuntimeError("GPU 예열 연결 실패. 로컬 모델 로그를 확인하세요.") from None
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, help="기존 로컬 시연 DB 설정. 생략하면 환경변수 사용")
    parser.add_argument("--social-env", type=Path, help="로컬 카카오·네이버 앱 설정 파일")
    parser.add_argument("--social-localhost", action="store_true", help="등록한 콜백과 브라우저에 localhost 사용")
    parser.add_argument("--social-signup-test", action="store_true", help="시연용 약관에서 소셜 가입도 허용")
    parser.add_argument("--model", type=Path, required=True, help="Qwen3-4B-Instruct-2507-Q4_K_M.gguf")
    parser.add_argument("--llama-server", type=Path, required=True)
    parser.add_argument("--device", default="auto", help="auto, cpu 또는 --list-devices에 표시된 GPU ID")
    law = parser.add_mutually_exclusive_group()
    law.add_argument("--legal-dir", type=Path, help="검증 완료한 verification-... 폴더. 지정 시 계약 AI까지 구동")
    law.add_argument("--legal-auto", action="store_true", help="서울 당일 검증본을 자동 준비하고 날짜 전환 시 다시 읽기")
    parser.add_argument("--demo-law-date", help="로컬 시연 전용 법령 기준일 (YYYY-MM-DD). 거래 시간에는 영향 없음")
    parser.add_argument("--port", type=int, default=5176)
    parser.add_argument("--smoke", action="store_true", help="서비스를 실제 기동하고 공고 조회 후 종료")
    parser.add_argument("--check", action="store_true", help="실행 전 파일과 설정만 점검")
    args = parser.parse_args()
    if args.demo_law_date is not None and not args.legal_dir:
        parser.error("--demo-law-date에는 --legal-dir이 필요합니다.")
    demo_day = ""
    if not 1024 <= args.port <= 65535:
        parser.error("사용 가능한 1024~65535 포트를 지정하세요.")
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", args.port))
        except OSError:
            parser.error("이미 사용 중인 포트입니다. --port로 다른 포트를 지정하세요.")
    env_file = args.env_file.expanduser().resolve() if args.env_file else None
    db = database(env_file)
    browser_host = "localhost" if args.social_localhost else "127.0.0.1"
    social = social_settings(args.social_env, args.port, args.social_signup_test, browser_host)
    model = args.model.expanduser().resolve()
    server = args.llama_server.expanduser().resolve()
    node = shutil.which("node")
    if not server.is_file() or not os.access(server, os.X_OK):
        parser.error("실행 가능한 llama-server 경로를 확인하세요.")
    if not node or not VITE.is_file():
        parser.error("Node.js와 frontend-vue의 pnpm 의존성을 확인하세요.")
    if not shutil.which("java") and not os.getenv("JAVA_HOME"):
        parser.error("JDK 21이 필요합니다.")
    if not all(importlib.util.find_spec(name) for name in ("fastapi", "uvicorn", "pydantic")):
        parser.error("ai-service 가상환경의 Python으로 실행하세요.")
    from prepare_local_contract_runtime import ALIAS, MODEL_SHA, check_file, wait_for_server, require_inference_auth
    from legal_kb import Blocked
    try:
        check_file(model, 2497280448, MODEL_SHA)
    except Blocked:
        parser.error("검증 모델의 용량 또는 SHA-256이 다릅니다.")
    legal = None
    daily_settings = {}
    ui_settings = {}
    if args.legal_auto:
        from daily_laws import ACTIVE, DailyIndex, update
        from refresh_laws import today
        if not ACTIVE.exists() or json.loads(ACTIVE.read_bytes()).get("asOfKst") != today():
            result = update()
            if result["status"] != "VERIFIED":
                parser.error("법령 자동 검증 " + result["status"] + " · data/daily/status.json 확인")
        loader = DailyIndex()
        index = loader.current()
        legal = {"CONTRACT_AI_DAILY": "1"}
        daily_settings["CONTRACT_AI_DAILY_FILE"] = str(ACTIVE)
        ui_settings["VITE_LEGAL_PROOF"] = json.dumps(loader.record["proof"], ensure_ascii=False, separators=(",", ":"))
    if args.legal_dir:
        from legal_snapshots import configured_index, refresh_settings
        try:
            legal = refresh_settings(args.legal_dir.expanduser())
            index = configured_index(legal)
        except (Blocked, KeyError, ValueError, OSError):
            parser.error("법령 검증 폴더 및 해당 원본과 DB 내보내기를 확인하세요.")
        try:
            today = datetime.now(timezone(timedelta(hours=9))).date().isoformat()
            demo_day = legal_basis(index, args.demo_law_date, today)
        except ValueError as exc:
            parser.error(str(exc))
        if demo_day:
            print("로컬 시연 전용 법령 기준일", demo_day, "· 이후 개정 미반영", flush=True)
    mvn = maven_command(env_file or PROJECT / ".env", args.social_signup_test)
    if not shutil.which(mvn[0]):
        parser.error("Maven 3.10.2 또는 실행 가능한 mvnw가 필요합니다.")
    print("파일·설정 점검 완료. DB 접속과 모델 실행은 기동 시 확인합니다.", flush=True)
    device, free_mib = detect_device(server, args.device)
    print("추론 장치", device, "· 외부 모델 호출 없음", flush=True)
    if args.check:
        return

    if os.name == "nt":
        bind_windows_demo_tree()
    logs = Path(tempfile.mkdtemp(prefix="ddalkkak-team-"))
    print("로컬 로그 폴더", logs, flush=True)
    children = []
    def launch(name, cmd, cwd, **settings):
        with (logs / (name + ".log")).open("wb") as output:
            child = subprocess.Popen(cmd, cwd=cwd, env=clean_env() | settings, stdout=output,
                                     stderr=subprocess.STDOUT, start_new_session=os.name != "nt")
        children.append(child)
        return child

    gpu_servers = []

    def engine(name, size):
        port, key = free_local_port(), secrets.token_urlsafe(32)
        while port in (8097, args.port):
            port = free_local_port()
        common = [str(server), "-m", str(model), "--host", "127.0.0.1", "--port", str(port),
                  "--alias", ALIAS, "-c", str(size), "-np", "1", "-t", str(min(5, os.cpu_count() or 1))]
        options = inference_options(device, free_mib, size, bool(legal))
        process = launch(name, common + options, server.parent, LLAMA_API_KEY=key)
        try:
            wait_for_server(process, port, key)
        except Blocked as exc:
            if (args.device != "auto" or device == "cpu" or str(exc) != "LOCAL_MODEL_SERVER_EXITED"
                    or process.poll() is None):
                raise
            # Keep the failed launch log. No inference request has been submitted.
            print(name, "GPU 초기화 실패, CPU로 한 번 기동합니다.", flush=True)
            children.remove(process)
            process = launch(name + "-cpu", common + ["-ngl", "0"], server.parent, LLAMA_API_KEY=key)
            wait_for_server(process, port, key)
        else:
            if device != "cpu":
                gpu_servers.append((port, key))
        require_inference_auth(port)
        return str(port), key

    def api(name, module, cwd, **settings):
        port = free_local_port()
        cmd = [sys.executable, "-B", "-m", "uvicorn", module, "--host", "127.0.0.1",
               "--port", str(port), "--no-access-log", "--no-proxy-headers"]
        factory = module.endswith(":create_app")
        proc = launch(name, cmd + (["--factory"] if factory else []), cwd, PYTHONUTF8="1", **settings)
        wait_http(proc, port, "/" if factory else "/health", 404 if factory else 200)
        return port

    try:
        port, key = engine("model", 8192)
        token = secrets.token_urlsafe(32)
        ai = api("ai", "app.main:app", PROJECT / "ai-service", AI_SERVICE_TOKEN=token,
                 AI_LOCAL_MODEL_TOKEN=key, AI_LOCAL_MODEL_PORT=port, AI_LOCAL_MODEL_TIMEOUT_SECONDS="80",
                 AI_MODEL_BUILD="Qwen3-4B-Instruct-2507-Q4_K_M")
        print("상담·추천·비교·변경·검수 안내 서비스 준비 완료", flush=True)
        opts = {}
        # The disposable launcher owns these files and the matching MySQL instance.
        if env_file is None and os.environ.get("PEER_DEMO_TEMP_STORAGE"):
            storage = Path(os.environ["PEER_DEMO_TEMP_STORAGE"]).resolve(strict=True)
            opts.update(DOCUMENT_STORAGE_DIRECTORY=str(storage / "documents"),
                        AI_SNAPSHOT_DIRECTORY=str(storage / "ai-requests"))
        if legal:
            port, key = engine("contract-model", 16384)
            auth = secrets.token_urlsafe(32)
            contract = api("contract", "contract_api:create_app", CONTRACT, **legal,
                           CONTRACT_AI_SERVICE_TOKEN=auth, CONTRACT_AI_LOCAL_MODEL_TOKEN=key,
                           CONTRACT_AI_MODEL_PORT=port, CONTRACT_AI_MODEL_FILE=str(model),
                           CONTRACT_AI_PAYMENT_ENABLED="1", CONTRACT_AI_CLAUSES_ENABLED="1")
            opts.update(**daily_settings, APP_CONTRACTINTELLIGENCE_ENABLED="true", APP_CONTRACT_INTELLIGENCE_ENABLED="true",
                        APP_CONTRACTINTELLIGENCE_PORT=str(contract), APP_CONTRACT_INTELLIGENCE_PORT=str(contract),
                        CONTRACT_AI_SERVICE_TOKEN=auth, CONTRACT_AI_SNAPSHOT_SHA256=index.snapshot,
                        CONTRACT_AI_DEMO_LAW_DATE=demo_day)
            print("계약 검토 서비스 준비 완료", index.as_of, flush=True)
        else:
            print("계약 AI 꺼짐. --legal-dir을 지정하지 않았습니다.", flush=True)
        java_port = free_local_port()
        origin = f"http://{browser_host}:{args.port}"
        java = launch("java", mvn, PROJECT / "backend-java", **db, **opts,
                      JAVA_PORT=str(java_port), SERVER_ADDRESS="127.0.0.1", **social,
                      APP_CORS_ALLOWED_ORIGINS=origin, SESSION_COOKIE_SECURE="false",
                      SERVER_SERVLET_SESSION_COOKIE_NAME="DLKPEER" + str(args.port),
                      AI_BASE_URL=f"http://127.0.0.1:{ai}", AI_SERVICE_TOKEN=token,
                      AI_WORKER_ENABLED="true", MATCHING_WORKER_ENABLED="true", AI_TIMEOUT_SECONDS="100")
        for model_port, model_key in gpu_servers:
            warm_gpu(model_port, model_key)
        wait_http(java, java_port, "/api/v1/registration-policy", seconds=240)
        wait_http(java, java_port, "/api/v1/postings?limit=1", seconds=15)
        flag = "true" if legal else "false"
        vite = launch("vue", [node, str(VITE), "--host", "127.0.0.1", "--port", str(args.port), "--strictPort"],
                      FRONT, DL_JAVA_ORIGIN=f"http://127.0.0.1:{java_port}", VITE_CONTRACT_INTELLIGENCE_ENABLED=flag,
                      VITE_DEMO_LAW_DATE=demo_day,
                      VITE_CONTRACT_PAYMENT_REVIEW=flag, VITE_CONTRACT_CLAUSES_ENABLED=flag, **ui_settings)
        wait_http(vite, args.port, "/team/")
        wait_http(vite, args.port, "/api/v1/postings?limit=1")
        if args.social_env:
            with closing(http.client.HTTPConnection("127.0.0.1", args.port, timeout=5)) as conn:
                conn.request("GET", "/api/v1/social/status")
                status = json.load(conn.getresponse())["data"]
            for provider in ("kakao", "naver"):
                if f"APP_SOCIAL_{provider.upper()}_CLIENT_ID" in social and not status.get(provider + "Enabled"):
                    raise RuntimeError(f"{provider} 소셜 로그인 구성을 확인하세요.")
            if args.social_signup_test and not status.get("testSignupEnabled"):
                raise RuntimeError("소셜 가입은 시연용 약관에서만 사용할 수 있습니다.")
        print("딸깍", origin + "/team/#/", flush=True)
        if args.smoke:
            return
        while all(child.poll() is None for child in children):
            time.sleep(1)
        raise RuntimeError("실행 중인 서비스가 종료됐습니다.")
    finally:
        for child in reversed(children):
            stop(child)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (ValueError, RuntimeError, OSError) as error:
        raise SystemExit(str(error)) from None
