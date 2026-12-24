#!/bin/bash
# Re-run only the pandas 3.1.2 arm. The first run had no pandas installed in venvs/v312 (an incomplete setup),
# so every 3.1.2 replay failed loudly. Bad outputs are kept in replay_bad312/ for the record.
set -u
P=~/work/p13_pandas3
cd $P
unset PYTHONPATH; source ../env.sh >/dev/null 2>&1
PY=$INDEP/envs/indep/bin/python
D=$P/data/ds1000_test.jsonl
OUT=$P/replay
log(){ echo "$(date -u +%FT%TZ) $*" >> $P/progress.log; }
venvs/v312/bin/pip freeze > env_v312.txt
mkdir -p replay_bad312
mv $OUT/*_p312.jsonl replay_bad312/ 2>/dev/null
mv score_p312.txt replay_bad312/ 2>/dev/null
LABS=$(for f in gen/*.jsonl; do n=$(basename $f .jsonl); [ "$(wc -l < $f)" -ge 291 ] && echo $n; done | tr '\n' ' ')
log "rerun p312: replaying reference + $LABS"
jobs=$P/replay_jobs_p312.txt; : > $jobs
echo "venvs/v312/bin/python -I code/replay.py $D $OUT ref_p312" >> $jobs
for m in $LABS; do echo "venvs/v312/bin/python -I code/replay_models.py $D gen/$m.jsonl $OUT ${m}_p312" >> $jobs; done
xargs -P 16 -I{} bash -c '{} >> replay_p312.log 2>&1' < $jobs
C(){ venvs/$1/bin/python -I code/compare.py $D $OUT $2 $3; }
C v312 ref_b1 ref_p312
for m in $LABS; do C v312 ${m}_b1 ${m}_p312; C v312 ref_b1 ${m}_p312; done
ML=$(echo $LABS | tr ' ' ',')
$PY -I code/score_models.py $D $OUT p312 $ML > $P/score_p312.txt 2>&1
log "rerun p312 scored"
echo DONE_P312 >> $P/progress.log
