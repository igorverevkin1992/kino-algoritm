"""Regression test: ensure no `datetime.utcnow()` deprecation warnings leak."""
from __future__ import annotations

import warnings


def test_new_state_has_no_utcnow_warning():
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always", DeprecationWarning)
        from kino_constructor.graph.state import new_state
        new_state("Sample topic")
    msgs = [str(w.message) for w in captured if issubclass(w.category, DeprecationWarning)]
    assert not any("utcnow" in m for m in msgs), msgs
