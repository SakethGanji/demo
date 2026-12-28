#!/bin/ksh
# End-of-day batch for the fake core system
set -e
set -o pipefail
BASE_DIR=${BASE_DIR:-/opt/bank/eod}
DB_HOST="dbprod01.bank.example.com"
DB_PORT=1521
DB_PASSWORD="demo-not-a-real-secret"
export REPORT_URL=https://reports.bank.example.com:8443/api/v1/upload
RUN_DATE=${1:-$(date +%Y%m%d)}
LOG=$BASE_DIR/logs/eod_$RUN_DATE.log
trap 'rm -f $BASE_DIR/tmp/eod.lock' EXIT
if [ -f $BASE_DIR/tmp/eod.lock ]; then
  echo "already running" >&2
  exit 3
fi
touch $BASE_DIR/tmp/eod.lock
while getopts "d:v" opt; do :; done
sqlplus -s batch/demopass@$DB_HOST:$DB_PORT/BANKDB @$BASE_DIR/sql/post_interest.sql >> $LOG 2>&1
./load_gl.sh $RUN_DATE || exit 4
cp $BASE_DIR/out/gl.dat /data/archive/gl_$RUN_DATE.dat
cat <<EOT > /dev/null
this heredoc mentions ssh somehost and should be ignored
EOT
scp $BASE_DIR/out/gl.dat ops@sftp01.bank.example.com:/inbox/
curl -s -X POST $REPORT_URL -F file=@$BASE_DIR/out/gl.dat
sleep 5
if [ $? -ne 0 ]; then exit 2; fi
exit 0
