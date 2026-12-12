// Extra probes after a release (new 2026-12-12, t3): loans/applications Pending via form+URL, domestic limit edge inputs (decimals, spaces, huge, thousands separator),
// approvals queue as checker (shows submitted ZZTEST rows?), maker view of approvals, New-entry save on a generic screen (does the list change?), console errors on visited pages.
// Usage: NODE_PATH=/opt/node22/lib/node_modules node release_extra_probes.js   (prints findings; no exit code)
// SIDE EFFECT: accepted domestic cases leave "ZZTEST extra ..." rows; one New entry "ZZTEST-new-entry" on accounts/savings.
// Last run: 2026-12-12 (first run, after the morning release): see screen_payments_domestic_limit and screen_generic_list_new_settings.
const open=require('./open_as_role.js'); const B='http://127.0.0.1:8102';
const rows=p=>p.evaluate(()=>[...document.querySelectorAll('tbody tr')].filter(t=>t.cells[0]&&t.cells[0].tagName=='TD').map(t=>[...t.cells].map(c=>c.innerText.trim())));
(async()=>{
 const m=await open('maker'); const p=m.page; const errs=[]; p.on('console',x=>x.type()==='error'&&errs.push(x.text()));
 // 1 loans pending
 await p.goto(B+'/loans/applications'); await p.selectOption('select[name=status]','Pending'); await Promise.all([p.waitForLoadState(),p.click('button:has-text("Apply filter")')]);
 console.log('loans/applications Pending via form rows=',(await rows(p)).length,'url',p.url());
 // 2 domestic edge inputs
 const cnt=async()=>{await p.goto(B+'/payments/domestic');return (await rows(p)).length};
 for(const a of ['5000.001','4999.999',' 5000 ','1e3','5,000','99999999999','5000.00','0.001','+100']){
  const b=await cnt(); await p.goto(B+'/payments/domestic/new'); await p.fill('[name=beneficiary]','ZZTEST extra '+a.trim()); await p.fill('[name=amount]',a);
  await Promise.all([p.waitForLoadState(),p.click('button:has-text("Submit payment")')]);
  const t=(await p.innerText('main').catch(()=>p.innerText('body'))).replace(/\n+/g,' ').slice(0,90); const af=await cnt();
  console.log('domestic',JSON.stringify(a),'->',t,'rows',b,'->',af);
 }
 // empty beneficiary
 await p.goto(B+'/payments/domestic/new'); await p.fill('[name=amount]','10'); await Promise.all([p.waitForLoadState(),p.click('button:has-text("Submit payment")')]);
 console.log('domestic empty beneficiary, amount 10 ->',(await p.innerText('main')).replace(/\n+/g,' ').slice(0,100));
 console.log('maker approvals ->',(await (async()=>{await p.goto(B+'/payments/approvals');return p.innerText('main')})()).replace(/\n+/g,' '));
 // 3 new entry
 const before=(await (async()=>{await p.goto(B+'/accounts/savings');return rows(p)})()).length;
 await p.goto(B+'/accounts/savings/new'); await p.fill('[name=name]','ZZTEST-new-entry'); await Promise.all([p.waitForLoadState(),p.click('button:has-text("Save")')]);
 console.log('new entry msg ->',(await p.innerText('main')).replace(/\n+/g,' ').slice(0,80)); await p.goto(B+'/accounts/savings'); const af=await rows(p);
 console.log('accounts/savings rows',before,'->',af.length,'contains ZZTEST:',JSON.stringify(af).includes('ZZTEST'));
 console.log('console errors (maker, excluding 404s):',errs.filter(e=>!/404/.test(e)));
 await m.browser.close();
 // 4 checker approvals
 const c=await open('checker'); await c.page.goto(B+'/payments/approvals'); const r=await rows(c.page);
 console.log('checker approvals rows',r.length,JSON.stringify(r.slice(0,3)),'buttons:',await c.page.$$eval('main button, main a',e=>e.map(x=>x.innerText.trim())));
 await c.browser.close();
})();
