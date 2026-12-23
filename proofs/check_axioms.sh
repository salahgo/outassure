#!/usr/bin/env bash
# Fails unless every theorem listed in Theorems.lean depends only on Lean/Mathlib's standard axioms.
set -eu
cd "$(dirname "$0")"
export PATH="$HOME/.elan/bin:$PATH"
out=$(lake env lean Theorems.lean 2>&1)
echo "$out"
n=$(grep -c "#print axioms" Theorems.lean)
got=$(echo "$out" | grep -c "depends on axioms\|does not depend on any axioms" || true)
[ "$got" -eq "$n" ] || { echo "AXIOM CHECK FAILED: expected $n reports, got $got"; exit 1; }
bad=$(echo "$out" | grep "depends on axioms" | sed 's/.*depends on axioms: \[\(.*\)\]/\1/' | tr ',' '\n' | sed 's/ //g' \
      | grep -v -E '^(propext|Classical\.choice|Quot\.sound)$' || true)
[ -z "$bad" ] || { echo "AXIOM CHECK FAILED: non-standard axioms: $bad"; exit 1; }
echo "AXIOM CHECK PASSED ($n theorems)"
