"""Run the current team app on the localhost origin registered for OAuth."""
import argparse
from getpass import getpass
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

PROJECT = Path(__file__).resolve().parents[1]
PROVIDERS = {"naver": "네이버", "kakao": "카카오"}


def java_environment(env_file: Path, origin: str, port: int) -> dict[str, str]:
    file_values = {
        key.strip(): value.strip()
        for line in env_file.read_text(encoding="utf-8").splitlines()
        if "=" in line and not line.lstrip().startswith("#")
        for key, value in [line.split("=", 1)]
    }
    env = file_values | os.environ.copy()
    if env.get("DB_HOST", "127.0.0.1") not in {"localhost", "127.0.0.1"}:
        raise SystemExit("팀 미리보기에는 로컬 개발 DB 주소를 사용해 주세요.")
    env.update(JAVA_PORT=str(port), APP_SOCIAL_ENABLED="true", SESSION_COOKIE_SECURE="false",
               APP_CORS_ALLOWED_ORIGINS=origin)
    env.setdefault("AI_WORKER_ENABLED", "false")
    env.setdefault("MATCHING_WORKER_ENABLED", "false")

    for provider, name in PROVIDERS.items():
        prefix = f"APP_SOCIAL_{provider.upper()}"
        for suffix, label in [("CLIENT_ID", "앱 클라이언트 ID"), ("CLIENT_SECRET", "클라이언트 시크릿")]:
            key = f"{prefix}_{suffix}"
            if not env.get(key):
                if not sys.stdin.isatty():
                    raise SystemExit(f"{name} {label} 설정이 필요합니다. 터미널에서 실행해 주세요.")
                env[key] = getpass(f"{name} {label}: ").strip()
            if not env[key]:
                raise SystemExit(f"{name} {label}을 입력해 주세요.")
        env[f"{prefix}_REDIRECT_URI"] = f"{origin}/api/v1/social/callback/{provider}"
    return env


def maven_command(env_file: Path, social_signup_test: bool) -> list[str]:
    executable = "mvn.cmd" if os.name == "nt" else "mvn"
    tools = env_file.parent / ".tools"
    bundled = sorted(tools.glob(f"apache-maven-*/bin/{executable}"), reverse=True)
    wrapper = PROJECT / "backend-java" / ("mvnw.cmd" if os.name == "nt" else "mvnw")
    maven = os.environ.get("TEAM_MAVEN") or (bundled[0] if bundled else shutil.which(executable) or wrapper)
    command = [str(maven), "-B", "-ntp"]
    cache = os.environ.get("TEAM_MAVEN_REPO") or (tools / "m2" if (tools / "m2").is_dir() else None)
    if cache:
        command.append("-Dmaven.repo.local=" + str(cache))
    profiles = "db,v3,social-signup-test" if social_signup_test else "db,v3"
    return command + ["spring-boot:run", f"-Dspring-boot.run.profiles={profiles}"]


def start(command: list[str], cwd: Path, env: dict[str, str], log: Path) -> subprocess.Popen:
    with log.open("w", encoding="utf-8") as output:
        return subprocess.Popen(command, cwd=cwd, env=env, stdout=output,
                                stderr=subprocess.STDOUT, start_new_session=os.name != "nt")


def localhost_in_use(port: int) -> bool:
    try:
        with socket.create_connection(("localhost", port), timeout=1):
            return True
    except ConnectionRefusedError:
        return False


def free_local_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def local_ai_command(env_file: Path, backend_env: dict[str, str], ai_project: Path) -> tuple[list[str], dict[str, str], str]:
    model = backend_env.get("AI_LOCAL_OLLAMA_MODEL") or "qwen2.5:3b"
    try:
        with urlopen("http://127.0.0.1:11434/api/tags", timeout=3) as response:
            installed = {entry["name"] for entry in json.load(response)["models"]}
    except (OSError, ValueError, KeyError):
        raise SystemExit("로컬 AI를 사용하려면 Ollama를 먼저 실행해 주세요.") from None
    if model not in installed:
        raise SystemExit(f"Ollama에 {model} 모델을 설치해 주세요.")

    executable = Path("Scripts/python.exe") if os.name == "nt" else Path("bin/python")
    interpreters = (root / "ai-service/.venv" / executable for root in (ai_project, PROJECT, env_file.parent))
    python = next((path for path in interpreters if path.is_file()), None)
    if not python:
        raise SystemExit("ai-service의 Python 가상환경과 의존성을 설치해 주세요.")

    port = free_local_port()
    origin = f"http://127.0.0.1:{port}"
    token = secrets.token_urlsafe(32)
    backend_env.update(AI_BASE_URL=origin, AI_SERVICE_TOKEN=token, AI_WORKER_ENABLED="true", AI_TIMEOUT_SECONDS="90")
    ai_env = {key: value for key, value in os.environ.items()
              if not key.startswith(("APP_SOCIAL_", "DB_", "V3_DB_", "MYSQL_", "JWT_"))}
    ai_env.update(AI_SERVICE_TOKEN=token, AI_LOCAL_MODEL_PORT="11434", AI_LOCAL_OLLAMA_MODEL=model,
                  AI_LOCAL_MODEL_TOKEN=secrets.token_urlsafe(32), AI_LOCAL_MODEL_TIMEOUT_SECONDS="75")
    command = [str(python), "-B", "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)]
    return command, ai_env, origin


def wait_for_local_ai(process: subprocess.Popen, origin: str, logs: Path) -> None:
    deadline = time.monotonic() + 20
    while process.poll() is None and time.monotonic() < deadline:
        try:
            with urlopen(origin + "/health", timeout=2) as response:
                if json.load(response)["status"] == "UP":
                    return
        except (OSError, ValueError, KeyError):
            pass
        time.sleep(0.25)
    raise SystemExit(f"로컬 AI 서버 실행에 실패했습니다. 로그 위치 {logs}")


def listener_pids(*filters: str) -> set[int]:
    result = subprocess.run(["lsof", "-nP", *filters, "-sTCP:LISTEN", "-Fp"],
                            capture_output=True, text=True)
    if result.returncode not in (0, 1):
        raise SystemExit("기존 서버의 실행 정보를 확인할 수 없습니다.")
    return {int(line[1:]) for line in result.stdout.splitlines() if line.startswith("p")}


def process_directory(pid: int) -> Path | None:
    result = subprocess.run(["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"],
                            capture_output=True, text=True)
    paths = [Path(line[1:]).resolve() for line in result.stdout.splitlines() if line.startswith("n")]
    return paths[0] if len(paths) == 1 else None


def stop_previous_frontend(port: int, previous_project: Path) -> set[int]:
    pids = listener_pids(f"-iTCP:{port}")
    if len(pids) != 1:
        raise SystemExit(f"localhost:{port}의 기존 프로세스를 한 개로 확인할 수 없습니다.")
    pid = pids.pop()
    if process_directory(pid) != (previous_project / "frontend-vue").resolve():
        raise SystemExit("기존 딸깍 프런트 실행 경로가 일치하지 않습니다. 기존 서버를 직접 종료해 주세요.")
    backend = (previous_project / "backend-java").resolve()
    old_java = {java for java in listener_pids("-a", "-c", "java", "-iTCP")
                if process_directory(java) == backend}
    if len(old_java) > 1:
        raise SystemExit("기존 딸깍 Java 실행이 여러 개입니다. 교체할 서버를 확인해 주세요.")
    os.kill(pid, signal.SIGTERM)
    return old_java


def wait_for_previous_team(port: int, processes: list[subprocess.Popen], logs: Path, ready: str,
                           previous_project: Path | None = None) -> None:
    old_java: set[int] = set()
    if previous_project:
        print(f"{ready} 기존 localhost:{port} 딸깍을 최신 실행으로 교체합니다.", flush=True)
        old_java = stop_previous_frontend(port, previous_project)
    else:
        print(f"{ready} 기존 localhost:{port} 서버를 실행한 터미널에서 Ctrl+C를 눌러 주세요.", flush=True)
    deadline = time.monotonic() + 30 if previous_project else None
    while localhost_in_use(port) or (old_java and old_java & listener_pids("-a", "-c", "java", "-iTCP")):
        if any(process.poll() is not None for process in processes):
            raise SystemExit(f"팀 서버가 종료되었습니다. 로그 위치 {logs}")
        if deadline and time.monotonic() > deadline:
            raise SystemExit("기존 딸깍 Java가 종료되지 않았습니다. 기존 실행을 종료한 후 다시 시작해 주세요.")
        time.sleep(1)


def wait_until_ready(origin: str, processes: list[subprocess.Popen], logs: Path,
                     *, frontend: bool = True, social_signup_test: bool = False) -> None:
    limit = time.monotonic() + 150
    while time.monotonic() < limit:
        if any(process.poll() is not None for process in processes):
            raise SystemExit(f"팀 서버 실행에 실패했습니다. 로그 위치 {logs}")
        try:
            with urlopen(origin + "/api/v1/social/status", timeout=2) as response:
                status = json.load(response)["data"]
            if all(status.get(name + "Enabled") for name in PROVIDERS):
                if social_signup_test and not status.get("testSignupEnabled"):
                    raise SystemExit("소셜 가입 검증에는 DRAFT 가입 안내가 적용된 개발 DB가 필요합니다.")
                if not frontend:
                    return
                with urlopen(origin + "/team/", timeout=2) as response:
                    if response.status == 200:
                        return
        except (OSError, ValueError, KeyError):
            pass
        time.sleep(0.5)
    raise SystemExit(f"팀 서버 준비 시간이 초과되었습니다. 로그 위치 {logs}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, default=PROJECT / ".env",
                        help="기존 딸깍 개발 DB 설정 파일")
    parser.add_argument("--port", type=int, default=5173, help="제공자에 등록한 localhost 포트")
    parser.add_argument("--wait-for-current", action="store_true",
                        help="새 Java가 준비된 후 기존 팀 서버의 종료를 기다림")
    parser.add_argument("--replace-current-from", type=Path,
                        help="확인한 기존 딸깍 프로젝트의 프런트 서버만 종료하고 교체 (lsof 필요)")
    parser.add_argument("--social-signup-test", action="store_true",
                        help="DRAFT 개발 환경에서 회원가입 화면의 소셜 가입을 활성화")
    parser.add_argument("--local-ai", action="store_true",
                        help="Ollama에 연결한 로컬 AI 서비스를 팀 서버와 함께 실행")
    parser.add_argument("--ai-project", type=Path, default=PROJECT,
                        help="기존 AI 서비스와 ai-preview가 있는 프로젝트 경로")
    parser.add_argument("--storage-root", type=Path,
                        help="기존 문서 및 AI 요청 파일을 보관하는 storage 디렉터리")
    args = parser.parse_args()
    env_file = args.env_file.expanduser().resolve()
    if not 1 <= args.port <= 65535:
        parser.error("포트는 1~65535 사이여야 합니다.")
    if not env_file.is_file():
        parser.error("기존 개발 DB의 .env 파일을 --env-file로 지정해 주세요.")
    previous_project = args.replace_current_from.expanduser().resolve() if args.replace_current_from else None
    if previous_project:
        if not shutil.which("lsof") or not (previous_project / "frontend-vue/team/index.html").is_file():
            parser.error("--replace-current-from에 실행 중인 딸깍 프로젝트 경로를 지정해 주세요.")
        args.wait_for_current = True
    if localhost_in_use(args.port) and not args.wait_for_current:
        parser.error(f"localhost:{args.port}를 사용하는 기존 팀 서버를 종료한 후 실행해 주세요.")
    ai_project = args.ai_project.expanduser().resolve()
    if args.local_ai and not (ai_project / "ai-service/app/main.py").is_file():
        parser.error("--ai-project에 기존 AI 프로젝트를 지정해 주세요.")
    storage = args.storage_root.expanduser().resolve() if args.storage_root else None
    if storage and not all((storage / name).is_dir() for name in ("private-documents", "ai-requests")):
        parser.error("기존 private-documents 및 ai-requests 폴더가 있는 storage 경로를 지정해 주세요.")
    java_port = free_local_port()

    origin = f"http://localhost:{args.port}"
    frontend = PROJECT / "frontend-vue"
    vite = frontend / "node_modules/vite/bin/vite.js"
    node = shutil.which("node")
    if not node or not vite.is_file():
        parser.error("Vue 실행에 필요한 Node.js와 frontend-vue 의존성을 설치해 주세요.")
    backend_env = java_environment(env_file, origin, java_port)
    if storage:
        backend_env.update(DOCUMENT_STORAGE_DIRECTORY=str(storage / "private-documents"),
                           AI_SNAPSHOT_DIRECTORY=str(storage / "ai-requests"))
    frontend_env = {key: value for key, value in os.environ.items()
                    if not key.startswith(("APP_SOCIAL_", "DB_", "MYSQL_", "JWT_", "AI_SERVICE_"))}
    java_origin = f"http://127.0.0.1:{java_port}"
    frontend_env["DL_JAVA_ORIGIN"] = java_origin
    logs = Path(tempfile.mkdtemp(prefix="ttalggak-team-"))
    processes: list[subprocess.Popen] = []

    try:
        if args.local_ai:
            command, ai_env, ai_origin = local_ai_command(env_file, backend_env, ai_project)
            processes.append(start(command, ai_project / "ai-service", ai_env, logs / "ai.log"))
            wait_for_local_ai(processes[-1], ai_origin, logs)
        if args.wait_for_current and localhost_in_use(args.port) and backend_env["AI_WORKER_ENABLED"].lower() == "true":
            # Both Java instances use the same AI job table. Start the new worker after the old server stops.
            wait_for_previous_team(args.port, processes, logs, "새 Java에서 AI를 켭니다.", previous_project)
        processes.append(start(maven_command(env_file, args.social_signup_test), PROJECT / "backend-java", backend_env, logs / "java.log"))
        if args.wait_for_current and localhost_in_use(args.port):
            wait_until_ready(java_origin, processes, logs, frontend=False, social_signup_test=args.social_signup_test)
            wait_for_previous_team(args.port, processes, logs, "최신 Java 준비 완료.", previous_project)
        processes.append(start([node, str(vite), "--host", "localhost", "--port", str(args.port), "--strictPort"],
                               frontend, frontend_env, logs / "vue.log"))
        wait_until_ready(origin, processes, logs, social_signup_test=args.social_signup_test)
        print(f"딸깍 팀 로그인 {origin}/team/#/login", flush=True)
        while all(process.poll() is None for process in processes):
            time.sleep(1)
        raise SystemExit(f"팀 서버가 종료되었습니다. 로그 위치 {logs}")
    except KeyboardInterrupt:
        pass
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                if os.name == "nt":
                    process.terminate()
                else:
                    os.killpg(process.pid, signal.SIGTERM)


if __name__ == "__main__":
    main()
