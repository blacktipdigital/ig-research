@echo off
rem IG Research - double-click this file to start the app on Windows.
title IG Research
cd /d "%~dp0"

rem Find Python 3 (the "py" launcher first, then "python").
set "PY="
py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY (
  python --version >nul 2>nul && set "PY=python"
)
if not defined PY goto nopython

if not exist ".venv\Scripts\python.exe" (
  echo.
  echo  First-time setup. This takes a few minutes, only once.
  echo.
  %PY% -m venv .venv || goto setupfail
)

rem Install or update the parts the app needs when requirements.txt changes.
fc /b requirements.txt .venv\req.txt >nul 2>nul
if errorlevel 1 (
  echo  Installing the parts the app needs...
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q --upgrade pip
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto setupfail
  copy /y requirements.txt .venv\req.txt >nul
)

echo.
echo  IG Research is starting. Your browser will open in a moment.
echo  Keep this window open while you use the app. Close it to stop the app.
echo.
".venv\Scripts\python.exe" igr.py serve
echo.
pause
exit /b

:nopython
echo.
echo  Python is not installed yet.
echo  1. A web page will open. Click the big yellow "Download Python" button and run the installer.
echo  2. IMPORTANT: on the first screen, tick "Add python.exe to PATH".
echo  3. When it finishes, double-click this start file again.
echo.
start "" "https://www.python.org/downloads/"
pause
exit /b 1

:setupfail
echo.
echo  Setup did not finish. Check your internet connection and double-click this file again.
echo  If it keeps failing, delete the hidden ".venv" folder in this folder and try once more.
echo.
pause
exit /b 1
