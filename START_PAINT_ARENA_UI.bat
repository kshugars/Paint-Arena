@echo off
setlocal
cd /d "%~dp0source"
echo.
echo Starting Paint Arena Graphical Playtest...
echo Keep this window open while playing.
echo.

REM Prefer the Windows Python launcher, then fall back to python on PATH.
where py >nul 2>&1
if not errorlevel 1 (
    py -3 --version >nul 2>&1
    if not errorlevel 1 (
        py -3 paint_arena_web_ui_v1.py
        goto :finished
    )
)

where python >nul 2>&1
if not errorlevel 1 (
    python --version
    python paint_arena_web_ui_v1.py
    goto :finished
)

echo ERROR: Python 3 was not found.
echo Install Python 3.10 or newer from https://www.python.org/downloads/
echo During installation, enable "Add Python to PATH".
:finished
echo.
echo Paint Arena has stopped. If an error appeared above, copy it and send it to ChatGPT.
pause
