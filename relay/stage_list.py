import json, sys
from pathlib import Path
keys = Path(__file__).resolve().parent.parent.joinpath("queue/pending.txt").read_text().split()
pre = sys.argv[1:]
print(json.dumps([f"C:\\Users\\Subham\\Projects\\taskforge-relay\\queue\\responses\\{k}.json" for k in keys if any(k.startswith(p) for p in pre)]))
