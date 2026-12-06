# Models and coding agents (declaration)

## Inside the TaskForge pipeline (task generation)
All calls go through `taskforge/llm/client.py` and are recorded verbatim in `cache/llm/<sha256>.json`
(request + response), so every generated artifact is traceable to the exact prompt and model.

| Role | Tier | Models (Google Gemini API) |
|---|---|---|
| Architect: ideation and requirements (`ideate`, `spec`) | strong | `gemini-3-flash-preview`, then a deterministic pool of `gemini-3.8-flash` / `gemini-3.5-flash` / `gemini-flash-latest` |
| Implementer: reference patch (`implement`) | strong | same pool |
| Test Author: blind acceptance tests (`tests`) | strong | same pool |
| Red Team: plausible-but-wrong implementations (`redteam`) | strong | same pool |
| Auditor: spec/test alignment, realism (`audit`) | fast | `gemini-2.5-flash` |

The relay may fall back to another model in the pool on HTTP 429/503; the response record stores the model that actually answered.
Prompts are versioned files in `taskforge/llm/prompts/`; the prompt hash is part of the cache key.

## Used to build TaskForge itself
- **Claude (Anthropic), via Claude Code**, acting as the coding agent that wrote the TaskForge source,
  templates, docs and submission material, and that operated the pipeline. It did not hand-write any
  generated task's spec, solution or tests: those come only from the pipeline roles above (see MANUAL_FIXES.md).
