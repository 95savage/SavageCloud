@echo off
cd /d "%~dp0"
if exist "%LOCALAPPDATA%\SavageCloud\.savagecloud-install" (
  py -3.14 -B "%~dp0register.py" --remove --root "%LOCALAPPDATA%\SavageCloud"
  echo Remove the SavageCloud extensions from all browsers, then delete the installed folder if desired.
  echo Installed folder: "%LOCALAPPDATA%\SavageCloud"
) else (
  py -3.14 -B "%~dp0register.py" --remove
)
pause
