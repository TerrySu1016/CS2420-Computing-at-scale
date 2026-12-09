#!/usr/bin/env bash
#SBATCH --job-name=cc-env
#SBATCH --partition=gpu_test
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --gpus=1
#SBATCH --time=01:00:00
#SBATCH --no-requeue
#SBATCH --output=cc-env-%j.log
set -euo pipefail
: "${CC_WORK:?Set CC_WORK to an approved writable scratch/project directory}"
: "${CC_REPO:?Set CC_REPO to the absolute repository directory}"
: "${FASRC_CUDA_MODULE:?Set the CUDA module reported by module-query cuda}"
module load "$FASRC_CUDA_MODULE"
if [[ -n "${FASRC_PYTHON_MODULE:-}" ]]; then module load "$FASRC_PYTHON_MODULE"; fi
nvidia-smi
mkdir -p "$CC_WORK"
export HF_HOME="$CC_WORK/huggingface"
export PIP_CACHE_DIR="$CC_WORK/pip-cache"
python3 -c 'import sys; assert (3,10) <= sys.version_info[:2] <= (3,11), "Use Python 3.10 or 3.11 with the pinned environment"'
if [[ -e "$CC_WORK/venv" ]]; then
    printf 'Environment already exists; inspect it instead of overwriting it.\n' >&2
    exit 1
fi
python3 -m venv "$CC_WORK/venv"
"$CC_WORK/venv/bin/python" -m pip install -r "$CC_REPO/requirements-validation.txt"
"$CC_WORK/venv/bin/python" -m pip check
"$CC_WORK/venv/bin/python" "$CC_REPO/cluster/fasrc/probe.py"
"$CC_WORK/venv/bin/python" -m pip freeze > "$CC_WORK/environment-${SLURM_JOB_ID}.txt"
