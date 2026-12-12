// Open a Northbank Ops page as a role and print the main content as text (GET only).
// Usage: NODE_PATH=/opt/node22/lib/node_modules node open_as_role.js /cards/disputes?status=Open checker
// Last run: 2026-12-12 after the morning release (worked). Can be required: module.exports(role) returns {browser, page}.
const { chromium } = require('playwright'); const BASE='http://127.0.0.1:8102';
async function open(role){const b=await chromium.launch();const c=await b.newContext();await c.addCookies([{name:'role',value:role,url:BASE}]);return {browser:b,page:await c.newPage()};}
module.exports=open;
if(require.main===module)(async()=>{const {browser,page}=await open(process.argv[3]||'maker');const r=await page.goto(BASE+(process.argv[2]||'/'));
console.log(r.status(),await page.title());console.log(await page.innerText('main').catch(()=>page.innerText('body')));await browser.close();})();
