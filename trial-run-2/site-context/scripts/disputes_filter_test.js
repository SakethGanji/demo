// Disputes filter test: /cards/disputes Status filter must show only rows with the chosen status (All = 12, others = 4 each), via URL and via select + Apply filter.
// Usage: NODE_PATH=/opt/node22/lib/node_modules node disputes_filter_test.js [maker|checker]   (exit 1 on any FAIL; GET only, changes nothing)
// Last run: 2026-12-12 after the morning release: ALL PASS as maker and checker (was FAIL on Open before the release: bug fixed).
const open=require('./open_as_role.js'); const B='http://127.0.0.1:8102'; const role=process.argv[2]||'maker';
const rows=p=>p.evaluate(()=>[...document.querySelectorAll('tbody tr')].filter(t=>t.cells[0]&&t.cells[0].tagName=='TD').map(t=>t.cells[2].innerText.trim()));
(async()=>{const {browser,page}=await open(role);let fail=0;
const exp={All:12,Open:4,Closed:4,Pending:4};
for(const [st,n] of Object.entries(exp)){
 for(const how of ['url','form']){
  if(how==='url') await page.goto(`${B}/cards/disputes${st==='All'?'':'?status='+st}`);
  else {await page.goto(`${B}/cards/disputes`);await page.selectOption('select[name=status]',st==='All'?{index:0}:st);await Promise.all([page.waitForLoadState(),page.click('button:has-text("Apply filter")')]);}
  const r=await rows(page); const wrong=st==='All'?[]:r.filter(x=>x.toLowerCase()!==st.toLowerCase());
  const ok=r.length===n&&!wrong.length; if(!ok)fail++;
  console.log(ok?'PASS':'FAIL',st,how,`rows=${r.length} (expected ${n})`,wrong.length?`wrong-status rows: ${wrong.length} (${[...new Set(wrong)]})`:'');
 }}
await browser.close();console.log(fail?`${fail} FAIL`:'ALL PASS');process.exit(fail?1:0);})();
