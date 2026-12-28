#!/bin/bash
. /opt/harbor/etc/batch.env
sqlcmd -S "$HBR_SQL_HOST" -d "$HBR_SQL_DB" -U "$HBR_SQL_USER" -P "$HBR_SQL_PW" -b -Q "EXEC dbo.sp_run_eod_interest '$(date +%Y-%m-%d)'" || exit 50
