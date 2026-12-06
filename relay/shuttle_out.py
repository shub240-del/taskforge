"""Stage pending LLM requests for transfer to the relay machine; print the commit list."""
import json, shutil, sys
from pathlib import Path
root = Path(__file__).resolve().parent.parent
out = Path("/mnt/user-data/outputs/queue_out"); out.mkdir(parents=True, exist_ok=True)
shipped_f = root / "queue" / "shipped.txt"
shipped = set(shipped_f.read_text().split()) if shipped_f.exists() else set()
keys = [k for k in (root / "queue" / "pending.txt").read_text().split() if k and k not in shipped]
if "--all" in sys.argv:
    keys = [k for k in (root / "queue" / "pending.txt").read_text().split() if k]
with open(shipped_f, "a") as fh:
    fh.write("".join(k + "\n" for k in keys))
files = []
for k in keys:
    shutil.copy2(root / "queue" / "requests" / f"{k}.json", out / f"{k}.json")
    files.append({"devicePath": f"C:\\Users\\Subham\\Projects\\taskforge-relay\\queue\\requests\\{k}.json",
                  "stagedPath": str(out / f"{k}.json")})
print(json.dumps(files))
