#!/usr/bin/env bash
# Resource requests and dependencies are supplied by campaign.py.
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --no-requeue
set -euo pipefail
if [[ $# -lt 5 ]]; then
    printf 'Usage: campaign.sbatch REPO MANIFEST CUDA_MODULE PYTHON_MODULE MODE [ARGS...]\n' >&2
    exit 2
fi
repo=$1
manifest=$2
cuda_module=$3
python_module=$4
shift 4
module load "$python_module"
case "${1:-}" in
    worker) module load "$cuda_module" ;;
esac
cd "$repo"
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-4}"
export TOKENIZERS_PARALLELISM=false
export HF_HUB_DISABLE_TELEMETRY=1
exec python3 -u cluster/fasrc/campaign.py "$@" --manifest "$manifest"
