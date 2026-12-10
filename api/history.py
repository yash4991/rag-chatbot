"""Chat history in Postgres: one row per message, grouped by conversation ID.

A plain table instead of LangGraph's Postgres checkpointer: the async checkpointer needs
psycopg's async mode, which does not run on Windows' default (Proactor) event loop. The
agent only needs the last few turns, so it gets them as input instead.

Each message records its user, and a conversation belongs to whoever started it: otherwise
anyone who knew a conversation ID could pull someone else's answers into their follow-ups.
"""

import uuid
from functools import lru_cache

from psycopg_pool import ConnectionPool

from api.config import get_settings

HISTORY_TURNS = 6  # messages given to the agent (3 questions and 3 answers)

DDL = """
CREATE TABLE IF NOT EXISTS chat_messages (
    id              bigserial PRIMARY KEY,
    conversation_id uuid NOT NULL,
    role            text NOT NULL CHECK (role IN ('user', 'assistant')),
    content         text NOT NULL,
    trace_id        text,
    created_at      timestamptz NOT NULL DEFAULT now()
);
-- Added in Phase 4. Older rows get '' and so belong to no one.
ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS username text NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS chat_messages_conversation ON chat_messages (conversation_id, id);
"""


@lru_cache
def _pool() -> ConnectionPool:
    pool = ConnectionPool(get_settings().database_url, min_size=1, max_size=4, open=True)
    with pool.connection() as conn:
        conn.execute(DDL)
    return pool


def new_conversation_id() -> str:
    return str(uuid.uuid4())


def owner(conversation_id: str) -> str | None:
    """Who the conversation belongs to, or None if it has no messages yet."""
    with _pool().connection() as conn:
        row = conn.execute(
            "SELECT username FROM chat_messages WHERE conversation_id = %s LIMIT 1",
            (conversation_id,),
        ).fetchone()
    return row[0] if row else None


def owns_trace(trace_id: str, username: str) -> bool:
    """Whether the answer with this trace ID was given to this user (for feedback)."""
    with _pool().connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM chat_messages WHERE trace_id = %s AND username = %s LIMIT 1",
            (trace_id, username),
        ).fetchone()
    return row is not None


def load(conversation_id: str, username: str, limit: int = HISTORY_TURNS) -> list[dict]:
    """The last `limit` messages of the user's conversation, oldest first."""
    with _pool().connection() as conn:
        rows = conn.execute(
            """
            SELECT role, content FROM chat_messages
            WHERE conversation_id = %s AND username = %s ORDER BY id DESC LIMIT %s
            """,
            (conversation_id, username, limit),
        ).fetchall()
    return [{"role": role, "content": content} for role, content in reversed(rows)]


def append(
    conversation_id: str, username: str, question: str, answer: str, trace_id: str | None
) -> None:
    with _pool().connection() as conn:
        conn.execute(
            """
            INSERT INTO chat_messages (conversation_id, username, role, content, trace_id)
            VALUES (%s, %s, 'user', %s, %s), (%s, %s, 'assistant', %s, %s)
            """,
            (conversation_id, username, question, trace_id)
            + (conversation_id, username, answer, trace_id),
        )
