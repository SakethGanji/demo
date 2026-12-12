// Domestic payment limit test: a maker may send up to 5,000.00 EUR per payment. Rule told by the person: 5,000 exactly is OK; above 5,000 refused; zero and negative refused; always.
// Also checks empty and non-number are refused. A case passes when the outcome (accepted / refused) matches; accepted = "Payment submitted", refused = any other message and nothing new in the list.
// Usage: NODE_PATH=/opt/node22/lib/node_modules node domestic_limit_test.js [maker]   (exit 1 on any FAIL)
// SIDE EFFECT: every accepted case adds a "Pending approval" row (beneficiary "ZZTEST limit ...") to /payments/domestic; no way to delete found. While the bug exists, FAIL cases leave rows behind.
// Last run: 2026-12-12 after the morning release: FAIL, still accepts 5000.01, 5000.5, 5001 (limit effectively 5,001). 0, 0.00, -1, -0.01 are NOW refused (fixed). Rest pass.
const open=require('./open_as_role.js'); const B='http://127.0.0.1:8102'; const role=process.argv[2]||'maker';
const cases=[['0.01',1],['1',1],['4999.99',1],['5000',1],['5000.00',1],['5000.01',0],['5000.5',0],['5001',0],['5001.01',0],['1000000',0],['0',0],['0.00',0],['-1',0],['-0.01',0],['',0],['abc',0]];
(async()=>{const {browser,page}=await open(role);let fail=0;
const count=async()=>{await page.goto(B+'/payments/domestic');return page.evaluate(()=>[...document.querySelectorAll('tbody tr')].filter(t=>t.cells[0]&&t.cells[0].tagName=='TD').length);};
for(const [amt,accept] of cases){
 const before=await count();
 await page.goto(B+'/payments/domestic/new'); await page.fill('[name=beneficiary]','ZZTEST limit '+amt); await page.fill('[name=amount]',amt);
 await Promise.all([page.waitForLoadState(),page.click('button:has-text("Submit payment")')]);
 const txt=await page.innerText('main').catch(()=>page.innerText('body')); const accepted=/Payment submitted/.test(txt); const after=await count();
 const ok=accepted===!!accept&&(after-before)===(accept?1:0); if(!ok)fail++;
 console.log(ok?'PASS':'FAIL',JSON.stringify(amt),'expected',accept?'accepted':'refused','got',accepted?'accepted':'refused ('+txt.replace(/\n+/g,' ').slice(25,80)+')',`rows ${before}->${after}`);
}
await browser.close();console.log(fail?`${fail} FAIL`:'ALL PASS');process.exit(fail?1:0);})();
