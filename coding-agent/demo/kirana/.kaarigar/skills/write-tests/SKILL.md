---
name: write-tests
description: How this team writes pytest tests. Load before adding or changing any test.
---
# Writing tests here

1. One behaviour per test. Name it `test_<what>_<when>`, e.g. `test_first50_applies_at_exactly_300`.
2. Money is paise-exact: compare with `round(x, 2)`, never `==` on raw floats.
3. Every bug fix gets a test that fails before the fix and passes after. Say which in your reply.
4. Edge cases to always try: zero, exactly on the limit, one paisa over, an empty cart.
5. New tests go in a NEW file `tests/test_<topic>_edges.py` so the old tests stay as they were.

See `examples.md` beside this file for two good tests from this repo.
