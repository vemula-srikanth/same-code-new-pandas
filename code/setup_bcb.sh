#!/bin/bash
# CPU setup for the BigCodeBench arm (PREREG_BCB.md): task selection and three venvs that differ only in pandas.
# Fails loudly if any venv does not import the intended pandas version.
set -eu
P=~/work/p13_pandas3
cd $P
unset PYTHONPATH; source ../env.sh >/dev/null 2>&1
echo "d9a4965821c9507ebdfb551c288656b2d5fe553234f5183044333ca8a4018267  data_bcb/bcb_v014.parquet" | sha256sum -c
COMMON="numpy==2.2.6 scipy==1.15.3 python-dateutil==2.9.0.post0 pytz==2025.2 tzdata==2025.2 regex==2026.12.19 matplotlib==3.11.2 scikit-learn==1.9.1"
for v in "bcb233 2.3.3" "bcb306 3.0.6" "bcb312 3.1.2"; do set -- $v
  [ -x venvs/$1/bin/python ] || $INDEP/envs/indep/bin/python -m venv venvs/$1
  venvs/$1/bin/pip install -q "pandas==$2" $COMMON
  got=$(env -i HOME=/tmp venvs/$1/bin/python -c 'import pandas, numpy, sklearn, matplotlib; print(pandas.__version__)')
  [ "$got" = "$2" ] || { echo "VENV CHECK FAILED $1: pandas $got"; exit 1; }
  venvs/$1/bin/pip freeze > env_$1.txt
done
# differ only in pandas
diff <(grep -v '^pandas==' env_bcb233.txt) <(grep -v '^pandas==' env_bcb306.txt)
diff <(grep -v '^pandas==' env_bcb233.txt) <(grep -v '^pandas==' env_bcb312.txt)
[ -s data_bcb/tasks.jsonl ] || ../p15_embed_serving/venv_audit/bin/python code/bcb_select.py data_bcb/bcb_v014.parquet data_bcb/tasks.jsonl
wc -l data_bcb/tasks.jsonl
echo SETUP_BCB_OK
