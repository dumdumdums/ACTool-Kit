@echo off
rem Start AC Toolkit on Windows. Double-click it: the program opens with no console window in front.
rem To see errors in a console instead, run "python app.py" from a terminal in this folder.
rem If Python is not on PATH, install it from python.org and tick "Add to PATH".
cd /d "%~dp0"
where pythonw >nul 2>&1
if errorlevel 1 goto console
start "" pythonw app.py %*
exit /b 0
:console
python app.py %*
if errorlevel 1 (
  echo.
  echo AC Toolkit exited with an error. If it says PySide6 is missing, run:
  echo     pip install -r requirements.txt
  pause
)
