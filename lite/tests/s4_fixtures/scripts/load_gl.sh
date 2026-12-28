#!/bin/sh
FILE=${1:?date required}
sh /opt/bank/eod/cleanup.sh
bcp GL.dbo.Staging in $FILE -S sqlhost02:1433 -U loader
exit $?
