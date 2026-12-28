#!/bin/bash
# usage: wait_for_file.sh <path-pattern> <timeout-minutes>
PAT="$1"; LIMIT="${2:-90}"; n=0
while [ $n -lt $LIMIT ]; do
  if ls $PAT >/dev/null 2>&1; then
    # file must be stable for 60s
    s1=$(stat -c %s $PAT); sleep 60; s2=$(stat -c %s $PAT)
    [ "$s1" = "$s2" ] && exit 0
  fi
  sleep 60; n=$((n+1))
done
echo "HBR012 timeout waiting for $PAT" >&2
exit 12
