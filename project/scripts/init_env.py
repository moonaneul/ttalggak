"""Create project-local secrets once without overwriting existing configuration."""
from pathlib import Path
import secrets
root = Path(__file__).resolve().parents[1]
target = root / ".env"
if target.exists():
    print("Existing .env kept unchanged.")
else:
    text = (root / ".env.example").read_text(encoding="utf-8")
    for key in ["AI_SERVICE_TOKEN", "DB_PASSWORD", "MYSQL_ROOT_PASSWORD"]:
        text = text.replace(key + "=\n", key + "=" + secrets.token_hex(24) + "\n")
    with target.open("x", encoding="utf-8", newline="\n") as f: f.write(text)
    try: target.chmod(0o600)
    except OSError: pass
    print("Created .env. Secret values are not printed.")
