# Failed (RJT+FLD) per booking day, tests excluded, with Friday comparison and batch-1 split. Run from a runs/<x>/ folder (db path relative). Last passed 2026-12-12.
import sqlite3,pandas as pd
c=sqlite3.connect('file:../../data/hard_bank.db?mode=ro',uri=True)
q=lambda s:pd.read_sql(s,c)
print(q("select tst_ind,count(*) n,min(bk_dt),max(bk_dt) from opx_instr group by 1"))
print(q("select sts_cd,count(*) from opx_instr group by 1"))
print(q("select typeof(bk_dt),length(bk_dt),count(*) from opx_instr group by 1,2"))
d=q("""select bk_dt, strftime('%w',bk_dt) dow, count(*) n,
 sum(sts_cd='RJT') rjt, sum(sts_cd='FLD') fld, sum(sts_cd in('RJT','FLD')) failed,
 round(100.0*sum(sts_cd in('RJT','FLD'))/count(*),1) pct,
 sum(sts_cd in('RJT','FLD') and btch_id=1) b1
 from opx_instr where tst_ind<>'Y' or tst_ind is null group by bk_dt order by bk_dt""")
print(d.to_string())
d['ex']=100*(d.failed-d.b1)/(d.n-d.b1)
f=d[d.dow=='5']
print(f[['bk_dt','n','failed','pct','ex']])
