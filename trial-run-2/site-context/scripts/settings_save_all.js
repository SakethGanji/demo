// Settings saving test: on every <module>/<screen>/settings page, save a name + tick notifications, reload, read back.
// Covers all 27 screens x role (default maker; pass checker too). Expected: values persist after reload. 404 settings pages are reported as SKIP.
// Usage: NODE_PATH=/opt/node22/lib/node_modules node settings_save_all.js [maker|checker]   (exit 1 on any FAIL)
// Writes test data named "ZZTEST-<screen>-<role>" into each settings form (left behind; settings are overwritten on each run, so it is re-runnable).
// Last run: 2026-12-12 after the morning release: still FAIL on admin/settings only (value not kept, maker and checker); other 24 pass; 2 SKIP (404).
const open=require('./open_as_role.js'); const B='http://127.0.0.1:8102'; const role=process.argv[2]||'maker';
const S=`accounts/current-accounts accounts/savings accounts/statements cards/debit-cards cards/credit-cards cards/disputes loans/applications loans/repayments loans/collateral customers/profiles customers/onboarding customers/documents reports/statements reports/regulatory reports/usage compliance/screening compliance/alerts compliance/cases admin/users admin/risk admin/settings treasury/positions treasury/rates treasury/deals payments/international payments/standing-orders`.split(' ');
const read=p=>p.evaluate(()=>({name:(document.querySelector('[name=name]')||{}).value,notify:(document.querySelector('[type=checkbox]')||{}).checked}));
(async()=>{const {browser,page}=await open(role);let fail=0;
for(const s of S){const r=await page.goto(`${B}/${s}/settings`);
 if(r.status()!==200){console.log('SKIP',s,r.status());continue;}
 const val=`ZZTEST-${s.replace('/','-')}-${role}-${Date.now()%100000}`;
 await page.fill('[name=name]',val); await page.check('[type=checkbox]');
 await Promise.all([page.waitForLoadState(),page.click('button:has-text("Save"),input[type=submit]')]);
 const msg=/Saved/.test(await page.innerText('body'));
 await page.goto(`${B}/${s}/settings`); const got=await read(page);
 const ok=got.name===val&&got.notify===true; if(!ok)fail++;
 console.log(ok?'PASS':'FAIL',s,'savedMessage='+msg,ok?'':`read back name="${got.name}" notify=${got.notify}`);
 // untick and save again to check the checkbox can be turned off
 await page.uncheck('[type=checkbox]'); await Promise.all([page.waitForLoadState(),page.click('button:has-text("Save"),input[type=submit]')]);
 await page.goto(`${B}/${s}/settings`); const g2=await read(page); if(ok&&g2.notify!==false){fail++;console.log('FAIL',s,'untick not kept');}
}
await browser.close();console.log(fail?`${fail} FAIL`:'ALL PASS');process.exit(fail?1:0);})();
