@echo off
setlocal
set EODDIR=D:\Harbor\EOD
set LOGDIR=D:\Harbor\Logs
if not exist %LOGDIR% mkdir %LOGDIR%
for /f %%d in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd"') do set STAMP=%%d
if not exist D:\Harbor\Inbound\accounts_%STAMP%.csv (
  echo HEOD003 no input for %STAMP% >> %LOGDIR%\eod_%STAMP%.log
  exit /b 3
)
%EODDIR%\HarborEod.exe --auto >> %LOGDIR%\eod_%STAMP%.log 2>&1
set RC=%ERRORLEVEL%
if %RC% GEQ 8 (
  echo HEOD008 too many rejects rc=%RC% >> %LOGDIR%\eod_%STAMP%.log
  exit /b %RC%
)
if not exist D:\Harbor\Outbound\postings_%STAMP%.csv.ok exit /b 4
exit /b 0
