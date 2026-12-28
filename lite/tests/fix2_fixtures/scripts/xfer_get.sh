#!/bin/bash
. /opt/harbor/etc/batch.env
D=$(date +%Y%m%d)
mkdir -p $HBR_DATA/inbound
cat > /tmp/xfer_get_$$.b <<EOB
cd /Harbor/Outbound
get postings_$D.csv $HBR_DATA/inbound/
get postings_$D.csv.ok $HBR_DATA/inbound/
EOB
sftp -P "$HBR_XFER_PORT" -b /tmp/xfer_get_$$.b "$HBR_XFER_USER@$HBR_XFER_HOST" || exit 32
rm -f /tmp/xfer_get_$$.b
