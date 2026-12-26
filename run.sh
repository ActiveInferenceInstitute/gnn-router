#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
python_bin="${PYTHON:-python3}"
"$python_bin" -c 'import sys; ok = (3, 14) <= sys.version_info < (3, 16); sys.exit(0 if ok else "select Python 3.14 or 3.15 through PYTHON")'
"$python_bin" -m unittest discover -s tests -v
"$python_bin" -m gnn_router validate examples/thermometers.json
"$python_bin" -m gnn_router route examples/thermometers.json < examples/thermometer-messages.json
