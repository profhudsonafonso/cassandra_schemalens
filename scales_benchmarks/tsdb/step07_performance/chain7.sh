#!/usr/bin/env bash
# Sequential Step 7 chain for one scale: for each benchmark in scope, correctness then benchmark; stops at the first failure.
S=$1; shift; cd "$(dirname "$0")"
for b in "$@"; do
  ./run_step07.sh correctness --benchmark "$b" --scale "$S" || { echo "CHAIN_STOP correctness $b $S"; exit 1; }
  ./run_step07.sh benchmark --benchmark "$b" --scale "$S" || { echo "CHAIN_STOP benchmark $b $S"; exit 1; }
done
echo "CHAIN_DONE $S"
