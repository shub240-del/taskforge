#!/bin/bash
# One-take demo for the walkthrough video. Run from the repo root with Docker running.
set -e
banner(){ printf "\n\033[1;44m  %s  \033[0m\n\n" "$1"; sleep 2; }
banner "1/5 Baseline certification: pallets/click @ 8.5.1 (exact SHA)"
grep -E "base_ref|base_commit" configs/click.yaml
taskforge baseline --repo click
banner "2/5 Generation (offline replay of the recorded LLM calls)"
taskforge generate --repo click --mode replay | head -30
ls cache/llm | wc -l
banner "3/5 Package (byte-stable Harbor v0.25 tasks)"
taskforge package --repo click
ls tasks/click
banner "4/5 Exact Harbor validation matrix on one task"
T=tasks/click/click-mutually-exclusive-options
harbor run -p $T -a nop    -k 1 -o runs/demo/nop    --no-delete -y | tail -8
harbor run -p $T -a oracle -k 1 -o runs/demo/oracle --no-delete -y | tail -8
banner "5/5 Evidence"
taskforge report --repo click
python3 -c "import json;m=json.load(open('reports/metrics.json'));print({k:m[k] for k in ('tasks_packaged','harbor_nop_zero','harbor_oracle_one','mean_mutation_kill_rate','axes_covered')})"
echo "Open reports/index.html"
