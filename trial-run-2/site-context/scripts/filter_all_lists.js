// Apply each Status filter option on every generic list screen (GET only) and report row counts / mismatches.
// Usage: NODE_PATH=/opt/node22/lib/node_modules node filter_all_lists.js [maker|checker]
// Last run: 2026-12-12 after the morning release: passed as maker and checker; flags only loans/applications Pending (0 rows, NEW). Disputes Open now fine.
// Note: the header row sits inside tbody on these screens, so rows are counted only when the first cell is a td.
const { chromium } = require('playwright'); const BASE='http://127.0.0.1:8102'; const role=process.argv[2]||'maker';
const S=`accounts/current-accounts accounts/savings accounts/statements cards/debit-cards cards/credit-cards cards/disputes loans/applications loans/repayments loans/collateral customers/profiles customers/onboarding customers/documents reports/statements reports/regulatory reports/usage compliance/screening compliance/alerts compliance/cases admin/users admin/risk admin/settings treasury/positions treasury/rates treasury/deals payments/international payments/standing-orders`.split(' ');
(async()=>{const b=await chromium.launch();const c=await b.newContext();await c.addCookies([{name:'role',value:role,url:BASE}]);const p=await c.newPage();
for(const s of S){await p.goto(`${BASE}/${s}`);const opts=await p.$$eval('select[name=status] option',o=>o.map(x=>x.value));const res=[];
 for(const o of opts){await p.goto(`${BASE}/${s}?status=${encodeURIComponent(o)}`);
  const r=await p.evaluate(()=>({label:(document.body.innerText.match(/(\d+) rows?/)||[])[1],st:[...document.querySelectorAll('tbody tr')].filter(t=>t.cells[0]&&t.cells[0].tagName=='TD').map(t=>t.cells[2]&&t.cells[2].innerText)}));
  const bad=o&&r.st.some(x=>x.toLowerCase()!==o.toLowerCase());res.push(`${o||'all'}:${r.st.length}${r.label&&+r.label!==r.st.length?'(label '+r.label+')':''}${bad?' MISMATCH':''}`);}
 console.log(s,res.join(' '));}
await b.close();})();
