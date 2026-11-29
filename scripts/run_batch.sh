#!/bin/zsh
# Usage: run_batch.sh <agent-glob> [parallelism]   e.g. run_batch.sh "sonnet opus" 3
cd "${0:A:h}/.."
P=${2:-3}
for a in ${=1}; do for f in raw/$a/T*/s*.md; do t=${f:h:t}; s=${f:t:r}; [ -f "results/samples/${a}_${t}_${s}.json" ] || echo "$a $t $s"; done; done \
 | xargs -P $P -L 1 sh -c 'python3 -I scripts/run_sample.py "$0" "$1" "$2" >> results/batch.log 2>&1 || echo "FAILED $0 $1 $2" >> results/batch.log'
echo "BATCH DONE: $1" >> results/batch.log
