"""Phase 0 gate: check that every local service Atlas needs is up.

Run:  uv run python scripts/check_env.py
Exit code 0 means everything required passed.
"""

import os
import sys
from pathlib import Path

import httpx
import psycopg
import yaml

ROOT = Path(__file__).resolve().parent.parent


def load_env() -> dict[str, str]:
    env = {}
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and not key.strip().startswith("#"):
                env[key.strip()] = value.strip()
    env.update({k: v for k, v in os.environ.items() if k in env})
    return env


def check(name: str, fn, required: bool = True) -> bool:
    try:
        detail = fn()
        print(f"  [ OK ] {name}: {detail}")
        return True
    except Exception as exc:  # noqa: BLE001 - report any failure
        tag = "FAIL" if required else "WARN"
        print(f"  [{tag}] {name}: {exc}")
        return not required


def main() -> int:
    env = load_env()
    if not env:
        print("No .env found. Run: uv run python scripts/setup_env.py")
        return 1

    def qdrant():
        r = httpx.get(f"{env['QDRANT_URL']}/readyz", timeout=5)
        r.raise_for_status()
        return env["QDRANT_URL"]

    def postgres():
        with psycopg.connect(env["DATABASE_URL"], connect_timeout=5) as conn:
            return conn.execute("select version()").fetchone()[0].split(",")[0]

    def langfuse():
        r = httpx.get(f"{env['LANGFUSE_HOST']}/api/public/health", timeout=10)
        r.raise_for_status()
        return f"{env['LANGFUSE_HOST']} ({r.json().get('version', '?')})"

    def langfuse_keys():
        r = httpx.get(
            f"{env['LANGFUSE_HOST']}/api/public/projects",
            auth=(env["LANGFUSE_PUBLIC_KEY"], env["LANGFUSE_SECRET_KEY"]),
            timeout=10,
        )
        r.raise_for_status()
        return "project API keys accepted"

    def ollama_models():
        r = httpx.get(f"{env['OLLAMA_BASE_URL']}/api/tags", timeout=5)
        r.raise_for_status()
        have = {m["name"] for m in r.json()["models"]}
        have |= {n.removesuffix(":latest") for n in have}
        wanted = [env["OLLAMA_CHAT_MODEL"], env["OLLAMA_EMBED_MODEL"]]
        missing = [m for m in wanted if m not in have]
        if missing:
            raise RuntimeError(
                "missing models: "
                + ", ".join(missing)
                + "  ->  ollama pull "
                + " / ollama pull ".join(missing)
            )
        return ", ".join(wanted)

    def gemini_key():
        key = env.get("GEMINI_API_KEY", "")
        if not key:
            raise RuntimeError("GEMINI_API_KEY is empty in .env")
        # A real (tiny) generation call: a model can still be listed after Google retires it
        # for new keys, so only generating proves it works.
        r = httpx.post(
            "https://generativelanguage.googleapis.com/v1beta/models/"
            + env["GEMINI_MODEL"]
            + ":generateContent",
            headers={"x-goog-api-key": key},
            json={"contents": [{"parts": [{"text": "Reply with exactly: ok"}]}]},
            timeout=60,
        )
        if r.status_code != 200:
            message = r.json().get("error", {}).get("message", r.text)[:160]
            raise RuntimeError(f"{env['GEMINI_MODEL']}: HTTP {r.status_code}: {message}")
        return f"{env['GEMINI_MODEL']} answered a test prompt"

    def corpus():
        manifest = ROOT / "data" / "corpus" / "manifest.yaml"
        docs = yaml.safe_load(manifest.read_text(encoding="utf-8"))["documents"]
        missing = [d["path"] for d in docs if not (ROOT / "data" / "corpus" / d["path"]).exists()]
        if missing:
            raise RuntimeError(f"{len(missing)} files listed in manifest are missing")
        pdfs = sum(d["path"].endswith(".pdf") for d in docs)
        return f"{len(docs)} documents ({pdfs} PDF, {len(docs) - pdfs} Markdown)"

    print("Atlas environment check\n")
    results = [
        check("Qdrant", qdrant),
        check("Postgres (atlas db)", postgres),
        check("Langfuse", langfuse),
        check("Langfuse API keys", langfuse_keys),
        check("Ollama models", ollama_models),
        check("Seed corpus", corpus),
        check("Gemini API key", gemini_key, required=False),
    ]
    ok = all(results)
    print("\nAll required checks passed." if ok else "\nSome required checks failed.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
