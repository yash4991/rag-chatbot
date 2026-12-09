"""Quick speed test for the local Ollama models.

Run:  uv run python scripts/smoke_models.py
"""

import time

import httpx

client = httpx.Client(base_url="http://localhost:11434", timeout=300)
QUESTION = "In one sentence, what is retrieval-augmented generation?"

for model in ["qwen3:8b"]:
    r = client.post(
        "/api/chat",
        json={
            "model": model,
            "think": False,
            "stream": False,
            "messages": [{"role": "user", "content": QUESTION}],
        },
    ).json()
    tps = r["eval_count"] / (r["eval_duration"] / 1e9)
    print(f"{model}: {tps:.0f} tokens/s (load {r['load_duration'] / 1e9:.1f}s)")
    print(f"  -> {r['message']['content'].strip()[:160]}")

start = time.time()
vectors = client.post(
    "/api/embed", json={"model": "bge-m3", "input": ["hello world", "annual leave policy"]}
).json()["embeddings"]
print(f"bge-m3: {len(vectors)} vectors, {len(vectors[0])} dimensions, {time.time() - start:.2f}s")
