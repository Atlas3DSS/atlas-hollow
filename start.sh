#!/bin/sh
set -eu
exec "${ATLAS_MESH_PYTHON:-python3}" -IB "$(dirname "$0")/bootstrap.py" "$@"
