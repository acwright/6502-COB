#!/bin/zsh
# Builds Tools/work/venv (which git ignores) from Tools/forge/requirements.txt, afresh, so every repository's venv has
# the same packages at the same versions. The tools that read and write 3D models (build123d) and render the drawings
# and keycap sheets run in it; forge status, list, explain and the checks don't need it. Python 3.10–3.12.
set -e
T=${0:A:h:h}
PY=${PYTHON:-$(command -v python3.12 || command -v python3.11 || command -v python3.10)}
[[ -n $PY ]] || { echo 'setup.sh needs Python 3.10 or newer (Homebrew: brew install python@3.12)'; exit 1 }
rm -rf $T/work/venv
$PY -m venv $T/work/venv
$T/work/venv/bin/pip install -q --upgrade pip
$T/work/venv/bin/pip install -q --no-deps -r $T/forge/requirements.txt
$T/work/venv/bin/pip check
$T/work/venv/bin/python -c 'import build123d, shapely, brotli, fontTools, PIL; print("venv ready: build123d", build123d.__version__)'
