#!/bin/zsh
# One-round repair for the Codex arm: same flags as run_codex.sh, prompt = repair/codex/<task>/feedback-prompt.md.
# Saves raw/codex/<task>/r1.md and logs to results/codex-runs.csv, then builds and analyses each repaired answer.
PILOT="${0:A:h:h}"
LOG="$PILOT/results/codex-runs.csv"
EMPTY=$(mktemp -d)
CLI_VERSION=$(codex --version 2>/dev/null | awk '{print $NF}')
for tid in T04 T05 T10 T14 T20; do
  out="$PILOT/raw/codex/$tid/r1.md"
  [ -s "$out" ] && { echo "skip $tid r1 (exists)"; continue; }
  started=$(date -u +%FT%TZ)
  codex exec --sandbox read-only --skip-git-repo-check --ephemeral --json -C "$EMPTY" \
      -o "$out" "$(cat "$PILOT/repair/codex/$tid/feedback-prompt.md")" < /dev/null > "${out%.md}.jsonl" 2> "${out%.md}.stderr"
  rc=$?
  echo "$tid,r1,default,$CLI_VERSION,$started,$(date -u +%FT%TZ),$rc,$(wc -c < "$out" 2>/dev/null | tr -d ' ')" >> "$LOG"
  echo "done $tid r1 (exit $rc)"
done
rmdir "$EMPTY" 2>/dev/null
cd "$PILOT"
for tid in T04 T05 T10 T14 T20; do python3 -I scripts/run_sample.py codex $tid r1 >> results/batch.log 2>&1; grep "^codex/$tid/r1" results/batch.log | tail -1; done
