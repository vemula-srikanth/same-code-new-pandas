#!/bin/bash
# One-off CPU setup on the lab: DS-1000 data (checked against the pilot's SHA-256) and three replay venvs.
set -eu
P=~/work/p13_pandas3
cd $P
unset PYTHONPATH; source ../env.sh >/dev/null 2>&1
mkdir -p data venvs gen
if [ ! -s data/ds1000_test.jsonl ]; then
  $INDEP/envs/indep/bin/python -c "
from huggingface_hub import hf_hub_download; import shutil
p = hf_hub_download('xlangai/DS-1000', 'test.jsonl', repo_type='dataset', cache_dir='$INDEP/cache/hf_p13_data')
shutil.copy(p, 'data/ds1000_test.jsonl')"
fi
echo "57b93fbde78ba5d0cc622648b1f0770a29c8cede9ad50d6cfc2d6598f8140702  data/ds1000_test.jsonl" | sha256sum -c
for v in "v233 2.3.3" "v306 3.0.6" "v312 3.1.2"; do set -- $v
  [ -x venvs/$1/bin/python ] || $INDEP/envs/indep/bin/python -m venv venvs/$1
  venvs/$1/bin/pip install -q "pandas==$2" numpy==2.2.6 scipy==1.15.3 python-dateutil==2.9.0.post0 pytz==2025.2 tzdata==2025.2
  venvs/$1/bin/pip freeze > env_$1.txt
done
venvs/v233/bin/python -V
echo SETUP_OK
