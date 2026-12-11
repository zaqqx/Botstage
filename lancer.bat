@echo off
REM Double-clique sur ce fichier pour lancer BotStage (Windows)
cd /d "%~dp0"
if not exist .venv (
  echo Premiere installation, patiente quelques secondes...
  python -m venv .venv || (echo Python 3 est requis : https://www.python.org/downloads/ & pause & exit /b 1)
  .venv\Scripts\python -m pip install -q -r requirements.txt
)
.venv\Scripts\python -m botstage
pause
