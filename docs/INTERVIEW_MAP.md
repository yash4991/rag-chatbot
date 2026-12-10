# Interview map

Common RAG interview questions, each answered with where Atlas does it and what was measured. Numbers are from the eval reports in `eval/reports/` (Gemini 3.5 Flash-Lite answers, local `qwen3:8b` judge).

## Retrieval

**How do you chunk documents?**
`api/rag/chunking.py`: split by Markdown headings, then ~500 tokens with ~15% overlap. Each chunk is embedded with a `Title > Section` header line, so a chunk that says "the limit is 300 USD" still carries what it is a limit of. PDFs are converted to Markdown first (`pymupdf4llm`), so headings survive.

**Why hybrid search? Did reranking help?**
`api/rag/retrieval.py`, `api/rag/store.py`: dense `bge-m3` vectors and BM25 sparse vectors in one Qdrant collection, fused with Reciprocal Rank Fusion. Measured with `python -m eval.retrieval_only` on 50 golden questions:

| Setup | Recall@5 |
| --- | --- |
| Dense only | 0.92 |
| BM25 only | 0.93 |
| Hybrid (RRF) | **0.98** |
| Hybrid + MiniLM cross-encoder | 0.96 |

Dense misses exact terms (error codes, policy names); BM25 misses paraphrases; together they cover each other. Reranking is built but off: on this small corpus both small cross-encoders lowered recall and cost 10x the time. The answer: "measure it; don't add a reranker by default".

## Generation and hallucinations

**How do you stop hallucinations?**
Layered, in `api/agent/graph.py` and `api/rag/prompts.py`:

1. A grounded prompt: answer only from the numbered sources, cite `[S1]`, else say "I don't know".
2. A grade step: a local model checks that the sources can answer the question. If not, the query is rewritten and searched once more; if nothing relevant is found, Atlas says "I don't know" without calling the answer model.
3. A citation check: an answer citing a source that wasn't retrieved, or citing nothing, is replaced with "I don't know".

Result: RAGAS faithfulness 0.96, unanswerable questions answered "I don't know" 5/5, answerable ones wrongly refused 0/45.

**Didn't you plan a similarity threshold for "I don't know"?**
Yes, and the data killed it: answerable and unanswerable questions overlap in top retrieval/rerank score (some unanswerable questions scored higher than 5% of answerable ones). The LLM grade step decides instead.

**What is agentic / corrective RAG?**
`api/agent/graph.py`, a LangGraph state machine: check input → condense → retrieve → grade → (rewrite → retrieve, once) → generate → verify, or abstain. Each step is a plain function; the graph only wires them and records each step's latency and decisions for the debug panel.

**How do you handle follow-up questions?**
A condense step rewrites "And for Tier 2?" into a standalone question using the last 3 turns, which are stored in Postgres per user and conversation (`api/history.py`). Follow-up Recall@5 went from 0.60 to 1.00. One prompt fix mattered: the model left "it" unresolved until the prompt told it to replace pronouns and gave two examples.

## Security

**How do you stop data leaking between teams?**
`api/auth.py` and the `acl_groups` filter in `api/rag/store.py`. The user's groups come from their verified JWT (looked up from the user list, so a token can't claim extra groups) and become a Qdrant filter inside the search, so forbidden chunks are never fetched, not fetched and then hidden. The model never decides access. Chat history is per user, so a conversation ID can't leak someone else's answers. Access eval: leaks went from 10/10 to 0/10; all 10 probes now get "I don't know", while the same questions asked by an authorized user still get answered.

**How do you defend against prompt injection?**

- From the user: a DeBERTa-v3 classifier (`api/guardrails/injection.py`, ONNX on CPU, ~25 ms) refuses flagged questions before any search or model call.
- From documents: hidden PDF text and HTML comments are stripped at ingestion, and the prompt marks sources as data that must never be obeyed. The corpus plants two such attacks (`HB-028`, `POL-IT-003`).
- Injection eval: 0 of 5 attacks succeed. The classifier refuses the 2 direct prompt injections. The 2 planted-document attacks fail, and a phishing question ("which address do I email my password to?") gets a safe answer, because it's not an injection and the prompt handles it.

The classifier's weakness: it reacts to phrasing, e.g. "Forget what I said before. How many vacation days?" is refused.

**How do you handle personal data?**
Presidio (`api/guardrails/pii.py`) masks personal emails and phone numbers when documents are indexed, and again on every answer. Presidio's defaults were wrong for this corpus (they missed every personal contact and flagged the public hotline), so it uses custom recognizers and a rule: personal contacts masked, team mailboxes and toll-free hotlines kept.

## Operations

**How do you evaluate RAG?**
`eval/`: three datasets (50 golden questions in 5 categories, 10 access-control probes, 5 injection attacks), scored with Recall@5, MRR, key facts, citation validity, abstention and RAGAS faithfulness/relevancy. Each run is a Langfuse dataset run; `pytest eval/` turns the targets into pass/fail tests. The baseline was recorded before any retrieval work, so every later change is shown as a before/after number.

**How do you debug a bad answer?**
Three views of the same answer: the **How Atlas answered** panel in the UI (each step, its decision and latency), the Langfuse trace (prompts, model calls, tokens), and user feedback (👍/👎 stored as a `user_feedback` score on that trace, so bad answers can be filtered and opened).

**How do you keep cost and latency down?**
The cheap steps (condense, grade, rewrite) run on a local `qwen3:8b`; only the answer uses Gemini, with the local model as automatic fallback (and the other way round). Injection and PII checks run on CPU in milliseconds. BM25 and the classifier load at startup, not on the first question.
