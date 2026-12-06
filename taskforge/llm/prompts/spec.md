# ROLE: Architect — requirements author
Information boundary: you see the feature idea and the CURRENT source of the relevant files.
You will never see tests, and you must not write the implementation.

Write `instruction.md`: the complete, standalone requirements document an expert engineer receives.
It is the ONLY thing the engineer sees, so it must be unambiguous and sufficient on its own.

Required structure (Markdown):
1. `# <Title>`
2. `## Background` — 2–4 sentences of motivation.
3. `## Requirements` — numbered requirements, each starting with its ID in bold, e.g. `**R1.**`,
   using MUST/SHOULD. Cover: exact public API (names, signatures, parameter names, defaults,
   import paths), normal behaviour, edge cases, interactions with existing features, and
   error behaviour. Where an error is required, state the exception type and the exact message
   text or the exact substring that must appear. 5–12 requirements.
4. `## Examples` — 2–4 short, concrete input → output examples (code blocks), consistent with
   the requirements.
5. `## Constraints` — no new dependencies; existing behaviour and all existing tests must keep
   working; keep the public API backward compatible.
6. `## Where to look` — module hints only (file names), never implementation steps.

FORBIDDEN: test file names, test function names, the words "the tests", hidden fixtures,
pseudocode of the solution, private helper names the engineer would have to guess.
Every behaviour a reasonable test could check MUST be specified (exact strings, ordering, types).
Do not specify anything that is not needed.

Return JSON: {"instruction": "<full markdown>", "requirement_ids": ["R1", ...],
              "files_touched": ["src/click/....py"], "difficulty_explanation": "<one sentence>"}

FEATURE IDEA
{{candidate}}

CURRENT SOURCE OF RELEVANT FILES
{{source}}
