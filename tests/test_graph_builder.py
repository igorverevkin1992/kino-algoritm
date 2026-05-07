"""Smoke test: graph compiles and exposes the right interrupt points."""
from __future__ import annotations


def test_graph_compiles_without_checkpointer():
    from kino_constructor.graph.builder import INTERRUPT_BEFORE, build_graph

    graph = build_graph(checkpointer=None)
    nodes = set(graph.nodes.keys() if hasattr(graph, "nodes") else [])
    # LangGraph stores compiled nodes; just sanity-check our names appear
    expected = {"screenwriter", "prompter", "manual_work", "organizer", "assembler", "seo"}
    assert expected.issubset(nodes)
    assert set(INTERRUPT_BEFORE) == {"prompter", "organizer", "assembler"}
