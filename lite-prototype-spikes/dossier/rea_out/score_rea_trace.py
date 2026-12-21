import json, collections, sys
def load(p):
    d=json.load(open(p)); return json.loads(d['content'][0]['text'])['normalized_result']
def graph(n):
    ops={x['id']:x for x in n['nodes']}
    adj=collections.defaultdict(list)
    for e in n['edges']: adj[e['source']].append((e['target'],e['kind']))
    return ops,adj
def seeds_const(ops, hexv):
    return [i for i,x in ops.items() if x['kind']=='operation' and any(inp.get('constant_hex') and int(inp['constant_hex'],16)==int(hexv,16) for inp in x['operation']['inputs'])]
def seeds_param(ops, proc, k):
    i=f'{proc}/parameter:{k}'; return [i] if i in ops else []
def seeds_addr(ops, addr):
    return [i for i,x in ops.items() if x['kind']=='operation' and any(inp.get('constant_hex') and int(inp['constant_hex'],16)==int(addr,16) or inp.get('location')==addr for inp in x['operation']['inputs'])]
def reach(ops, adj, seeds):
    seen=set(seeds); st=list(seeds)
    while st:
        u=st.pop()
        for v,k in adj.get(u,()):
            if v not in seen: seen.add(v); st.append(v)
    return seen
def summarize(ops, seen):
    out=collections.Counter(); calls=set(); procs=set()
    for i in seen:
        x=ops.get(i)
        if not x or x['kind']!='operation': continue
        o=x['operation']; out[(x['procedure'],o['opcode'])]+=1; procs.add(x['procedure'])
        if o['opcode']=='CALL': calls.add(o['inputs'][0]['location'])
    return out,calls,procs
if __name__=='__main__':
    q=sys.argv
