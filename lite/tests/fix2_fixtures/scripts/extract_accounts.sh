#!/bin/bash
. /opt/harbor/etc/batch.env
D=$(date +%Y%m%d)
OUT=$HBR_DATA/outbound/accounts_$D.csv
sqlcmd -S "$HBR_SQL_HOST" -d "$HBR_SQL_DB" -U "$HBR_SQL_USER" -P "$HBR_SQL_PW" -b -h -1 -W -s "," \
  -Q "SET NOCOUNT ON; SELECT ACCT_ID, ACCT_TYPE, STATUS, BALANCE_CENTS, ACCRUED_MICRO FROM dbo.ACCOUNT WHERE STATUS <> 'X' ORDER BY ACCT_ID" \
  -o "$OUT.tmp" || { echo "HBR020 extract failed" >&2; exit 20; }
ROWS=$(wc -l < "$OUT.tmp")
if [ "$ROWS" -lt 1000 ] && [ "$HBR_ENV" = "PROD" ]; then echo "HBR021 suspiciously small extract ($ROWS)" >&2; exit 21; fi
mv "$OUT.tmp" "$OUT"
sha256sum "$OUT" | cut -d' ' -f1 > "$OUT.sha256"
echo "extract $ROWS rows"
