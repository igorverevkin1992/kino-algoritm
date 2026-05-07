"""LangGraph StateGraph wiring with three interrupt points.

START → Screenwriter → [INTERRUPT: approve script]
      → Prompter     → [INTERRUPT: author works in OpenArt — days]
      → Organizer    → [INTERRUPT: approve mapping]
      → Assembler    → SEO Agent → END
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from langgraph.graph import END, START, StateGraph

from kino_constructor.graph.nodes import (
    assembler_node,
    manual_work_marker,
    organizer_node,
    prompter_node,
    screenwriter_node,
    seo_node,
)
from kino_constructor.graph.state import GraphState

if TYPE_CHECKING:
    from langgraph.checkpoint.base import BaseCheckpointSaver


# Names referenced as interrupt targets; keep stable for resume()
INTERRUPT_BEFORE = ("prompter", "organizer", "assembler")


def build_graph(checkpointer: "BaseCheckpointSaver | None" = None):
    sg = StateGraph(GraphState)

    sg.add_node("screenwriter", screenwriter_node)
    sg.add_node("prompter", prompter_node)
    sg.add_node("manual_work", manual_work_marker)
    sg.add_node("organizer", organizer_node)
    sg.add_node("assembler", assembler_node)
    sg.add_node("seo", seo_node)

    sg.add_edge(START, "screenwriter")
    sg.add_edge("screenwriter", "prompter")  # interrupt-before fires here
    sg.add_edge("prompter", "manual_work")
    sg.add_edge("manual_work", "organizer")  # interrupt-before fires here
    sg.add_edge("organizer", "assembler")    # interrupt-before fires here
    sg.add_edge("assembler", "seo")
    sg.add_edge("seo", END)

    return sg.compile(
        checkpointer=checkpointer,
        interrupt_before=list(INTERRUPT_BEFORE),
    )
