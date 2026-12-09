#!/usr/bin/env bash
#SBATCH --job-name=cc-pilot
#SBATCH --partition=gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --gpus=1
#SBATCH --time=04:00:00
#SBATCH --no-requeue
#SBATCH --output=cc-pilot-%j.log
set -euo pipefail
: "${CC_WORK:?Set CC_WORK}"
: "${CC_REPO:?Set CC_REPO}"
: "${FASRC_CUDA_MODULE:?Set FASRC_CUDA_MODULE}"
module load "$FASRC_CUDA_MODULE"
if [[ -n "${FASRC_PYTHON_MODULE:-}" ]]; then module load "$FASRC_PYTHON_MODULE"; fi
export HF_HOME="$CC_WORK/huggingface"
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-4}"
export TOKENIZERS_PARALLELISM=false
export HF_HUB_DISABLE_TELEMETRY=1
cd "$CC_REPO"
# Explicit script/arguments, no eval and no automatic retry of failed science.
if [[ $# -lt 1 ]]; then printf 'Pass a repository Python entry point and its arguments.\n' >&2; exit 2; fi
srun "$CC_WORK/venv/bin/python" -u "$@"
