"""Score Lite native_trace (e10.json) and REA trace_native_values graphs against hand-derived checkpoints (from the C sources)."""
import json, sys
sys.path.insert(0,'.')
from score_rea_trace import *
L=json.load(open('/tmp/claude-0/s/344089438544/scratchpad/x/e10.json'))
def has(items, fn=None, kind=None, op=None, note=None):
    return any((fn is None or s['fn']==fn) and (kind is None or s['kind']==kind) and (op is None or op in s['op']) and (note is None or note in s.get('note','')) for s in items)
LC={ 'Q1':[('INT_ADD 0x12c in monthly_interest',lambda i:has(i,'monthly_interest','derive','INT_ADD')),('call round_half_even_div arg0',lambda i:has(i,None,'call_arg',None,'round_half_even_div arg0')),
          ('INT_SDIV in round_half_even_div',lambda i:has(i,'round_half_even_div','derive','INT_SDIV')),('return of monthly_interest',lambda i:has(i,'monthly_interest','return')),('printf arg in main',lambda i:has(i,'main','call_arg',None,'printf'))],
     'Q2':[('call lookup_rate_bp arg0',lambda i:has(i,None,'call_arg',None,'lookup_rate_bp arg0')),('bounds branch in lookup_rate_bp',lambda i:has(i,'lookup_rate_bp','branch')),('call round_half_even_div arg0',lambda i:has(i,None,'call_arg',None,'round_half_even_div arg0')),('return of monthly_interest',lambda i:has(i,'monthly_interest','return'))],
     'Q3':[('table LOAD in lookup_rate_bp',lambda i:has(i,'lookup_rate_bp','load')),('compare branch in lookup_rate_bp',lambda i:has(i,'lookup_rate_bp','branch')),('return of lookup_rate_bp',lambda i:has(i,'lookup_rate_bp','return')),('rate reaches monthly_interest',lambda i:has(i,'monthly_interest','returned_to_caller')),('rate into round_half_even_div arg0',lambda i:has(i,None,'call_arg',None,'round_half_even_div arg0'))],
     'Q4':[('INT_MULT 0x1000193 in mix',lambda i:has(i,'mix','derive','INT_MULT')),('return of mix',lambda i:has(i,'mix','return')),('compare with 0x6799eb4f in check_license',lambda i:has(i,'check_license','derive','0x6799eb4f'))],
     'Q5':[('INT_MULT in txn_fee',lambda i:has(i,'txn_fee','derive','INT_MULT')),('cap compare 0x627 in txn_fee',lambda i:has(i,'txn_fee','branch')),('return of txn_fee',lambda i:has(i,'txn_fee','return')),('total ceiling compare 0xfa0 in main',lambda i:has(i,'main','derive','0xfa0')),('printf arg in main',lambda i:has(i,'main','call_arg',None,'printf'))]}
res={}
for q,cps in LC.items():
    res[q]={'lite':[(n,f(L[q])) for n,f in cps]}
# REA
def rea(path, seeds, checks):
    n=load(path); ops,adj=graph(n); sd=seeds(ops); seen=reach(ops,adj,sd); out,calls,procs=summarize(ops,seen)
    return {'seeds':len(sd),'checks':[(nm,f(out,calls,procs)) for nm,f in checks],'nodes_total':n['total_nodes'],'edges_total':n['total_edges'],'reached':len(seen)}
M='out_loan_trace/trace_monthly_O0.json'; Lk='out_loan_trace/trace_lookup_O0.json'
res['Q1']['rea']=rea(M,lambda o:seeds_const(o,'12c'),[('INT_ADD 0x12c in monthly_interest',lambda o,c,p:True),('call round_half_even_div arg0',lambda o,c,p:'0x10121f' in c),('INT_SDIV in round_half_even_div',lambda o,c,p:o[('0x10121f','INT_SDIV')]>0),('return of monthly_interest',lambda o,c,p:o[('0x101283','RETURN')]>0),('printf arg in main',lambda o,c,p:False)])
res['Q2']['rea']=rea(M,lambda o:seeds_param(o,'0x101283',0),[('call lookup_rate_bp arg0',lambda o,c,p:'0x101189' in c),('bounds branch in lookup_rate_bp',lambda o,c,p:o[('0x101189','CBRANCH')]>0),('call round_half_even_div arg0',lambda o,c,p:'0x10121f' in c),('return of monthly_interest',lambda o,c,p:o[('0x101283','RETURN')]>0)])
res['Q3']['rea']=rea(M,lambda o:[i for i,x in o.items() if x['kind']=='operation' and x['procedure']=='0x101189' and x['operation']['opcode']=='PTRSUB'],[('table LOAD in lookup_rate_bp',lambda o,c,p:o[('0x101189','LOAD')]>0),('compare branch in lookup_rate_bp',lambda o,c,p:o[('0x101189','CBRANCH')]>0),('return of lookup_rate_bp',lambda o,c,p:o[('0x101189','RETURN')]>0),('rate reaches monthly_interest',lambda o,c,p:'0x101283' in p),('rate into round_half_even_div arg0',lambda o,c,p:'0x10121f' in c)])
T='out_lic/trace_check.json'
res['Q4']['rea']=rea(T,lambda o:seeds_const(o,'1000193'),[('INT_MULT 0x1000193 in mix',lambda o,c,p:True),('return of mix',lambda o,c,p:any(k[1]=='RETURN' for k in o if k[0]!='0x1011da' and o[k]>0)),('compare with 0x6799eb4f in check_license',lambda o,c,p:o[('0x1011da','INT_EQUAL')]>0 or o[('0x1011da','INT_NOTEQUAL')]>0)])
res['Q5']['rea']=rea('out_lic/trace_txn.json',lambda o:seeds_const(o,'2d'),[('INT_MULT in txn_fee',lambda o,c,p:True),('cap compare 0x627 in txn_fee',lambda o,c,p:any(k[1] in('CBRANCH',) and o[k]>0 for k in o)),('return of txn_fee',lambda o,c,p:any(k[1]=='RETURN' for k in o)),('total ceiling compare 0xfa0 in main',lambda o,c,p:False),('printf arg in main',lambda o,c,p:False)])
for q,r in res.items():
    l=r['lite']; e=r['rea']['checks'] if 'rea' in r else []
    print(q,'LITE',sum(v for _,v in l),'/',len(l),[n for n,v in l if not v],'| REA',sum(v for _,v in e),'/',len(e),[n for n,v in e if not v],'seeds',r['rea']['seeds'],'reached',r['rea']['reached'],'of',r['rea']['nodes_total'])
json.dump(res,open('trace_scores.json','w'),indent=1,default=str)
