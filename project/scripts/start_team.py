"""Run the current team app on the localhost origin registered for OAuth."""
import argparse
from getpass import getpass
import json
import os
from pathlib import Path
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
    parser.add_argument("--social-signup-test", action="store_true",
                        help="DRAFT 개발 환경에서 회원가입 화면의 소셜 가입을 활성화")
    args = parser.parse_args()
    env_file = args.env_file.expanduser().resolve()
    if not 1 <= args.port <= 65535:
        parser.error("포트는 1~65535 사이여야 합니다.")
    if not env_file.is_file():
        parser.error("기존 개발 DB의 .env 파일을 --env-file로 지정해 주세요.")
    if localhost_in_use(args.port) and not args.wait_for_current:
        parser.error(f"localhost:{args.port}를 사용하는 기존 팀 서버를 종료한 후 실행해 주세요.")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        java_port = probe.getsockname()[1]

    origin = f"http://localhost:{args.port}"
    frontend = PROJECT / "frontend-vue"
    vite = frontend / "node_modules/vite/bin/vite.js"
    node = shutil.which("node")
    if not node or not vite.is_file():
        parser.error("Vue 실행에 필요한 Node.js와 frontend-vue 의존성을 설치해 주세요.")
    backend_env = java_environment(env_file, origin, java_port)
    frontend_env = {key: value for key, value in os.environ.items()
                    if not key.startswith(("APP_SOCIAL_", "DB_", "MYSQL_", "JWT_", "AI_SERVICE_"))}
    java_origin = f"http://127.0.0.1:{java_port}"
    frontend_env["DL_JAVA_ORIGIN"] = java_origin
    logs = Path(tempfile.mkdtemp(prefix="ttalggak-team-"))
    processes: list[subprocess.Popen] = []

    try:
        processes.append(start(maven_command(env_file, args.social_signup_test), PROJECT / "backend-java", backend_env, logs / "java.log"))
        if args.wait_for_current and localhost_in_use(args.port):
            wait_until_ready(java_origin, processes, logs, frontend=False, social_signup_test=args.social_signup_test)
            print(f"최신 Java 준비 완료. 기존 localhost:{args.port} 서버를 실행한 터미널에서 Ctrl+C를 눌러 주세요.",
                  flush=True)
            while localhost_in_use(args.port):
                if processes[0].poll() is not None:
                    raise SystemExit(f"팀 서버가 종료되었습니다. 로그 위치 {logs}")
                time.sleep(1)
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
