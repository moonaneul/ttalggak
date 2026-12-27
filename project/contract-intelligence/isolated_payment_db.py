"""Windows-only isolated MySQL for contract AI. Business fixtures are opt-in."""
from contextlib import contextmanager
from pathlib import Path
import os
import secrets
import socket
import subprocess
import time

SQL_FILES = ["01_schema_mysql84.sql", "03_immutability.sql", "04_matching_delta.sql", "05_review_delta.sql",
             "06_change_delta.sql", "07_delivery_delta.sql", "08_direct_invitation_delta.sql", "09_social_signup_delta.sql", "10_policy_lifecycle_delta.sql"]
MYSQL_BASE = Path(r"C:\Program Files\MySQL\MySQL Server 8.0")


def legal_mysql():
    """Permit only a specifically selected, known MySQL build for an isolated import."""
    custom = os.getenv("CONTRACT_VERIFY_MYSQL84")
    if not custom:
        return MYSQL_BASE, "8.0.46"
    base = Path(custom)
    if not base.is_absolute() or not all((base / "bin" / f"{n}.exe").is_file()
                                         for n in ("mysql", "mysqld", "mysqladmin")):
        raise RuntimeError("Invalid isolated MySQL installation")
    version = subprocess.check_output([str(base/"bin/mysqld.exe"), "--no-defaults", "--version"], text=True)
    if "Ver 8.4.13 " not in version:
        raise RuntimeError("Expected MySQL 8.4.13 for isolated verification")
    return base, "8.4.13"


def stop_owned(proc):
    if proc is not None and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=15)



def verify_installation(backend):
    schema=backend.parent/"docs"/"service-design-v3"
    for path in (schema/"verification"/"fixture_synthetic.sql", *(schema/"DB"/name for name in SQL_FILES)):
        if not path.is_file(): raise RuntimeError("Missing team fixture "+path.name)
    for name in ["mysqld.exe","mysql.exe","mysqladmin.exe"]:
        if not (MYSQL_BASE/"bin"/name).is_file(): raise RuntimeError("Missing MySQL compatibility tools")
    if "8.0.46" not in subprocess.check_output([str(MYSQL_BASE/"bin/mysqld.exe"),"--version"],text=True):
        raise RuntimeError("Expected installed MySQL 8.0.46 compatibility tools")
    return schema


@contextmanager
def fresh_mysql(run_dir, clean_env):
    """Yield only after checking that this process owns the fresh data directory."""
    base, expected_version = legal_mysql()
    mysqld=base/"bin/mysqld.exe"
    mysql=base/"bin/mysql.exe"
    admin=base/"bin/mysqladmin.exe"
    with socket.socket() as s:
        s.bind(("127.0.0.1",0))
        db_port=s.getsockname()[1]
    datadir=run_dir/"mysql-data"
    datadir.mkdir(exist_ok=False)
    init=run_dir/"init-root.sql"
    root_pw=secrets.token_urlsafe(32)
    app_pw=secrets.token_urlsafe(32)
    env=clean_env.copy()
    env.update(DB_HOST="127.0.0.1", DB_PORT=str(db_port), DB_NAME="ddalkkak_auth_test", DB_USERNAME="auth_test", DB_PASSWORD=app_pw,
               SESSION_COOKIE_SECURE="false", JWT_ENABLED="false", AI_WORKER_ENABLED="false", MATCHING_WORKER_ENABLED="false",
               CONTRACT_PAYMENT_DB_DIR=str(run_dir))
    root_env = env.copy()
    root_env["MYSQL_PWD"] = root_pw
    cli = [str(mysql), "--no-defaults", "--protocol=TCP", "--host=127.0.0.1", f"--port={db_port}", "--user=root", "--batch", "--skip-column-names", "--default-character-set=utf8mb4", "--connect-timeout=2"]

    def sql(data, db=False):
        result = subprocess.run(cli + (["--database=ddalkkak_auth_test"] if db else []), input=data, capture_output=True, env=root_env)
        if result.returncode:
            safe = result.stderr.decode("utf-8", errors="replace").replace(root_pw, "[redacted]").replace(app_pw, "[redacted]")
            raise RuntimeError("Isolated SQL failed: " + safe.strip())
        return result.stdout.decode("utf-8", errors="strict").strip()

    db_proc = None
    verified = False
    try:
        print("[Initialize fresh isolated MySQL data directory]", flush=True)
        subprocess.run([str(mysqld), "--no-defaults", "--initialize-insecure", f"--basedir={base}", f"--datadir={datadir}", f"--log-error={run_dir / 'mysql-init.log'}"], cwd=run_dir,env=clean_env,check=True,timeout=120,creationflags=subprocess.CREATE_NO_WINDOW)
        init.write_text(f"ALTER USER 'root'@'localhost' IDENTIFIED BY '{root_pw}';\n",encoding="ascii")
        db_proc = subprocess.Popen([str(mysqld), "--no-defaults", f"--basedir={base}", f"--datadir={datadir}", "--bind-address=127.0.0.1", f"--port={db_port}", "--mysqlx=OFF", "--skip-log-bin", "--default-time-zone=+00:00", f"--init-file={init}", f"--log-error={run_dir / 'mysql-server.log'}", f"--pid-file={run_dir / 'mysql.pid'}"], cwd=run_dir, env=clean_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if db_proc.poll() is not None:
                raise RuntimeError("Isolated MySQL exited; inspect mysql-server.log")
            try:
                output = sql(b"SELECT @@datadir,@@port,VERSION();")
            except RuntimeError:
                time.sleep(.4)
                continue
            columns = output.split("\t")
            if len(columns) != 3 or Path(columns[0]).resolve() != datadir.resolve() or int(columns[1]) != db_port or columns[2] != expected_version:
                raise RuntimeError("MySQL instance identity mismatch; no schema writes")
            verified = True
            break
        if not verified:
            raise RuntimeError("Isolated MySQL never became ready")
        init.unlink(missing_ok=True)  # only the generated one-time root init file
        yield sql, env
    finally:
        init.unlink(missing_ok=True)
        try:
            if verified and db_proc is not None and db_proc.poll() is None:
                subprocess.run([str(admin), "--no-defaults", "--protocol=TCP", "--host=127.0.0.1", f"--port={db_port}", "--user=root", "shutdown"], env=root_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, check=False)
        finally:
            stop_owned(db_proc)


@contextmanager
def payment_database(run_dir, backend, clean_env, *, feedback_demo=False):
    schema = verify_installation(backend)
    with fresh_mysql(run_dir, clean_env) as (sql, env):
        sql(b"CREATE DATABASE ddalkkak_auth_test CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;")
        for name in SQL_FILES:
            sql((schema / "DB" / name).read_bytes(), db=True)
            print(f"PASS: exact baseline DDL {name}", flush=True)
        sql((schema / "verification" / "fixture_synthetic.sql").read_bytes(), db=True)
        if feedback_demo:
            sql((schema.parent / "implementation" / "16_feedback" / "demo.sql").read_bytes(), db=True)
            print("PASS: isolated feedback demo schema", flush=True)
        app_pw = env["DB_PASSWORD"]
        sql(f"CREATE USER 'auth_test'@'127.0.0.1' IDENTIFIED BY '{app_pw}'; GRANT SELECT,INSERT,UPDATE,DELETE ON ddalkkak_auth_test.* TO 'auth_test'@'127.0.0.1';".encode("ascii"))
        print("PASS: fixture imported into verified fresh MySQL instance", flush=True)
        yield env
