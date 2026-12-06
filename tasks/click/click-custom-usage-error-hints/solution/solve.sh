#!/bin/bash
# Oracle: apply the reference implementation (Harbor copies solution/ to /solution).
set -euo pipefail
cd /app/repo
git apply --whitespace=nowarn /solution/solution.patch
