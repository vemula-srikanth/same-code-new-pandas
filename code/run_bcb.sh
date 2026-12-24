#!/bin/bash
# Project 13 BigCodeBench arm (PREREG_BCB.md). Waits for the Project 15 full study, then generates on the GPU one model
# at a time, then replays and compares on CPU. Resumable.
set -u
P=~/work/p13_pandas3
cd $P
unset PYTHONPATH; source ../env.sh >/dev/null 2>&1
export HF_HOME=$INDEP/cache/hf_p13bcb
PY=$INDEP/envs/indep/bin/python
T=$P/data_bcb/tasks.jsonl
N=$(wc -l < $T)
log(){ echo "$(date -u +%FT%TZ) $*" >> $P/progress_bcb.log; }
MODELS="Qwen/Qwen2.5-Coder-7B-Instruct|qc7|20
meta-llama/Llama-3.1-8B-Instruct|llama8|21
microsoft/phi-4|phi4|34
Qwen/Qwen2.5-Coder-14B-Instruct|qc14|34
Qwen/Qwen3-14B|qwen3_14|34
mistralai/Codestral-22B-v0.1|codestral22|50
Qwen/Qwen2.5-Coder-32B-Instruct|qc32|66
deepseek-ai/deepseek-coder-33b-instruct|dsc33|66"

until grep -q DONE ../p15_embed_serving/progress_full.log 2>/dev/null; do sleep 300; done
log "project 15 full study finished; starting BigCodeBench arm ($N tasks)"

gpu_ok(){
  local busy used free
  busy=$(pgrep -fa "${OTHER_JOBS_PATTERN:-vllm serve}" | grep -v -e pgrep -e '/work/')
  used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)
  free=$(( (81920 - used) / 1024 ))
  [ -z "$busy" ] && [ "$free" -ge "$1" ]
}

echo "$MODELS" | while IFS='|' read -r mid lab need; do
  out=$P/gen_bcb/$lab.jsonl
  if [ -f $out ] && [ "$(wc -l < $out)" -ge $N ]; then continue; fi
  waited=0
  until gpu_ok $need; do
    [ $waited -eq 0 ] && log "waiting for GPU for $lab (need ${need} GiB free, no other GPU job)"
    sleep 300; waited=$((waited+300))
    if [ $waited -ge 21600 ]; then log "SKIP $lab: GPU not available for 6 h"; continue 2; fi
  done
  log "start generate $lab"
  $PY code/generate_bcb.py --model $mid --data $T --out $out >> $P/gen_bcb_$lab.log 2>&1
  log "end generate $lab rc=$? rows=$(wc -l < $out 2>/dev/null)"
  rm -rf "$HF_HOME/hub"
done
log "generation phase over"

OUT=$P/replay_bcb; mkdir -p $OUT
LABS=$(for f in gen_bcb/*.jsonl; do n=$(basename $f .jsonl); [ "$(wc -l < $f)" -ge $N ] && echo $n; done | tr '\n' ' ')
log "replaying reference + $LABS"
jobs=$P/replay_bcb_jobs.txt; : > $jobs
for e in "b1 bcb233" "b2 bcb233" "p306 bcb306" "p312 bcb312"; do set -- $e
  [ -s $OUT/ref_$1.jsonl ] || echo "venvs/$2/bin/python -I code/replay_bcb.py $T $OUT ref_$1" >> $jobs
  for m in $LABS; do [ -s $OUT/${m}_$1.jsonl ] || echo "venvs/$2/bin/python -I code/replay_bcb.py $T $OUT ${m}_$1 gen_bcb/$m.jsonl" >> $jobs; done
done
xargs -P 6 -I{} bash -c '{} >> replay_bcb.log 2>&1' < $jobs
log "replays done"
C(){ venvs/$1/bin/python -I code/compare_bcb.py $OUT $2 $3; }
for m in ref $LABS; do
  C bcb233 ${m}_b1 ${m}_b2; C bcb306 ${m}_b1 ${m}_p306; C bcb312 ${m}_b1 ${m}_p312
done
ML=$(echo $LABS | tr ' ' ',')
venvs/bcb306/bin/python -I code/score_bcb.py $OUT p306 $ML > $P/score_bcb_p306.txt 2>&1
venvs/bcb312/bin/python -I code/score_bcb.py $OUT p312 $ML > $P/score_bcb_p312.txt 2>&1
log "scored"
echo DONE >> $P/progress_bcb.log
