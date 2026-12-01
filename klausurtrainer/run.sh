#!/usr/bin/env sh
set -e
mkdir -p /data/uploads
export KLAUSURTRAINER_DATA_DIR=/data
exec uvicorn app:app --host 0.0.0.0 --port 8765
