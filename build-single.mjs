// Writes card-concierge-single.html: one file you can edit directly, with no install and no build.
// The three.js library sits in its own (minified) script block; the animation code below it is left readable.
import { build } from 'esbuild';
import { readFileSync, writeFileSync } from 'node:fs';

const mods = ['three', ...['environments/RoomEnvironment', 'geometries/RoundedBoxGeometry', 'postprocessing/BokehPass', 'postprocessing/EffectComposer',
  'postprocessing/GTAOPass', 'postprocessing/OutputPass', 'postprocessing/RenderPass', 'postprocessing/ShaderPass', 'postprocessing/UnrealBloomPass'].map(m => `three/addons/${m}.js`)];
const vendorSrc = mods.map((m, i) => `import * as m${i} from '${m}';`).join('\n') + `\nwindow.__V = {${mods.map((m, i) => `'${m}': m${i}`).join(', ')}};`;
const esc = s => s.replace(/<\/script/gi, '<\\/script');

const vendor = await build({ stdin: { contents: vendorSrc, resolveDir: '.' }, bundle: true, minify: true, format: 'iife', target: 'es2020', write: false, legalComments: 'none' });
const app = await build({
  entryPoints: ['src/main.js'], bundle: true, minify: false, format: 'iife', target: 'es2020', write: false,
  plugins: [{ name: 'vendor', setup(b) {
    b.onResolve({ filter: /^three(\/|$)/ }, a => ({ path: a.path, namespace: 'vendor' }));
    b.onLoad({ filter: /.*/, namespace: 'vendor' }, a => ({ contents: `module.exports = window.__V[${JSON.stringify(a.path)}];`, loader: 'js' }));
  } }],
});

const scripts = `<!-- three.js library (minified, do not edit) -->\n<script>${esc(vendor.outputFiles[0].text)}</script>\n\n` +
  `<!-- ANIMATION CODE: edit below, save, refresh the browser. Search for "STORY" to change the dialogue and captions. -->\n<script>\n${esc(app.outputFiles[0].text)}</script>`;
const html = readFileSync('src/template.html', 'utf8').replace('<!--BUNDLE-->', () => scripts);
writeFileSync('card-concierge-single.html', html);
console.log(`card-concierge-single.html written (${(html.length / 1024).toFixed(0)} KB, ${html.split('\n').length} lines)`);
