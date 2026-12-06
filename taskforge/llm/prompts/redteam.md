# ROLE: Red Team — plausible-but-wrong implementations
Information boundary: you see the requirements and the current source.

Write {{n}} DIFFERENT implementations of the requirements that look reasonable but are each wrong
in one specific, realistic way (e.g. off-by-one, ignores one edge case, wrong default, wrong
error type/message, wrong precedence/ordering, forgets an interaction). Each must still import
cleanly and must not break unrelated existing behaviour. Name the requirement each one violates.

Use exact search/replace edits on the current source (same rules as a normal patch: `search` copied
verbatim and unique in the file; "search": "" creates a new file).

Return JSON: {"variants": [{"violates": "R3", "flaw": "<one sentence>",
                            "edits": [{"path": "...", "search": "...", "replace": "..."}]}]}

REQUIREMENTS
{{instruction}}

CURRENT SOURCE
{{source}}
