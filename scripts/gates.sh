#!/usr/bin/env bash
# Silah gates. Run bare from anywhere in the repository:
#   bash scripts/gates.sh          all gates, last line ALL GATES PASS or GATES FAILED: <names>
#   bash scripts/gates.sh --fast   G1 to G4, last line FAST GATES PASS or GATES FAILED: <names>
# Each gate prints one line "G<n> <NAME>: PASS" or "G<n> <NAME>: FAIL" (with the
# tail of its log under a failure). A missing script or suite is a FAIL, never
# a skip. Exit code 0 only on pass. Logs are in var/gates/ (gitignored).
set -u
cd "$(dirname "$0")/.." || exit 1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1

FAST=0
[ "${1:-}" = "--fast" ] && FAST=1

# A built file is rebuilt from source: start every run without dist/, so the
# tests read web/ and G5 builds dist/ afresh for G6 and G7.
rm -rf dist
LOGS=var/gates
rm -rf "$LOGS"
mkdir -p "$LOGS"
FAILED=()

gate() {
  local id="$1" name="$2"
  shift 2
  if "$@" >"$LOGS/$id.log" 2>&1; then
    echo "$id $name: PASS"
  else
    echo "$id $name: FAIL"
    tail -n 8 "$LOGS/$id.log" | sed 's/^/    /'
    FAILED+=("$id")
  fi
}

need() { [ -f "$1" ] || { echo "missing $1"; return 1; }; }

g1_guard() { need scripts/guard.py && uv run --quiet python scripts/guard.py; }
g2_contract() {
  need contract/check.py &&
    uv run --quiet python contract/check.py data/ &&
    uv run --quiet python contract/check.py fixtures/bundle/
}
g3_tests() { uv run --quiet pytest -q; }
g4_standin() {
  need funnel/standin.py &&
    uv run --quiet python -m funnel.standin --out "$LOGS/standin" &&
    diff -r "$LOGS/standin" fixtures/bundle
}

gate G1 GUARD g1_guard
gate G2 CONTRACT g2_contract
gate G3 TESTS g3_tests
gate G4 STANDIN g4_standin

if [ "$FAST" -eq 1 ]; then
  if [ "${#FAILED[@]}" -eq 0 ]; then
    echo "FAST GATES PASS"
    exit 0
  fi
  echo "GATES FAILED: ${FAILED[*]}"
  exit 1
fi

g5_build() { need scripts/build.py && uv run --quiet python scripts/build.py; }
g6_smoke() { need scripts/smoke.py && uv run --quiet python scripts/smoke.py; }
g7_offline() { need scripts/offline_check.py && uv run --quiet python scripts/offline_check.py; }
g8_claims() { need scripts/claims.py && uv run --quiet python scripts/claims.py; }

gate G5 BUILD g5_build
gate G6 SMOKE g6_smoke
gate G7 OFFLINE g7_offline
gate G8 CLAIMS g8_claims

# G9 prints its own "not yet on" line while docs/pitch/ALLOWED-NUMBERS.txt is absent.
if [ -f scripts/numbers.py ] && uv run --quiet python scripts/numbers.py >"$LOGS/G9.log" 2>&1; then
  if grep -q "^G9 NUMBERS: NOT YET ON" "$LOGS/G9.log"; then
    grep "^G9 NUMBERS: NOT YET ON" "$LOGS/G9.log"
  else
    echo "G9 NUMBERS: PASS"
  fi
else
  echo "G9 NUMBERS: FAIL"
  [ -f "$LOGS/G9.log" ] && tail -n 8 "$LOGS/G9.log" | sed 's/^/    /'
  FAILED+=("G9")
fi

if [ "${#FAILED[@]}" -eq 0 ]; then
  echo "ALL GATES PASS"
  exit 0
fi
echo "GATES FAILED: ${FAILED[*]}"
exit 1
