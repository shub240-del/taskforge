# Demo video script (target 4:30)

Record your screen with OBS or the Windows Game Bar (Win+Alt+R). Show the terminal running
`record_demo.sh` (or replay `demo.cast`), the files in VS Code or GitHub, and `reports/index.html` in a browser.

| Time | Screen | Say (roughly) |
|---|---|---|
| 0:00–0:20 | Title slide | "This is TaskForge. Every coding task it generates ships with proof that it is valid." |
| 0:20–0:50 | Architecture slide | "Hand-written SWE tasks leak hints and their tests often reward wrong code. TaskForge reads Click at a pinned release, proposes features across nine behavioural axes, and uses separate AI roles: an architect writes the spec, an implementer the reference patch, a blind test author writes tests from the spec only, and a red team writes plausible wrong implementations." |
| 0:50–1:40 | Terminal: `record_demo.sh` part 1 (baseline + generate replay) | "Stage one checks out the exact 40-character commit and certifies 2,434 passing tests twice. Generation replays from our recorded LLM cache, 48 calls, so you can reproduce it offline. Here you can see repair loops: tests that failed against a correct implementation were sent back with the pytest error and fixed automatically." |
| 1:40–2:40 | Terminal part 2: the two exact harbor commands on one task | "This is the validation matrix from the brief: `harbor run … -a nop` gives 0.0, `-a oracle` gives 1.0. We ran this for all five tasks: five out of five." |
| 2:40–3:30 | Open `tasks/click/click-mutually-exclusive-options`: instruction.md, task.toml (base_commit), fail_to_pass.json, Dockerfile, test.sh | "Each package follows Harbor's layout. The environment is hermetic: the repo snapshot at the exact SHA and pinned wheels, so no network and no future upstream history. The verifier restores the original tests before scoring, so an agent can't cheat by editing them." |
| 3:30–4:10 | Browser: `reports/index.html` | "The dashboard: 5 certified tasks on 5 axes, max similarity 0.30, mutation kill rates, and red-team rewards like 0.44 that show partial credit works. The failure gallery shows the ideas we rejected and why. We also report weak spots honestly, like the two tasks with low mutation scores." |
| 4:10–4:30 | Closing slide | "Everything is reproducible with one command, `make judge`. Next: zod and jsoncpp adapters, and calibrating difficulty with real agents. Thank you." |
