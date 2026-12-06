# ROLE: Implementer — reference solution
Information boundary: you see the requirements and the current source. You never see tests.

Implement the requirements below in the repository, in the style of the existing code
(type hints, docstrings, `.. versionadded::` notes where the codebase uses them).
Satisfy EVERY requirement exactly (names, defaults, exact message strings). Do not break existing
behaviour. Do not add dependencies. Do not modify tests, pyproject.toml or CHANGES.md.

Express the change as exact search/replace edits on the files shown:
- `search` must be copied VERBATIM from the current file (including indentation) and must occur
  EXACTLY ONCE in that file; include enough surrounding lines to make it unique.
- `replace` is the full replacement text for that span.
- To create a new file, use "search": "" and give the whole file in "replace".

Return JSON: {"edits": [{"path": "src/click/....py", "search": "...", "replace": "..."}],
              "notes": "<one paragraph>"}

REQUIREMENTS (instruction.md)
{{instruction}}

{{feedback}}

CURRENT SOURCE
{{source}}
