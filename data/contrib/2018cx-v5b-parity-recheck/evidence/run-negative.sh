#!/usr/bin/env bash
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
export PYTHONPATH="$ROOT/guard" PYTHONDONTWRITEBYTECODE=1
export CUDA_VISIBLE_DEVICES="" HIP_VISIBLE_DEVICES="" ROCR_VISIBLE_DEVICES="" GIT_TERMINAL_PROMPT=0 GIT_NO_LAZY_FETCH=1
export PATH="$ROOT/venv/bin:$PATH"
D=$(mktemp -d)
trap 'rm -rf -- "$D"' EXIT
git clone --local --shared --quiet "$ROOT/checkout" "$D/work"
cd "$D/work"
git checkout --detach --quiet "$(git -C "$ROOT/checkout" rev-parse HEAD)"
file=tools/experience_memory/experience_memory/retrieval.py
python - "$file" <<'PY'
import sys
from pathlib import Path
assert sys._aamr_audit_guard
p = Path(sys.argv[1])
src = p.read_bytes()
old = b'stable_hash(query_id, seed, "ret")'
new = b'stable_hash(query_id, seed, "ret-negctrl")'
assert src.count(old) == 1
p.write_bytes(src.replace(old, new))
PY
test "$(git diff --name-only)" = "$file"
git diff -- "$file" > "$ROOT/evidence/negative.diff"
set +e
{ echo '+ python tools/experience_memory/parity/check_v5b_parity.py public --seeds 0-4'
  python tools/experience_memory/parity/check_v5b_parity.py public --seeds 0-4
  rc=$?; printf '\nexit=%s\n' "$rc"
} > "$ROOT/evidence/negative-public.log" 2>&1
set -e
test "$rc" -eq 1
grep -q '^MISMATCH ' "$ROOT/evidence/negative-public.log"
