// Source-map recovery report (the recovery itself happens in buildContext).
import fs from 'node:fs';
export const sourcemap = { run(ctx) {
  const items = ctx.recovered.map((r) => ({ source: r.source, dependency: r.dependency, has_content: r.content, bytes: r.bytes, recovered_path: r.path, bundle: r.bundle }));
  const app = items.filter((i) => !i.dependency && i.has_content);
  const missing = items.filter((i) => !i.has_content).length;
  const lim = [...ctx.limitations];
  if (missing) lim.push(`${missing} source entries have no sourcesContent (names only)`);
  if (!items.length) lim.push('no source maps found; absence of a .map file here does not prove none is served elsewhere');
  return { summary: `${ctx.maps.size} bundle(s) with maps; ${items.length} sources (${app.length} application, ${items.filter((i) => i.dependency).length} dependency) ${app.length ? 'EXPOSED: original application source is recoverable' : ''}`, items: app.concat(items.filter((i) => !app.includes(i))), limitations: lim, partial: missing > 0 };
} };
