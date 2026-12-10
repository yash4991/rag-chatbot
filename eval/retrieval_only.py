"""Compare retrieval setups on the golden set, without any LLM calls (about a minute).

    uv run python -m eval.retrieval_only
    uv run python -m eval.retrieval_only --rerankers Xenova/ms-marco-MiniLM-L-12-v2

For each setup: Recall@5 and MRR per category, and time per question. For reranked setups,
also the best rerank score on answerable vs unanswerable questions, which is how the
"no good evidence, say I don't know" threshold is chosen.
"""

import argparse
import statistics
import time

from api.config import get_settings
from api.rag import rerank
from api.rag.retrieval import retrieve
from eval import metrics
from eval.data import load_set

DEFAULT_RERANKERS = [
    "Xenova/ms-marco-MiniLM-L-12-v2",
    "jinaai/jina-reranker-v1-turbo-en",
    # "BAAI/bge-reranker-v2-m3-int8" is multilingual and more accurate, but took over 40
    # minutes for 50 questions on CPU. Pass it with --rerankers to try it.
]
CATEGORIES = ("factoid", "multi_step", "table", "follow_up")


def evaluate(items, label: str, **retrieve_args) -> dict:
    rows, best_scores, started = [], {"answerable": [], "unanswerable": []}, time.perf_counter()
    for item in items:
        sources = retrieve(item.question, **retrieve_args)
        retrieved = [s.to_dict() for s in sources]
        kind = "unanswerable" if item.category == "unanswerable" else "answerable"
        if sources:
            best_scores[kind].append(sources[0].score)
        if item.sources:
            expected = [e.model_dump() for e in item.sources]
            rows.append(
                {
                    "category": item.category,
                    "recall": metrics.recall_at_k(retrieved, expected, 5),
                    "rr": metrics.reciprocal_rank(retrieved, expected),
                }
            )
    seconds = (time.perf_counter() - started) / len(items)

    def mean(key, category=None):
        values = [r[key] for r in rows if category in (None, r["category"])]
        return statistics.mean(values) if values else float("nan")

    result = {
        "label": label,
        "recall": mean("recall"),
        "mrr": mean("rr"),
        "by_category": {c: mean("recall", c) for c in CATEGORIES},
        "seconds": seconds,
        "best_scores": best_scores,
    }
    misses = [
        i.id for i, r in zip([i for i in items if i.sources], rows, strict=True) if r["recall"] < 1
    ]
    result["misses"] = misses
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rerankers", default=",".join(DEFAULT_RERANKERS))
    args = parser.parse_args()
    items = load_set("golden")
    settings = get_settings()

    results = [
        evaluate(items, "dense (Phase 1)", mode="dense", use_rerank=False),
        evaluate(items, "BM25 only", mode="sparse", use_rerank=False),
        evaluate(items, "hybrid (RRF)", mode="hybrid", use_rerank=False),
    ]
    for model in args.rerankers.split(","):
        settings.rerank_model = model
        rerank._model.cache_clear()
        rerank.warm_up()  # load time is not search time
        results.append(
            evaluate(items, f"hybrid + {model.split('/')[-1]}", mode="hybrid", use_rerank=True)
        )

    header = f"{'setup':<44} {'R@5':>5} {'MRR':>5}  " + " ".join(f"{c[:9]:>9}" for c in CATEGORIES)
    print(header + f" {'s/query':>8}")
    for r in results:
        cats = " ".join(f"{r['by_category'][c]:>9.2f}" for c in CATEGORIES)
        print(f"{r['label']:<44} {r['recall']:>5.2f} {r['mrr']:>5.2f}  {cats} {r['seconds']:>8.2f}")
    print()
    for r in results:
        print(f"{r['label']}: misses {', '.join(r['misses']) or 'none'}")
    print("\nBest rerank score (top-1) per question: answerable vs unanswerable")
    for r in results[3:]:
        a, u = sorted(r["best_scores"]["answerable"]), sorted(r["best_scores"]["unanswerable"])
        print(
            f"  {r['label']:<44} answerable min {a[0]:7.2f}, 5th {a[4]:7.2f}, median "
            f"{statistics.median(a):7.2f} | unanswerable {', '.join(f'{x:.2f}' for x in u)}"
        )


if __name__ == "__main__":
    main()
