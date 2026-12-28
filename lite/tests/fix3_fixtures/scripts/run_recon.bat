@echo off
rem run_recon.bat - nightly reconciliation wrapper (called by Autosys job MCS_RECON)
rem usage: run_recon.bat <settlefile> <ackfile>
setlocal
set MCS_HOME=D:\MCS
if "%~2"=="" goto usage

where perl >nul 2>nul
if %ERRORLEVEL% NEQ 0 goto pwsh

perl "%MCS_HOME%\bin\mc_recon.pl" --settle "%~1" --ack "%~2" >> "%MCS_HOME%\logs\recon.log" 2>&1
set RC=%ERRORLEVEL%
if %RC% EQU 0 goto done
if %RC% EQU 1 goto done
if %RC% EQU 25 goto warn
echo recon failed rc=%RC%
exit /b %RC%

:pwsh
powershell -NoProfile -ExecutionPolicy Bypass -File "%MCS_HOME%\bin\Invoke-McsRecon.ps1" -Settle "%~1" -Ack "%~2" >> "%MCS_HOME%\logs\recon.log" 2>&1
set RC=%ERRORLEVEL%
if %RC% EQU 0 goto done
exit /b 20

:warn
echo recon aggregate warning
exit /b 0

:usage
echo usage: run_recon.bat settlefile ackfile
exit /b 9

:done
exit /b 0
