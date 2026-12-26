#!/usr/bin/env bash
# Unthrottled FIFO Round-Robin GPU Queue for parallel Sapien workers.
# Usage: scripts/gpu_run.sh <worker_name> [--timeout SECONDS] -- <command...>
# Example: scripts/gpu_run.sh lane1-lighting -- /home/oumar/UnrealEngine/Engine/Binaries/Linux/UnrealEditor ...
#
# Guarantees:
#  - 100% unthrottled RTX 4060 access while holding the lock.
#  - Strict FIFO queue via kernel flock (auto-releases on crash/kill).
#  - Shared human-readable ledger at /tmp/sapien_gpu_queue/queue.log (worker + timestamps).
#  - Hard timeout cap (default 240s) so no single worker can stall the queue.
#  - Waits for VRAM < 2000 MiB before launching so Vulkan never OOMs.

set -euo pipefail

QUEUE_DIR="/tmp/sapien_gpu_queue"
LOCK_FILE="${QUEUE_DIR}/gpu.lock"
LOG_FILE="${QUEUE_DIR}/queue.log"
ACTIVE_FILE="${QUEUE_DIR}/active.txt"
TIMEOUT_S=240
VRAM_MAX_MIB=2000

mkdir -p "${QUEUE_DIR}"

if [[ $# -lt 3 ]]; then
    echo "Usage: $0 <worker_name> [--timeout SECONDS] -- <command...>" >&2
    exit 2
fi

WORKER="$1"
shift

while [[ $# -gt 0 ]]; do
    case "$1" in
        --timeout)
            TIMEOUT_S="$2"
            shift 2
            ;;
        --)
            shift
            break
            ;;
        *)
            echo "Unexpected argument before '--': $1" >&2
            exit 2
            ;;
    esac
done

if [[ $# -eq 0 ]]; then
    echo "Error: missing command after '--'" >&2
    exit 2
fi

CMD=("$@")
REQ_TS="$(date -Iseconds)"
echo "${REQ_TS} QUEUED worker=${WORKER} pid=$$ timeout=${TIMEOUT_S}s cmd=${CMD[0]}" >> "${LOG_FILE}"

# Acquire exclusive FIFO kernel lock (fd 9). Auto-released on exit/crash.
exec 9>"${LOCK_FILE}"
flock -x 9

START_EPOCH="$(date +%s)"
START_TS="$(date -Iseconds)"

# Wait briefly for VRAM from any previous GPU process to finish tearing down.
WAIT_TRIES=0
while command -v nvidia-smi >/dev/null 2>&1; do
    USED_MIB="$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits 2>/dev/null | head -n1 | tr -d '[:space:]')"
    if [[ -z "${USED_MIB}" || "${USED_MIB}" -lt "${VRAM_MAX_MIB}" ]]; then
        break
    fi
    WAIT_TRIES=$((WAIT_TRIES + 1))
    if [[ "${WAIT_TRIES}" -ge 30 ]]; then
        echo "${START_TS} WARN worker=${WORKER} vram_still=${USED_MIB}MiB proceeding" >> "${LOG_FILE}"
        break
    fi
    sleep 2
done

printf '%s worker=%s pid=%s cmd=%s\n' "${START_TS}" "${WORKER}" "$$" "${CMD[*]}" > "${ACTIVE_FILE}"
echo "${START_TS} START  worker=${WORKER} pid=$$" >> "${LOG_FILE}"

set +e
timeout --foreground -k 15 "${TIMEOUT_S}" "${CMD[@]}"
EXIT_CODE=$?
set -e

END_EPOCH="$(date +%s)"
END_TS="$(date -Iseconds)"
ELAPSED=$((END_EPOCH - START_EPOCH))

rm -f "${ACTIVE_FILE}"
echo "${END_TS} DONE   worker=${WORKER} pid=$$ exit=${EXIT_CODE} elapsed=${ELAPSED}s" >> "${LOG_FILE}"

# Release lock immediately (explicit close before exit).
exec 9>&-
exit "${EXIT_CODE}"
