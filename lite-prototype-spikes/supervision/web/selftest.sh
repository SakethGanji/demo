#!/bin/sh
# Self-test on SEEN samples only. usage: ./selftest.sh [store]
S=${1:-/tmp/lite-selftest}; W=/home/user/eval/web; L="node $(dirname $0)/cli.js"; export LITE_WAKARU_COMMAND=${LITE_WAKARU_COMMAND:-$W/wakaru/node_modules/@wakaru/cli-linux-x64/wakaru}
for t in app/dist-wp-nomap app/dist-wp-map app/site-small-nomap app/site-small app/app.asar; do
  for c in identify endpoints secrets rules constants libs routes sourcemap; do
    $L $c $W/$t --store $S | node -e "let s='';process.stdin.on('data',d=>s+=d).on('end',()=>{try{const d=JSON.parse(s);console.log('$t','$c',d.summary.slice(0,150),'|',s.length,'B')}catch(e){console.log('$t','$c','ERR',s.slice(0,100))}})"
  done
done
$L electron $W/app/app.asar --store $S | node -e "let s='';process.stdin.on('data',d=>s+=d).on('end',()=>console.log(JSON.parse(s).summary))"
$L har $W/app/site-small --har $W/flow.har --store $S | node -e "let s='';process.stdin.on('data',d=>s+=d).on('end',()=>console.log('har flow.har vs site-small:',JSON.parse(s).summary))"
$L har $W/app/dist-wp-nomap --har $W/flow2.har --store $S | node -e "let s='';process.stdin.on('data',d=>s+=d).on('end',()=>console.log('har flow2.har vs wp-nomap:',JSON.parse(s).summary))"
