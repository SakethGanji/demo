/* Mockup helper, not app code. It does two things:
   1. Draws the top bar into <header class="topbar"> from the data attributes on <body>, so all pages agree:
        data-bar="project"                project pages (home, grid, System, project crumb, search, env)
        data-bar="studio"                 studio pages (logo, Projects | Knowledge tabs)
        data-crumb="Runs" data-crumb-icon="history" data-crumb-hue="runs"   the page crumb (project bar)
        data-tab="projects|knowledge"     the active tab (studio bar)
        data-search="Search projects…"   adds the search, Recent and New project (studio bar)
   2. Turns every <i data-lucide="name"> into its icon. */
(function () {
  const b = document.body;
  const bar = document.querySelector('header.topbar');
  const icon = (name, cls = '') => `<i data-lucide="${name}" class="${cls}"></i>`;

  if (bar && b.dataset.bar === 'project') {
    const crumb = b.dataset.crumb
      ? `${icon('chevron-right', 'faint')}
         <span class="crumb"><span style="color:var(--hue-${b.dataset.crumbHue || 'home'});display:flex">${icon(b.dataset.crumbIcon || 'circle', 'i16')}</span>${b.dataset.crumb}</span>`
      : '';
    bar.innerHTML = `
      <a class="btn icon square" href="projects.html" title="Projects">${icon('home', 'i16')}</a>
      <a class="btn icon square" href="index.html" title="All mockups">${icon('layout-grid', 'i16')}</a>
      <span class="row muted" style="margin-left:8px">System <span class="dot warn"></span>${icon('chevron-down')}</span>
      <span class="sep"></span>
      <a class="crumb" href="project.html"><span class="avatar">D</span>Default project <span class="dot"></span>${icon('chevrons-up-down', 'i12 chev')}</a>
      ${crumb}
      <span class="grow"></span>
      <span class="search">${icon('search')}Search or jump to… <span class="kbd">⌘K</span></span>
      <span class="env" style="margin-left:16px"><span class="dot warn"></span>default</span>
      <span class="btn icon">${icon('sun')}</span>`;
  }

  if (bar && b.dataset.bar === 'studio') {
    const tab = b.dataset.tab || 'projects';
    bar.innerHTML = `
      <a class="brand" href="projects.html"><span class="logo">${icon('chevron-right', 'i12')}</span>Command <span>Studio</span></a>
      <span class="sep"></span>
      <div class="seg">
        <a class="${tab === 'projects' ? 'on' : ''}" href="projects.html">${icon('folder-kanban')}Projects</a>
        <a class="${tab === 'knowledge' ? 'on' : ''}" href="knowledge.html">${icon('waypoints')}Knowledge</a>
      </div>
      ${b.dataset.search ? `<span class="sep"></span><span class="row muted">${icon('search')}${b.dataset.search}</span>` : ''}
      <span class="grow"></span>
      ${b.dataset.search ? `<span class="btn ghost">${icon('arrow-up-down')}Recent</span>` : ''}
      <span class="btn icon">${icon('sun')}</span>
      ${b.dataset.search ? `<span class="btn primary">${icon('plus')}New project</span>` : ''}`;
  }

  if (window.lucide) lucide.createIcons();
})();
