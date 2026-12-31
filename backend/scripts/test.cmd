@echo off
rem Runs the backend test suite; output goes to backend\.logs\pytest.log
cd /d "%~dp0.."
if not exist .logs mkdir .logs
.venv\Scripts\python.exe -m pytest %* > .logs\pytest.log 2>&1
>> .logs\pytest.log echo EXIT_CODE %ERRORLEVEL%
