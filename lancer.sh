#!/usr/bin/env sh
# Lance BotStage (macOS / Linux) : ./lancer.sh
cd "$(dirname "$0")" || exit 1
if [ ! -d .venv ]; then
  echo "Première installation, patiente quelques secondes..."
  python3 -m venv .venv || { echo "Python 3 est requis : https://www.python.org/downloads/"; exit 1; }
  .venv/bin/python -m pip install -q -r requirements.txt
fi
exec .venv/bin/python -m botstage "$@"
