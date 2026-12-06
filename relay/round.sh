#!/bin/bash
# One shuttle round: ingest relay answers -> advance pipeline -> stage new requests.
cd "$(dirname "$0")/.." && . /home/claude/.venv/bin/activate
sleep 2
python -m taskforge.cli ingest /mnt/user-data/uploads/Projects/taskforge-relay/queue/responses
python -m taskforge.cli generate --repo click --parallel 8 2>&1 | grep -vE "waiting for LLM" | tail -25
echo "=== pending:"; cat queue/pending.txt | cut -c1-8 | tr '\n' ' '; echo
python3 relay/shuttle_out.py > /tmp/commit.json
python3 -c "import json;print(json.dumps([f['devicePath'].replace('requests','responses') for f in json.load(open('/tmp/commit.json'))]))" > /tmp/stage.json
