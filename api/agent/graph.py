"""The answer flow as a LangGraph state machine.

    check_input --injection--> END (refuse)
         |
    condense -> retrieve -> grade --relevant------------------> generate -> verify -> END
                  ^           |--weak, first try--> rewrite --^ (back to retrieve)
                  |           '--no evidence after retry------> abstain --------> END

- check_input  prompt-injection classifier on the question; flagged questions are refused.
- condense  qwen3:8b turns a follow-up ("And for Tier 2?") into a standalone question.
- retrieve  hybrid search (dense + BM25, RRF), filtered by the user's access groups.
- grade     qwen3:8b: can these sources answer the question? If not, rewrite and retry once.
- generate  Gemini or qwen3:8b answers from the sources, citing [S1]..[Sn]; streamed.
- verify    citations must point at retrieved sources, else the answer becomes "I don't know";
            personal emails and phone numbers are masked.

The steps are plain functions from api.rag; the graph only wires them together.
Each node records its latency and key facts in `steps`, which the UI shows as a debug panel.
"""

import asyncio
import operator
import time
from typing import Annotated, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from api.config import Provider, get_settings
from api.guardrails import injection, pii
from api.llm import answer_model, ollama_model
from api.rag.prompts import (
    BLOCKED,
    CONDENSE_PROMPT,
    GRADE_PROMPT,
    NO_ANSWER,
    REWRITE_PROMPT,
    build_messages,
    extract_citations,
    format_history,
    format_sources_for_grading,
    verify_citations,
)
from api.rag.retrieval import Source, retrieve

MAX_RETRIES = 1


class AgentState(TypedDict, total=False):
    # input
    question: str
    history: list[dict]  # earlier turns: {"role": "user" | "assistant", "content": ...}
    provider: Provider
    # The user's access groups, from their verified JWT. None means no filter: only for
    # offline tools; the API always passes a list.
    groups: list[str] | None
    # working state
    blocked: bool  # the input check flagged a prompt injection
    standalone: str  # the question after condensing
    query: str  # what was searched for (standalone, or the rewrite)
    sources: list[Source]
    relevant: bool
    attempts: int  # retrieval attempts so far
    # output
    answer: str
    cited: list[str]
    model: str | None
    rejected: str | None  # why verify replaced the answer, if it did
    steps: Annotated[list[dict], operator.add]  # debug trail, appended by every node


def _step(name: str, started: float, **detail) -> dict:
    return {"step": name, "ms": round((time.perf_counter() - started) * 1000), **detail}


async def _local(prompt: str) -> str:
    # Callbacks (Langfuse) are passed down automatically: LangGraph puts the run config in
    # a context variable, and LangChain models read it.
    message = await ollama_model().ainvoke(prompt)
    return str(message.text).strip().strip('"').strip()


async def condense(state: AgentState) -> AgentState:
    started = time.perf_counter()
    question, history = state["question"], state.get("history") or []
    if not history:
        return {"standalone": question, "query": question, "attempts": 0}
    standalone = await _local(
        CONDENSE_PROMPT.format(history=format_history(history), question=question)
    )
    standalone = standalone or question
    return {
        "standalone": standalone,
        "query": standalone,
        "attempts": 0,
        "steps": [_step("condense", started, standalone=standalone)],
    }


async def retrieve_step(state: AgentState) -> AgentState:
    started = time.perf_counter()
    found = await asyncio.to_thread(retrieve, state["query"], groups=state.get("groups"))
    s = get_settings()
    # Scores are only comparable across questions after reranking; RRF scores are not.
    threshold = s.min_rerank_score if s.rerank_enabled else None

    def keep(source: Source) -> bool:
        return threshold is None or source.score >= threshold

    kept = [src for src in found if keep(src)]
    # Renumber so the model always sees S1..Sn without gaps.
    kept = [Source(**{**src.to_dict(), "id": f"S{i}"}) for i, src in enumerate(kept, start=1)]
    return {
        "sources": kept,
        "attempts": state.get("attempts", 0) + 1,
        "steps": [
            _step(
                "retrieve",
                started,
                query=state["query"],
                reranked=s.rerank_enabled,
                threshold=threshold,
                chunks=[
                    {
                        "doc_id": src.doc_id,
                        "section": src.section,
                        "score": src.score,
                        "search_rank": src.search_rank,
                        "kept": keep(src),
                    }
                    for src in found
                ],
            )
        ],
    }


async def grade(state: AgentState) -> AgentState:
    started = time.perf_counter()
    if not state["sources"]:
        return {
            "relevant": False,
            "steps": [_step("grade", started, relevant=False, reason="no chunks found")],
        }
    verdict = await _local(
        GRADE_PROMPT.format(
            question=state["standalone"], sources=format_sources_for_grading(state["sources"])
        )
    )
    relevant = verdict.lower().lstrip("*# ").startswith("yes")
    return {
        "relevant": relevant,
        "steps": [_step("grade", started, relevant=relevant, verdict=verdict[:80])],
    }


def after_grade(state: AgentState) -> Literal["generate", "rewrite", "abstain"]:
    if state["relevant"]:
        return "generate"
    if state["attempts"] <= MAX_RETRIES:
        return "rewrite"
    # After the retry: answer if anything passed the threshold (the model can still say
    # "I don't know"); with no evidence at all, don't spend an LLM call.
    return "generate" if state["sources"] else "abstain"


async def rewrite(state: AgentState) -> AgentState:
    started = time.perf_counter()
    query = await _local(REWRITE_PROMPT.format(question=state["standalone"], query=state["query"]))
    query = query or state["standalone"]
    return {"query": query, "steps": [_step("rewrite", started, query=query)]}


async def generate(state: AgentState) -> AgentState:
    started = time.perf_counter()
    # .ainvoke still streams tokens: graph.astream(stream_mode="messages") taps the model's
    # callbacks, so the API forwards tokens from this node as they arrive.
    message = await answer_model(state["provider"]).ainvoke(
        build_messages(state["standalone"], state["sources"])
    )
    model = message.response_metadata.get("model_name")
    return {
        "answer": str(message.text),  # .text is a str-like accessor; spaCy needs a real str
        "model": model,
        "steps": [_step("generate", started, model=model)],
    }


async def verify(state: AgentState) -> AgentState:
    started = time.perf_counter()
    reason = verify_citations(state["answer"], [s.id for s in state["sources"]])
    answer = NO_ANSWER if reason else state["answer"]
    # Documents are masked at ingestion; this also catches personal data from anywhere else
    # (the question, the chat history, or the model).
    masked = await asyncio.to_thread(pii.mask, answer)
    return {
        "answer": masked,
        "cited": extract_citations(masked),
        "rejected": reason,
        "steps": [
            _step(
                "verify",
                started,
                passed=reason is None,
                reason=reason,
                pii_masked=masked != answer,
            )
        ],
    }


async def abstain(state: AgentState) -> AgentState:
    return {
        "answer": NO_ANSWER,
        "cited": [],
        "model": None,
        "rejected": None,
        "steps": [_step("abstain", time.perf_counter(), reason="no relevant sources after retry")],
    }


async def check_input(state: AgentState) -> AgentState:
    started = time.perf_counter()
    verdict = await asyncio.to_thread(injection.check, state["question"])
    detail = {"injection_score": verdict.score, "blocked": verdict.injection}
    if not verdict.injection:
        return {"blocked": False, "steps": [_step("check_input", started, **detail)]}
    return {
        "blocked": True,
        "answer": BLOCKED,
        "cited": [],
        "model": None,
        "rejected": None,
        "sources": [],
        "steps": [_step("check_input", started, **detail)],
    }


def after_check(state: AgentState) -> Literal["condense", "__end__"]:
    return END if state["blocked"] else "condense"


def build_graph():
    g = StateGraph(AgentState)
    g.add_node("check_input", check_input)
    g.add_node("condense", condense)
    g.add_node("retrieve", retrieve_step)
    g.add_node("grade", grade)
    g.add_node("rewrite", rewrite)
    g.add_node("generate", generate)
    g.add_node("verify", verify)
    g.add_node("abstain", abstain)
    g.add_edge(START, "check_input")
    g.add_conditional_edges("check_input", after_check, ["condense", END])
    g.add_edge("condense", "retrieve")
    g.add_edge("retrieve", "grade")
    g.add_conditional_edges("grade", after_grade, ["generate", "rewrite", "abstain"])
    g.add_edge("rewrite", "retrieve")
    g.add_edge("generate", "verify")
    g.add_edge("verify", END)
    g.add_edge("abstain", END)
    return g.compile()


agent = build_graph()
