#!/bin/bash
. /opt/harbor/etc/batch.env
D=$(date +%Y%m%d)
F=$HBR_DATA/outbound/accounts_$D.csv
[ -f "$F" ] || { echo "HBR030 missing $F" >&2; exit 30; }
cat > /tmp/xfer_put_$$.b <<EOB
cd /Harbor/Inbound
put $F
put $F.sha256
EOB
for try in 1 2 3; do
  sftp -P "$HBR_XFER_PORT" -b /tmp/xfer_put_$$.b "$HBR_XFER_USER@$HBR_XFER_HOST" && { rm -f /tmp/xfer_put_$$.b; exit 0; }
  sleep 120
done
echo "HBR031 sftp failed after 3 tries" >&2
exit 31
