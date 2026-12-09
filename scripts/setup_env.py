"""Create .env from .env.example, replacing placeholder secrets with random values.

Run once:  uv run python scripts/setup_env.py
Existing .env files are left untouched (pass --force to overwrite).
"""

import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / ".env.example"
TARGET = ROOT / ".env"

# Values generated fresh for each machine. Everything else keeps its example value.
GENERATED = {
    "JWT_SECRET": lambda: secrets.token_urlsafe(32),
    "LANGFUSE_SECRET_KEY": lambda: "sk-lf-" + secrets.token_hex(16),
    "LANGFUSE_PUBLIC_KEY": lambda: "pk-lf-" + secrets.token_hex(16),
    "LANGFUSE_INIT_USER_PASSWORD": lambda: secrets.token_urlsafe(12),
    "LANGFUSE_ENCRYPTION_KEY": lambda: secrets.token_hex(32),  # 64 hex chars
    "LANGFUSE_SALT": lambda: secrets.token_urlsafe(24),
    "LANGFUSE_NEXTAUTH_SECRET": lambda: secrets.token_urlsafe(32),
}


def main() -> None:
    if TARGET.exists() and "--force" not in sys.argv:
        print(".env already exists; leaving it alone (use --force to regenerate).")
        return

    lines = []
    for line in EXAMPLE.read_text(encoding="utf-8").splitlines():
        key, sep, _ = line.partition("=")
        if sep and key.strip() in GENERATED:
            line = f"{key}={GENERATED[key.strip()]()}"
        lines.append(line)

    TARGET.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Wrote .env. Add your GEMINI_API_KEY to it.")
    print("Langfuse login: admin@atlas.local, password = LANGFUSE_INIT_USER_PASSWORD in .env")


if __name__ == "__main__":
    main()
