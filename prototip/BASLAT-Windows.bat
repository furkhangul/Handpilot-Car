@echo off
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 goto python
where py >nul 2>nul
if %errorlevel%==0 goto py
echo Python 3 bulunamadi. Once Python 3 kurun ve README.md dosyasini okuyun.
pause
exit /b 1
:python
python simulation_server.py --open
goto end
:py
py -3 simulation_server.py --open
:end
if errorlevel 1 pause
