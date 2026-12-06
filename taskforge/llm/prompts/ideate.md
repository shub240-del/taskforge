# ROLE: Architect — feature ideation
Information boundary: you see the repository map below. You will NOT write code here.

You are designing realistic **feature-development** tasks for evaluating AI coding agents on the
repository below, pinned at an exact release commit. Each task = a new feature or a deliberate change
to existing behaviour that an upstream maintainer could plausibly accept.

HARD RULES (a candidate violating any rule is useless):
- NOT a bug fix. NOT a refactor. NOT docs-only. Must add or change observable behaviour.
- Must NOT already exist in the code at this commit, and must not be one of the recent changelog items.
- Implementable in pure Python inside the existing package (no new third-party dependencies),
  roughly 30–220 lines of source change, touching 1–3 source files.
- Deterministically testable with pytest and click.testing.CliRunner: no network, no real terminal,
  no timing/sleep, no OS-specific behaviour, no interactive TTY requirements.
- Backward compatible: all existing tests must keep passing.
- No security exploits; ordinary validation/redaction features are fine.

VARIATION: the set must differ in behaviour, rules or interactions — never rewordings of each other.
Use these behavioural axes and spread candidates across them (at least 6 different axes in total):
{{taxonomy}}

Return {{n}} candidates as JSON:
{"candidates": [{
  "id": "short-kebab-slug",
  "title": "imperative title, < 80 chars",
  "axis": "<axis id from the list>",
  "user_story": "As a CLI author I want ... so that ...",
  "api_change": "exact new/changed public API: names, signatures, parameters, defaults, import paths",
  "behaviours": ["precise observable behaviour 1 incl. edge cases and exact error message text if any", "..."],
  "files_likely_touched": ["src/click/....py"],
  "est_loc": 80,
  "difficulty": "easy|medium|hard",
  "novelty_keywords": ["distinctive new identifiers/phrases to grep upstream for, e.g. new param or function names"],
  "rationale": "why this is realistic and why it is this difficulty"
}]}

REPOSITORY MAP
{{intel}}
