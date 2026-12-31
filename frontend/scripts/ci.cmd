@echo off
rem Runs frontend tests, type check and (with "build") the production build.
rem Logs: frontend\.logs\vitest.log, tsc.log, build.log (each ends with EXIT_CODE n)
cd /d "%~dp0.."
if not exist .logs mkdir .logs
call npm.cmd test > .logs\vitest.log 2>&1
>> .logs\vitest.log echo EXIT_CODE %ERRORLEVEL%
call npm.cmd run typecheck > .logs\tsc.log 2>&1
>> .logs\tsc.log echo EXIT_CODE %ERRORLEVEL%
if not "%1"=="build" goto :eof
call npm.cmd run build > .logs\build.log 2>&1
>> .logs\build.log echo EXIT_CODE %ERRORLEVEL%
