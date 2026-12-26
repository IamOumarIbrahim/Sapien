#!/usr/bin/env bash
# Lightweight CPU build gate (max 2 concurrent Build.sh runs) so 8 parallel
# workers do not thrash CPU/RAM during Unreal C++ compilation.
# Usage: scripts/build_run.sh <worker_name> -- <Build.sh command...>

set -euo pipefail

QUEUE_DIR="/tmp/sapien_gpu_queue"
LOG_FILE="${QUEUE_DIR}/build.log"
mkdir -p "${QUEUE_DIR}"

if [[ $# -lt 3 ]]; then
    echo "Usage: $0 <worker_name> -- <command...>" >&2
    exit 2
fi

WORKER="$1"
shift
if [[ "$1" == "--" ]]; then
    shift
fi

# Two build slots (slot 0 and slot 1) for up to 2 concurrent builds.
SLOT=""
while [[ -z "${SLOT}" ]]; do
    for i in 0 1; do
        exec 8>"${QUEUE_DIR}/build_slot_${i}.lock"
        if flock -n 8; then
            SLOT="$i"
            break
        fi
        exec 8>&-
    done
    if [[ -z "${SLOT}" ]]; then
        sleep 3
    fi
done

START_EPOCH="$(date +%s)"
echo "$(date -Iseconds) START worker=${WORKER} slot=${SLOT} pid=$$" >> "${LOG_FILE}"

set +e
"$@"
EXIT_CODE=$?
set -e

ELAPSED=$(( $(date +%s) - START_EPOCH ))
echo "$(date -Iseconds) DONE  worker=${WORKER} slot=${SLOT} pid=$$ exit=${EXIT_CODE} elapsed=${ELAPSED}s" >> "${LOG_FILE}"
exec 8>&-
exit "${EXIT_CODE}"
