// Renders both scenes frame by frame, then encode with ffmpeg:
//   node export-video.mjs frames
//   ffmpeg -framerate 30 -start_number 0   -i frames/f%05d.png -frames:v 720 -c:v libx264 -pix_fmt yuv420p -crf 18 card-concierge-costco.mp4
//   ffmpeg -framerate 30 -start_number 720 -i frames/f%05d.png -frames:v 720 -c:v libx264 -pix_fmt yuv420p -crf 18 card-concierge-american-airlines.mp4
// Needs: npm i playwright, ffmpeg. Resumable: frames already on disk are skipped.
import { chromium } from 'playwright';
import fs from 'fs';
const FPS = 30, DUR = 24, W = 1280, H = 720, WORKERS = 4;
const total = FPS * DUR * 2, out = process.argv[2] || 'frames';
fs.mkdirSync(out, { recursive: true });
const url = new URL('index.html?capture', import.meta.url).href;
const name = f => `${out}/f${String(f).padStart(5, '0')}.png`;
(async () => {
  const todo = [];
  for (let f = 0; f < total; f++) if (!fs.existsSync(name(f)) || fs.statSync(name(f)).size < 1000) todo.push(f);
  console.log('frames to render:', todo.length);
  const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const pages = [];
  for (let i = 0; i < WORKERS; i++) {               // load one at a time: start-up is slow in software GL
    const p = await b.newPage({ viewport: { width: W, height: H } });
    await p.goto(url, { timeout: 300000, waitUntil: 'domcontentloaded' });
    await p.waitForFunction('window.__ready', null, { timeout: 300000 });
    pages.push(p);
  }
  let done = 0; const t0 = Date.now();
  await Promise.all(pages.map(async p => {
    while (todo.length) {
      const f = todo.shift();
      await p.evaluate(([s, t]) => window.__seek(s, t), [f < FPS * DUR ? 0 : 1, (f % (FPS * DUR)) / FPS]);
      await p.screenshot({ path: name(f) + '.tmp.png', timeout: 180000 });
      fs.renameSync(name(f) + '.tmp.png', name(f));
      if (++done % 60 === 0) console.log(done, 'done,', todo.length, 'left', ((Date.now() - t0) / 1000).toFixed(0) + 's');
    }
  }));
  await b.close(); console.log('captured all');
})();
