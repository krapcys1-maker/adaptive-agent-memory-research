#!/usr/bin/env bash
set -u
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
LOG="$ROOT/evidence"
export PYTHONPATH="$ROOT/guard" PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
export CUDA_VISIBLE_DEVICES="" HIP_VISIBLE_DEVICES="" ROCR_VISIBLE_DEVICES="" GIT_TERMINAL_PROMPT=0 GIT_NO_LAZY_FETCH=1
export PATH="$ROOT/venv/bin:$PATH"
run() {
  local log="$1"; shift
  { printf '+ '; printf '%q ' "$@"; printf '\n'; "$@"; code=$?; printf '\nexit=%s\n' "$code"; return "$code"; } >"$LOG/$log" 2>&1
}
cd "$ROOT/checkout" || exit
run environment.log bash -c 'git rev-parse HEAD; git rev-parse --is-shallow-repository; git status --porcelain; cat /etc/os-release; uname -smr; python --version; python -m pytest --version; python -c "import sys; assert sys._aamr_audit_guard; print(\"Python network and sealed-path guard active\")"; python -m pip freeze'
run private.log python tools/experience_memory/parity/check_v5b_parity.py private --v5b-dir tools/alfworld_ladder/v5b --seeds 0-9 --require & a=$!
run public.log python tools/experience_memory/parity/check_v5b_parity.py public --seeds 0-4 & b=$!
run pytest.log pytest tests/test_experience_memory.py tests/test_experience_memory_parity_cert.py & c=$!
run certificate.log python tools/experience_memory/parity/make_parity_cert.py check & j=$!
run input-hashes.log python "$LOG/check-input-hashes.py" & i=$!
fail=0
for pid in "$a" "$b" "$c" "$j" "$i"; do wait "$pid" || fail=1; done
run clean-after.log git status --porcelain --untracked-files=all
exit "$fail"
