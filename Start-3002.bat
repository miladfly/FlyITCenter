@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto python
py -3 run_local.py --port 3002
goto done
:python
python run_local.py --port 3002
:done
pause
