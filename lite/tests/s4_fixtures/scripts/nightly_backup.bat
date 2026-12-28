@echo off
setlocal
rem nightly backup (fake)
set BACKUPDIR=D:\Backups\Core
set DBHOST=dbwin01.bank.example.com
set RETRIES=3
if not exist %BACKUPDIR% mkdir %BACKUPDIR%
sqlcmd -S %DBHOST%,1433 -i D:\sql\backup.sql -o %BACKUPDIR%\backup.log
if errorlevel 1 goto :fail
copy %BACKUPDIR%\core.bak \\fileserver01\share\core.bak
call D:\scripts\notify.bat %1 done
exit /b 0
:fail
echo backup failed >> %BACKUPDIR%\err.log
exit /b 8
