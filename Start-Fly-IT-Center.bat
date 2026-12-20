@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto usepython
py -3.12 --version >nul 2>nul
if errorlevel 1 goto usepy
py -3.12 run_local.py
goto done
:usepy
py -3 run_local.py
goto done
:usepython
python run_local.py
:done
pause
