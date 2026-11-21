#!/usr/bin/env bash
# Read-only discovery; safe on a login node. No model computation here.
set -euo pipefail
hostname
id
printf '\nSlurm version and visible GPU partitions\n'
sinfo --version
sinfo -p gpu_test,gpu,gpu_h200,gpu_requeue,seas_gpu -o '%P %a %l %D %G' || true
printf '\nYour accounting associations (visibility is site-dependent)\n'
sacctmgr -nP show assoc where user="$USER" format=Cluster,Account,Partition,QOS || true
printf '\nYour current jobs\n'
squeue -u "$USER"
printf '\nStorage locations; verify the group allocation before creating a work directory\n'
printf 'SCRATCH=%s\n' "${SCRATCH:-unset}"
printf '\nAvailable software modules\n'
module-query cuda || true
module-query python || true
module-query conda || true
