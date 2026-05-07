"""LangGraph MongoDB checkpointer wrapper.

The official `langgraph-checkpoint-mongodb` package ships `MongoDBSaver`.
We wrap it so call sites stay decoupled from the upstream import path.
"""
from __future__ import annotations

from contextlib import contextmanager
from typing import TYPE_CHECKING, Iterator

from kino_constructor.config import get_settings

if TYPE_CHECKING:
    from langgraph.checkpoint.base import BaseCheckpointSaver


@contextmanager
def checkpointer() -> Iterator["BaseCheckpointSaver"]:
    """Yield a LangGraph checkpoint saver bound to MongoDB."""
    from langgraph.checkpoint.mongodb import MongoDBSaver  # type: ignore[import-not-found]

    settings = get_settings()
    ttl_seconds = settings.checkpoint_ttl_days * 86400
    with MongoDBSaver.from_conn_string(
        settings.mongodb_uri,
        db_name=settings.mongodb_db,
        ttl=ttl_seconds,
    ) as saver:
        yield saver
