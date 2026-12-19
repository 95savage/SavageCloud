@echo off
cd /d "%~dp0"
py -3.14 -B install.py
if errorlevel 1 echo Setup failed. Review the error above.
pause
