#!/bin/bash
# Project 13 model arm on the lab. Waits for project 15, then generates on the GPU one model at a time, then replays on CPU.
# Resumable: finished generations (gen/<name>.jsonl with all 291 rows) and finished replays are skipped.
set -u
P=~/work/p13_pandas3
cd $P
unset PYTHONPATH; source ../env.sh >/dev/null 2>&1
export HF_HOME=$INDEP/cache/hf_p13
PY=$INDEP/envs/indep/bin/python
D=$P/data/ds1000_test.jsonl
log(){ echo "$(date -u +%FT%TZ) $*" >> $P/progress.log; }

# model id | short label | GPU memory needed (GiB, weights + margin)
MODELS="Qwen/Qwen2.5-Coder-7B-Instruct|qc7|20
meta-llama/Llama-3.1-8B-Instruct|llama8|21
microsoft/phi-4|phi4|34
Qwen/Qwen2.5-Coder-14B-Instruct|qc14|34
Qwen/Qwen3-14B|qwen3_14|34
mistralai/Codestral-22B-v0.1|codestral22|50
Qwen/Qwen2.5-Coder-32B-Instruct|qc32|70
deepseek-ai/deepseek-coder-33b-instruct|dsc33|66"

until grep -q DONE ../p15_embed_serving/progress.log 2>/dev/null; do sleep 120; done
log "project 15 finished; starting model arm"

gpu_ok(){ # $1 = GiB needed. No other GPU job running, and enough free GPU memory.
  local busy used free
  busy=$(pgrep -fa "${OTHER_JOBS_PATTERN:-vllm serve}" | grep -v -e pgrep -e '/work/')
  used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)
  free=$(( (81920 - used) / 1024 ))
  [ -z "$busy" ] && [ "$free" -ge "$1" ]
}

echo "$MODELS" | while IFS='|' read -r mid lab need; do
  out=$P/gen/$lab.jsonl
  if [ -f $out ] && [ "$(wc -l < $out)" -ge 291 ]; then continue; fi
  waited=0
  until gpu_ok $need; do
    [ $waited -eq 0 ] && log "waiting for GPU for $lab (need ${need} GiB free, no other GPU job)"
    sleep 300; waited=$((waited+300))
    if [ $waited -ge 21600 ]; then log "SKIP $lab: GPU not available for 6 h"; continue 2; fi
  done
  log "start generate $lab"
  $PY code/generate.py --model $mid --data $D --out $out >> $P/gen_$lab.log 2>&1
  log "end generate $lab rc=$? rows=$(wc -l < $out 2>/dev/null)"
  rm -rf "$HF_HOME/hub/models--${mid//\//--}"
done
log "generation phase over"

# CPU replays: reference + every model with a complete generation file
cd $P
OUT=$P/replay; mkdir -p $OUT
LABS=$(for f in gen/*.jsonl; do n=$(basename $f .jsonl); [ "$(wc -l < $f)" -ge 291 ] && echo $n; done | tr '\n' ' ')
log "replaying reference + $LABS"
jobs=$P/replay_jobs.txt; : > $jobs
for e in "b1 v233" "b2 v233" "p306 v306" "p312 v312"; do set -- $e
  [ -s $OUT/ref_$1.jsonl ] || echo "venvs/$2/bin/python -I code/replay.py $D $OUT ref_$1" >> $jobs
  for m in $LABS; do [ -s $OUT/${m}_$1.jsonl ] || echo "venvs/$2/bin/python -I code/replay_models.py $D gen/$m.jsonl $OUT ${m}_$1" >> $jobs; done
done
xargs -P 16 -I{} bash -c '{} >> replay.log 2>&1' < $jobs
log "replays done"
C(){ venvs/$1/bin/python -I code/compare.py $D $OUT $2 $3; }
C v233 ref_b1 ref_b2; C v306 ref_b1 ref_p306; C v312 ref_b1 ref_p312
for m in $LABS; do
  C v233 ${m}_b1 ${m}_b2; C v233 ref_b1 ${m}_b1
  C v306 ${m}_b1 ${m}_p306; C v306 ref_b1 ${m}_p306
  C v312 ${m}_b1 ${m}_p312; C v312 ref_b1 ${m}_p312
done
ML=$(echo $LABS | tr ' ' ',')
$PY -I code/score_models.py $D $OUT p306 $ML > $P/score_p306.txt 2>&1
$PY -I code/score_models.py $D $OUT p312 $ML > $P/score_p312.txt 2>&1
log "scored"
echo DONE >> $P/progress.log
