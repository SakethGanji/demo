/* Mockup helper for the ws-*.html pages, not app code.
   1. Draws the title bar and the sidebar (the same on every page) into <header class="titlebar"> and <nav class="side">.
      <body data-active="store|refunds|data|process|kept|new|settings"> marks the selected item.
   2. Makes the tabs switch panels: <button class="tab" data-tab="x"> shows <section class="panel" data-panel="x">.
   3. Light / dark toggle, and Lucide icons. */
(function () {
  const active = document.body.dataset.active;
  const icon = (n) => `<i data-lucide="${n}"></i>`;
  const item = (key, href, mark, name, sub) =>
    `<a class="item ${active === key ? 'on' : ''}" href="${href}">${mark}<b>${name}</b><small>${sub}</small></a>`;

  const bar = document.querySelector('header.titlebar');
  if (bar) bar.innerHTML = `
    <span class="logo">${icon('chevron-right')}</span><b>Command Studio</b>
    <span class="grow"></span>
    <span class="cmd">${icon('search')}Jump to work, runs, data, settings…<span class="grow"></span><span class="kbd">⌘K</span></span>
    <span class="grow"></span>
    <a class="pill" href="ws-settings.html#control" title="Stop every agent in this project">${icon('octagon-pause')}Stop all</a>
    <span class="pill"><span class="dot warn"></span>default</span>
    <span class="pill"><span class="avatar">D</span>Default project ${icon('chevrons-up-down')}</span>
    <button class="btn ghost icon" id="theme" title="Light / dark">${icon('moon')}</button>`;

  const side = document.querySelector('nav.side');
  if (side) side.innerHTML = `
    <a class="new" href="ws-new.html">${icon('plus')}New work<span class="grow"></span><span class="kbd">N</span></a>
    <div class="seg"><a class="on">Mine</a><a>Team</a></div>
    <h4><span class="dot warn" style="margin:0"></span>Needs you<span>3</span></h4>
    ${item('process', 'ws-process.html', '<span class="dot warn"></span>', 'What does billing really do?', 'Process map · 3 rulings')}
    ${item('refunds', '#', '<span class="dot warn"></span>', 'Stuck refunds from last week', 'Ops · 1 approval')}
    ${item('data', 'ws-chain.html', '<span class="dot warn"></span>', 'Missing resolution codes', 'Phase 3 of 3 · 1 stale')}
    <h4>Running<span>2</span></h4>
    ${item('store', 'ws-workspace.html', '<span class="dot run"></span>', 'Look over the store, write tests', 'UI test · 9 of 14 pages')}
    ${item('signups', '#', '<span class="dot run"></span>', 'Why did signups drop on Tuesday?', 'Data · profiling')}
    <h4>Done<span>14</span></h4>
    ${item('dupes', '#', '<span class="dot ok"></span>', 'Clean up duplicate customers', 'Yesterday · 31 rows merged')}
    ${item('report', '#', '<span class="dot ok"></span>', 'October dispute report', 'Mon · report sent')}
    <h4>Kept · only what needs a look<span>1 of 40</span></h4>
    ${item('k1', 'ws-kept.html', '<span class="dot bad"></span>', 'Orders without a customer', 'Check · broken: field renamed')}
    <div class="foot">
      <a class="${active === 'kept' ? 'on' : ''}" href="ws-kept.html">${icon('calendar-check')}Kept<span class="grow"></span><small class="faint">40</small></a>
      <a href="#">${icon('history')}Runs</a>
      <a class="${active === 'settings' ? 'on' : ''}" href="ws-settings.html">${icon('settings')}Project settings</a>
    </div>`;

  document.querySelectorAll('.tab[data-tab]').forEach((t) => t.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach((x) => x.classList.toggle('on', x === t));
    document.querySelectorAll('.panel').forEach((p) => p.classList.toggle('on', p.dataset.panel === t.dataset.tab));
    t.querySelector('.new')?.remove();   // you have seen it now
  }));
  // a card on the overview can open its tab: <button data-open="tests">
  document.querySelectorAll('[data-open]').forEach((b) => b.addEventListener('click', () =>
    document.querySelector(`.tab[data-tab="${b.dataset.open}"]`)?.click()));

  const want = new URLSearchParams(location.search);
  if (want.get('theme')) document.documentElement.dataset.theme = want.get('theme');
  if (want.get('tab')) document.querySelector(`.tab[data-tab="${want.get('tab')}"]`)?.click();
  document.getElementById('theme')?.addEventListener('click', () => {
    const r = document.documentElement; r.dataset.theme = r.dataset.theme === 'dark' ? 'light' : 'dark';
  });
  if (window.lucide) lucide.createIcons();
})();
