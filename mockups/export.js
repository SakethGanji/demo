// Exports every state of the workplace mockup as a static .html file (plus a .png), from the running studio.
// Run: start the studio on :5173, then `node mockups/export.js`. Output: mockups/*.html, mockups/img/*.jpg, mockups/mockups.css.
const { chromium } = require('playwright');
const fs = require('fs');
const out = __dirname;
(async () => {
  const b = await chromium.launch();
  const p = await (await b.newContext({ viewport: { width: 1440, height: 1100 } })).newPage();
  p.on('pageerror', (e) => console.log('PAGEERR', e.message.slice(0, 200)));
  const pages = [];
  const save = async (name, title, note) => {
    await p.waitForTimeout(350);
    const body = await p.evaluate(() => {
      document.querySelectorAll('input, select, textarea').forEach((el) => { if (el.tagName === 'SELECT') [...el.options].forEach((o) => o.toggleAttribute('selected', o.selected)); else el.setAttribute('value', el.value) });
      const c = document.body.cloneNode(true); c.querySelectorAll('script, vite-error-overlay').forEach((x) => x.remove());
      return { html: c.innerHTML, bodyAttrs: [...document.body.attributes].map((a) => `${a.name}="${a.value}"`).join(' '), htmlClass: document.documentElement.className };
    });
    fs.writeFileSync(`${out}/${name}.html`, `<!doctype html>\n<html lang="en" class="${body.htmlClass}">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>${title}</title>\n<!-- Mockup, static snapshot. ${note} -->\n<link rel="stylesheet" href="mockups.css">\n</head>\n<body ${body.bodyAttrs}>\n${body.html}\n</body>\n</html>\n`);
    await p.screenshot({ path: `${out}/img/${name}.jpg`, type: "jpeg", quality: 78 });
    pages.push([name, title, note]); console.log(name);
  };
  const place = (t) => p.click(`[data-testid=sj-place][data-place=${t}]`);
  const left = async (t) => { await place('Workspace'); await p.locator('[data-testid=sj-ws] button', { hasText: t }).last().click(); };
  const session = (t) => p.locator('[data-testid=sj-session]', { hasText: t }).first().click();
  const chip = (t) => p.locator('[data-testid=sj-ask-chip]', { hasText: t }).click();
  const close = () => p.locator('[data-testid=sj-ask-card] button', { hasText: 'Close' }).click();
  const tab = (t) => p.click(`[data-testid=sj-tab][data-tab=${t}]`);
  const ask = async (text, name, title, note) => { await chip(text); await save(name, title, note); await close(); };

  await p.goto('http://localhost:5173/p/default/workplace'); await p.waitForSelector('[data-testid=sj-new]');
  await save('01-enter', 'Entering the project: a new session', 'One box to start from, what it is about, who works on it. Earlier sessions are in the rail; kept things are under it.');

  // Data analyst, on a dataset subject
  await left('IVR responses');
  await save('02-subject-dataset', 'Dataset subject, nothing loaded', 'Working-on bar, Ask bar with suggestions, and the Tables tab showing the Issues table.');
  await ask('Break the missing', '03-ask-answer', 'Ask: answer', 'Outcome 1 of 7. One read-only query, result table, tool calls, nothing saved.');
  await ask('I heard', '04-ask-already-kept', 'Ask: already kept', 'Outcome 2. The request matches something already tracked.');
  await ask('How often is the due date', '05-ask-run-use-case', 'Ask: run a use case', 'Outcome 3. A catalogue use case with its settings filled in, confirm first.');
  await ask('Tell me if calls', '06-ask-track', 'Ask: track it', 'Outcome 4. A draft row to confirm.');
  await chip('Every morning'); await save('07-ask-build-workflow', 'Ask: build a workflow (plan)', 'Outcome 5. The plan as a chain of workflow steps, approve before anything is built.');
  await p.locator('button', { hasText: 'Approve the plan and build' }).click(); await save('08-workflow-built', 'Workflow built as a draft', 'After approving the plan: built, test-run once, off until switched on.'); await close();
  await ask('Make an app', '09-ask-build-app', 'Ask: build an app (plan)', 'Outcome 5 for an app: parts and what each reads.');
  await ask('Keep an eye on Spanish', '10-ask-clarify', 'Ask: one question back', 'Outcome 6. Two to four options.');
  await ask('Delete the test calls', '11-ask-refuse', 'Ask: cannot do this', 'Outcome 7. Why, and what can be done instead.');
  await p.click('[data-testid=sj-ctx-load]'); await save('12-load-something', 'Load something into Ask', 'The picker: workflows, apps, tables and queries on this subject.');
  await p.locator('[data-testid=sj-pick] button', { hasText: 'Missing cents above' }).click(); await save('13-workflow-loaded', 'A workflow loaded into Ask', 'Working-on bar is tinted, what is loaded is listed, suggestions are about this workflow.');
  await ask('Also send it to jon', '14-change-loaded-workflow', 'Change the loaded workflow', 'Draft copy with the changed step highlighted.');
  await ask('Move it to query v3', '15-move-workflow-to-new-query-version', 'Move the workflow to a new query version', 'Before and after counts, changed step highlighted.');
  await ask('Why did it alert', '16-ask-about-loaded-workflow', 'Ask about the loaded workflow', 'Answered from the workflow’s own run record.');
  await p.click('[data-testid=sj-ctx-new]');
  await p.click('[data-testid=sj-issue-check]'); await p.click('[data-testid=sj-issue-change]'); await p.locator('[data-testid=sj-issue-detail]').scrollIntoViewIfNeeded();
  await save('17-table-issues-detail', 'Issues table: one row open', 'Query text, version history, change-what-counts form and keep-as-a-workflow form (both open).');
  await p.click('[data-testid=sj-report]'); await p.locator('[data-testid=sj-report-form]').scrollIntoViewIfNeeded(); await save('18-report-something', 'I saw something', 'Reporting form with the match against issues already tracked.');
  await p.locator('[data-testid=sj-table-pick]', { hasText: 'Prompt changes' }).click(); await p.click('[data-testid=sj-add-col]'); await save('19-table-add-column', 'A generic table, adding a column', 'Column change shown as a draft.');
  await p.locator('[data-testid=sj-table-pick]', { hasText: 'Alerts sent' }).click(); await save('20-table-written-by-workflow', 'A table written by a workflow', '');
  for (const [t, title] of [['now', 'Now'], ['variants', 'Variants'], ['knowledge', 'Knowledge (facts)'], ['activity', 'Activity log']]) { await tab(t); await save(`2${['now', 'variants', 'knowledge', 'activity'].indexOf(t) + 1}-dataset-${t}`, `Dataset subject: ${title}`, ''); }

  await left('Support conversations'); await tab('now'); await save('25-dataset-outputs', 'Dataset subject with live outputs', 'Support conversations: output tiles per variant.');
  await tab('knowledge'); await save('26-knowledge-facts', 'Facts: observed, stated, assumed', ''); await tab('runs'); await save('27-runs-with-manifest', 'Runs and their manifest', '');

  // UI tester, on a site subject
  await left('Online store');
  await chip('Walk the returns'); await save('30-site-ask-walk', 'UI tester: ask it to walk a flow', 'Catalogue use case with settings, confirm first.');
  await p.click('[data-testid=sj-run-go]'); await close(); await save('31-site-live-run', 'UI tester: live run', 'Steps on the left, the page as the tester reads it, what it learned on this step.');
  await p.locator('[data-testid=sj-live-step]').nth(2).click(); await save('32-site-live-earlier-step', 'UI tester: an earlier step', '');
  await tab('site'); await save('33-site-map', 'UI tester: site map', 'Pages as a tree; the selected page’s elements, links and last change.');
  await p.locator('[data-testid=sj-site-page]', { hasText: '/admin' }).click(); await save('34-site-page-not-reached', 'Site map: a page it could not open', '');
  await tab('tests'); await save('35-site-kept-tests', 'UI tester: kept tests', ''); await tab('runs'); await save('36-site-runs', 'UI tester: runs', '');
  await ask('Add a test', '37-site-add-test', 'UI tester: add a kept test', '');
  await ask('Why did the promo', '38-site-why-failed', 'UI tester: why a test failed', '');

  // Process analyst
  await left('Billing processes'); await save('40-process-subject', 'Process subject', 'Process analyst: processes and differences from the handbook.');

  // Project-wide places
  await place('Findings'); await save('50-findings', 'Findings', 'Everything the roles produced, across subjects; drafts and kept.');
  await place('Workflows'); await save('51-workflows', 'Workflows', 'Built by roles; steps, pinned versions, and the steps a role may use.');
  await place('Apps'); await save('52-apps', 'Apps', '');
  await place('Tasks'); await save('53-tasks', 'Tasks', 'Approvals, questions and confirmations waiting on people.');
  await place('Project'); await save('54-project', 'Project: sources and settings', '');
  await left('Roles here'); await save('60-roles', 'Roles in this project', '');
  await left('Does it get better'); await save('61-proof', 'Does it get better?', 'The known-answer comparison.');
  await left('Support operations'); await save('62-team', 'Team and its projects', '');
  await left('The bank'); await save('63-bank', 'Bank level: catalogue and shared knowledge', '');

  // Sessions: starting one with one role or several, and picking one up again
  const home = async () => { await p.click('[data-testid=sj-new-btn]'); await p.waitForSelector('[data-testid=sj-new]'); };
  await home(); await p.locator('[data-testid=sj-pask-chip]').first().click();
  await save('64-ask-several-roles-plan', 'New session: several roles, a plan', 'Three roles in order, what each gets and makes, what it adds to the workspace, and the business terms that link them. Approve first.');
  await p.click('[data-testid=sj-plan-go]'); await save('65-plan-step-waits-for-you', 'Plan running: a step waits for you', 'The first role has a draft. Nothing is handed on until it is kept.');
  for (let i = 0; i < 3; i++) await p.click('[data-testid=sj-plan-keep]'); await save('66-plan-done', 'Plan finished', 'All results kept and linked to each other.');
  await place('Workspace'); await home(); await p.locator('[data-testid=sj-who-role]', { hasText: 'UI tester' }).click(); await p.locator('[data-testid=sj-who-role]', { hasText: 'Process analyst' }).click();
  await p.fill('[data-testid=sj-pask-input]', 'check refunds are working'); await p.keyboard.press('Enter');
  await save('67-roles-picked-one-added', 'Roles picked by hand, one more added', 'Two roles were selected. The plan adds the third because the next step needs its result.');
  await place('Workspace'); await home(); await p.locator('[data-testid=sj-pask-chip]', { hasText: 'How many' }).click();
  await save('68-one-role-is-enough', 'New session: one role is enough', 'The platform picked one role and says why.');
  await place('Workspace'); await home(); await p.locator('[data-testid=sj-on-subject]', { hasText: 'Online store' }).click();
  await save('70-new-session-about-a-subject', 'New session about one subject', 'Picking a subject fixes the role and changes the suggestions.');
  await session('Refunds over 500'); await save('71-session-several-roles', 'A session with several roles, picked up again', 'Step 2 of 3 waits for a person. What the session has added to the workspace is listed underneath.');
  await session('Missing cents by prompt'); await save('72-session-one-role', 'A session with one role', 'The request, the answer card with its tool calls, and what was added.');
  await session('Walk the returns'); await p.locator('[data-testid=sj-live]').scrollIntoViewIfNeeded(); await save('73-session-live-run', 'A session that is still running', 'The UI tester walking a flow, inside the session.');
  await place('Workspace'); await save('74-workspace', 'Workspace: everything sessions have kept', 'Subjects, what the roles know now, what needs a person.');
  await p.locator('[data-testid=sj-grow]').scrollIntoViewIfNeeded();
  await save('69-workspace-growth', 'What this workspace knows now', 'What each role has learned and kept here, week by week, and what was added recently.');

  // One stylesheet for all pages, with font paths made relative.
  const css = await p.evaluate(() => [...document.styleSheets].map((s) => [...s.cssRules].map((r) => r.cssText).join('\n')).join('\n'));
  fs.writeFileSync(`${out}/mockups.css`, css.replaceAll('url("/fonts/', 'url("fonts/'));
  // The screens to port first. Everything else is another state of one of these.
  const CORE = ['01-enter', '64-ask-several-roles-plan', '70-new-session-about-a-subject', '71-session-several-roles', '72-session-one-role', '73-session-live-run', '74-workspace', '02-subject-dataset', '03-ask-answer', '07-ask-build-workflow', '13-workflow-loaded', '17-table-issues-detail', '19-table-add-column', '33-site-map', '35-site-kept-tests', '40-process-subject', '51-workflows', '52-apps', '53-tasks'];
  fs.writeFileSync(`${out}/pages.json`, JSON.stringify({ core: CORE.map((n) => pages.find((x) => x[0] === n)), rest: pages.filter((x) => !CORE.includes(x[0])) }));
  const card = ([n, t, note]) => `<a href="${n}.html"><img src="img/${n}.jpg" alt="" loading="lazy"><b>${t}</b><small>${n}.html${note ? ' · ' + note : ''}</small></a>`;
  const rows = `<h2>Start here: the ${CORE.length} screens that define the design</h2>\n${pages.filter((x) => CORE.includes(x[0])).map(card).join('\n')}\n<h2>Other states of the same screens (${pages.length - CORE.length})</h2>\n${pages.filter((x) => !CORE.includes(x[0])).map(card).join('\n')}`;
  fs.writeFileSync(`${out}/index.html`, `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Workplace mockups</title><style>body{font:14px/1.5 system-ui,sans-serif;max-width:1200px;margin:32px auto;padding:0 20px;color:#111}h1{font-size:22px}h2{font-size:15px;margin:28px 0 10px;grid-column:1/-1}main{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}a{display:grid;gap:4px;color:inherit;text-decoration:none}img{width:100%;border:1px solid #ddd;border-radius:8px}small{color:#666}</style></head><body><h1>Workplace mockups</h1><p>${pages.length} static pages, of which ${CORE.length} matter. Demo data only; buttons do nothing. Each page is the markup of one screen state and shares <code>mockups.css</code>.</p><main>\n${rows}\n</main></body></html>\n`);
  console.log(pages.length, 'pages');
  await b.close();
})().catch((e) => { console.log('FAIL', e.message.slice(0, 500)); process.exit(1); });
