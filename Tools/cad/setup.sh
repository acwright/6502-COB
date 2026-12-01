#!/bin/zsh
# Makes the Python that reads and writes 3D models (build123d) in Tools/work/venv, which git ignores.
# make.py runs in it to make files (every STL, the tops from the boards' STEP models, their mock-ups and drawings, the
# keycap sheets); make.py --check doesn't need it. Python 3.10 or newer.
set -e
T=${0:A:h:h}
PY=${PYTHON:-$(command -v python3.12 || command -v python3.11 || command -v python3.10)}
[[ -n $PY ]] || { echo 'setup.sh needs Python 3.10 or newer (Homebrew: brew install python@3.12)'; exit 1 }
$PY -m venv $T/work/venv
$T/work/venv/bin/pip install -q --upgrade pip
$T/work/venv/bin/pip install -q 'build123d==0.13.0' 'shapely==2.2.0' 'brotli==1.2.0'   # brotli: the keycap sheets' WOFF2 font
$T/work/venv/bin/python -c 'import build123d; print("build123d", build123d.__version__)'
