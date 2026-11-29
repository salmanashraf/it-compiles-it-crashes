#!/bin/zsh
# Run the 20 pilot tasks through OpenAI Codex CLI and save each raw answer into the pilot pipeline.
#
# Usage (from anywhere):
#   ./run_codex.sh            # 20 tasks x 1 sample, plus a 2nd sample of the 5 risky tasks (same design as the Claude runs)
#   SAMPLES=3 ./run_codex.sh  # 3 samples of every task instead
#
# Afterwards, build and analyse the answers with the same harness as the Claude models:
#   ../scripts/run_batch.sh codex 3
#   python3 ../scripts/summarise.py
#
# Fairness notes:
# - Each answer comes from a fresh, ephemeral Codex session run in an EMPTY directory with a read-only sandbox,
#   so Codex cannot read this project or write files. Only its final message is kept.
# - The model is whatever Codex uses by default on the run date. It is recorded in results/codex-runs.csv.
#   To pin one, set MODEL, e.g.  MODEL=gpt-6.1-sol ./run_codex.sh
# - Check ~/.codex/AGENTS.md before running: any global instructions there are applied to every answer.
set -u
PILOT="${0:A:h:h}"
TASKS="$PILOT/scripts/tasks.json"
EMPTY="$(mktemp -d /tmp/codex-pilot-empty.XXXXXX)"
LOG="$PILOT/results/codex-runs.csv"
mkdir -p "$PILOT/results"
[ -f "$LOG" ] || echo "task_id,sample,model,cli_version,started,finished,exit_code,answer_chars" > "$LOG"
CLI_VERSION="$(codex --version 2>/dev/null | awk '{print $NF}')"
MODEL_ARGS=()
[ -n "${MODEL:-}" ] && MODEL_ARGS=(-m "$MODEL")

if [ -n "${SAMPLES:-}" ]; then
  JOBS=$(python3 -I -c "import json;t=json.load(open('$TASKS'));print(' '.join(f'{k}:s{i}' for k in t for i in range(1,$SAMPLES+1)))")
else
  JOBS=$(python3 -I -c "import json;t=json.load(open('$TASKS'));print(' '.join([f'{k}:s1' for k in t]+[f'{k}:s2' for k in ('T04','T05','T10','T14','T20')]))")
fi

for job in ${=JOBS}; do
  tid=${job%%:*}; s=${job##*:}
  out="$PILOT/raw/codex/$tid/$s.md"
  [ -s "$out" ] && { echo "skip $tid $s (exists)"; continue; }
  mkdir -p "${out:h}"
  prompt=$(python3 -I -c "import json,sys;print(json.load(open('$TASKS'))[sys.argv[1]]['prompt'])" "$tid")
  started=$(date -u +%FT%TZ)
  codex exec --sandbox read-only --skip-git-repo-check --ephemeral --json -C "$EMPTY" "${MODEL_ARGS[@]}" \
      -o "$out" "$prompt" < /dev/null > "${out%.md}.jsonl" 2> "${out%.md}.stderr"
  rc=$?
  model=$(grep -o '"model":"[^"]*"' "${out%.md}.jsonl" 2>/dev/null | head -1 | cut -d'"' -f4)
  echo "$tid,$s,${model:-${MODEL:-default}},$CLI_VERSION,$started,$(date -u +%FT%TZ),$rc,$(wc -c < "$out" 2>/dev/null | tr -d ' ')" >> "$LOG"
  echo "done $tid $s (exit $rc)"
done
rmdir "$EMPTY" 2>/dev/null
echo "All Codex generations finished. Next: ../scripts/run_batch.sh codex 3 && python3 ../scripts/summarise.py"
