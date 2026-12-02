import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mesh, lathe, canvasTex, roundRect, rng, font } from './util.js';
import { createFigure, createSuitcase, createCart } from './people.js';

const std = (color, roughness = 0.7, metalness = 0) => new THREE.MeshStandardMaterial({ color, roughness, metalness });
const basic = color => new THREE.MeshBasicMaterial({ color });

export const TERMINAL = new THREE.Vector3(1.6, 1.07, 0.1);
export const MONITOR = new THREE.Vector3(2.95, 1.62, 0.5);

/* Customer-facing display + tap terminal, shared by both sets. */
function addStationTech(g) {
  const dark = std(0x16191e, 0.5, 0.4);
  const glass = new THREE.MeshPhysicalMaterial({ color: 0x05070b, roughness: 0.08, clearcoat: 1 });
  // monitor on a pole
  mesh(new THREE.CylinderGeometry(0.018, 0.018, 0.62, 12), dark, { pos: [MONITOR.x, MONITOR.y - 0.36, MONITOR.z], parent: g });
  const mon = new THREE.Group(); mon.position.copy(MONITOR); mon.rotation.y = -0.95; g.add(mon);
  mesh(new RoundedBoxGeometry(0.5, 0.33, 0.03, 3, 0.012), glass, { parent: mon });
  const screen = canvasTex(768, 480);
  mesh(new THREE.PlaneGeometry(0.47, 0.295), new THREE.MeshBasicMaterial({ map: screen.tex, color: new THREE.Color(1.25, 1.25, 1.25) }), { pos: [0, 0, 0.0155], parent: mon, cast: false });
  // tap terminal on a short arm
  mesh(new THREE.CylinderGeometry(0.014, 0.014, 0.2, 10), dark, { pos: [TERMINAL.x + 0.06, TERMINAL.y - 0.12, TERMINAL.z + 0.06], parent: g });
  const term = new THREE.Group(); term.position.copy(TERMINAL); term.rotation.set(-0.5, -0.9, 0, 'YXZ'); g.add(term);
  mesh(new RoundedBoxGeometry(0.095, 0.17, 0.03, 3, 0.012), dark, { parent: term });
  const tMat = new THREE.MeshBasicMaterial({ color: 0x2a4f8f, toneMapped: false });
  mesh(new THREE.PlaneGeometry(0.075, 0.1), tMat, { pos: [0, 0.022, 0.0155], parent: term, cast: false });

  let drawn = '';
  function setMonitor(l1, l2, ok) {
    const key = l1 + l2 + ok; if (key === drawn) return; drawn = key;
    const { ctx, canvas, tex } = screen, W = canvas.width, H = canvas.height;
    const gr = ctx.createLinearGradient(0, 0, W, H);
    if (ok) { gr.addColorStop(0, '#0f6b43'); gr.addColorStop(1, '#0a4a2e'); } else { gr.addColorStop(0, '#12233f'); gr.addColorStop(1, '#0a1528'); }
    ctx.fillStyle = gr; ctx.fillRect(0, 0, W, H);
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillStyle = ok ? '#a8f0cb' : '#8fb0e6'; ctx.font = font(700, 54); ctx.fillText(l1, W / 2, 150);
    ctx.fillStyle = '#fff'; ctx.font = font(800, 116); ctx.fillText(l2, W / 2, 290);
    tex.needsUpdate = true;
    tMat.color.set(ok ? 0x1fae6c : 0x2a4f8f);
  }
  return { setMonitor };
}

/* ======================= WAREHOUSE ======================= */
export function createWarehouse() {
  const g = new THREE.Group();
  const r = rng(101);

  // floor: polished concrete with soft mottling
  const ft = canvasTex(1024, 1024);
  ft.ctx.fillStyle = '#9b9ea1'; ft.ctx.fillRect(0, 0, 1024, 1024);
  for (let i = 0; i < 900; i++) {
    const x = r() * 1024, y = r() * 1024, s = 20 + r() * 120;
    const gr = ft.ctx.createRadialGradient(x, y, 0, x, y, s);
    const v = r() > 0.5 ? 255 : 0;
    gr.addColorStop(0, `rgba(${v},${v},${v},${0.02 + r() * 0.035})`); gr.addColorStop(1, `rgba(${v},${v},${v},0)`);
    ft.ctx.fillStyle = gr; ft.ctx.fillRect(x - s, y - s, s * 2, s * 2);
  }
  ft.tex.wrapS = ft.tex.wrapT = THREE.RepeatWrapping; ft.tex.repeat.set(6, 6);
  mesh(new THREE.PlaneGeometry(80, 60), new THREE.MeshStandardMaterial({ map: ft.tex, roughness: 0.32, metalness: 0.05 }), { rot: [-Math.PI / 2, 0, 0], cast: false, parent: g });
  // expansion joints and aisle line
  for (let x = -24; x <= 24; x += 6) mesh(new THREE.PlaneGeometry(0.025, 60), std(0x6f7377, 0.6), { pos: [x, 0.002, 0], rot: [-Math.PI / 2, 0, 0], cast: false, parent: g });
  mesh(new THREE.PlaneGeometry(60, 0.1), std(0xe2b93b, 0.5), { pos: [0, 0.003, -2.35], rot: [-Math.PI / 2, 0, 0], cast: false, parent: g });

  // walls and ceiling
  mesh(new THREE.PlaneGeometry(80, 12), std(0xd9dcdf, 0.9), { pos: [0, 6, -14], cast: false, parent: g });
  mesh(new THREE.PlaneGeometry(80, 60), std(0x8b9097, 0.9), { pos: [0, 9.2, 0], rot: [Math.PI / 2, 0, 0], cast: false, parent: g });
  const lightMat = basic(0xffffff); lightMat.color.multiplyScalar(5);
  for (const z of [3.5, -1.2, -6, -10.5]) for (let x = -21; x <= 21; x += 6) mesh(new THREE.BoxGeometry(2.6, 0.06, 0.34), lightMat, { pos: [x, 8.6, z], cast: false, receive: false, parent: g });
  for (let x = -24; x <= 24; x += 6) mesh(new THREE.BoxGeometry(0.16, 0.34, 60), std(0x6c727a, 0.6, 0.4), { pos: [x, 9.0, 0], cast: false, parent: g });

  // pallet racking
  const blue = std(0x2a4b80, 0.5, 0.3), orange = std(0xcc6a2c, 0.5, 0.2), wood = std(0xb48a5c, 0.9), tag = std(0xf6f6f4, 0.6);
  const boxGeo = new THREE.BoxGeometry(1, 1, 1);
  // shared carton texture: darker edges, a tape seam, a label and a barcode (tinted per box)
  const bt = canvasTex(512, 512);
  { const c = bt.ctx; c.fillStyle = '#f4f4f4'; c.fillRect(0, 0, 512, 512);
    for (let i = 0; i < 2600; i++) { c.fillStyle = `rgba(0,0,0,${r() * 0.035})`; c.fillRect(r() * 512, r() * 512, 1 + r() * 26, 1); }
    const eg = c.createRadialGradient(256, 256, 180, 256, 256, 380); eg.addColorStop(0, 'rgba(0,0,0,0)'); eg.addColorStop(1, 'rgba(0,0,0,.2)');
    c.fillStyle = eg; c.fillRect(0, 0, 512, 512);
    c.strokeStyle = 'rgba(0,0,0,.28)'; c.lineWidth = 7; c.strokeRect(3, 3, 506, 506);
    c.fillStyle = 'rgba(255,255,255,.5)'; c.fillRect(0, 226, 512, 60); c.fillStyle = 'rgba(0,0,0,.14)'; c.fillRect(0, 254, 512, 3);
    c.fillStyle = 'rgba(255,255,255,.92)'; c.fillRect(322, 344, 144, 104);
    c.fillStyle = 'rgba(0,0,0,.72)'; for (let i = 0; i < 22; i++) c.fillRect(334 + i * 5.6, 356, 1 + (r() > 0.5 ? 2.4 : 0.6), 50);
    c.fillRect(334, 418, 84, 7); c.fillRect(334, 432, 52, 5);
    c.strokeStyle = 'rgba(0,0,0,.4)'; c.lineWidth = 6; c.lineJoin = 'round';
    for (const x of [64, 130]) { c.beginPath(); c.moveTo(x, 150); c.lineTo(x, 70); c.moveTo(x - 20, 96); c.lineTo(x, 70); c.lineTo(x + 20, 96); c.stroke(); }
    bt.tex.needsUpdate = true; }
  const cartons = new THREE.InstancedMesh(boxGeo, new THREE.MeshStandardMaterial({ roughness: 0.85, map: bt.tex }), 1400);
  cartons.castShadow = cartons.receiveShadow = true;
  const palette = [0xb98d5e, 0xc49a6a, 0xa97d4f, 0xcfa878, 0xb98d5e, 0xc49a6a, 0xbf9566, 0xdfe2e6, 0xd6d9dd, 0x7b93b3, 0x9a5f58, 0x86a08e, 0xc9b27a];
  const m4 = new THREE.Matrix4(), col = new THREE.Color(); let n = 0;
  const put = (x, y, z, sx, sy, sz, c) => { m4.makeScale(sx, sy, sz).setPosition(x, y, z); cartons.setMatrixAt(n, m4); cartons.setColorAt(n, col.set(c)); n++; };
  const levels = [0, 1.95, 3.75, 5.45];
  // big warehouse-club price placards: plain white, item lines, huge price
  const signs = [['BOTTLED WATER', '40 x 500 ML', '3', '99'], ['PAPER TOWELS', '12 ROLLS', '19', '99'], ['OLIVE OIL', '2 x 2 L', '24', '99'], ['COFFEE BEANS', '1.36 KG', '16', '49'],
    ['LAUNDRY PODS', '152 CT', '21', '99'], ['MIXED NUTS', '1.13 KG', '13', '89'], ['BATH TISSUE', '30 ROLLS', '22', '49'], ['TRAIL MIX', '1.8 KG', '11', '79']].map(([a, b, d, cts], i) => {
    const s = canvasTex(512, 328), c = s.ctx;
    c.fillStyle = '#fbfbf9'; c.fillRect(0, 0, 512, 328); c.strokeStyle = '#c9c9c4'; c.lineWidth = 6; c.strokeRect(3, 3, 506, 322);
    c.fillStyle = '#111'; c.textAlign = 'left'; c.textBaseline = 'alphabetic';
    c.font = font(600, 26); c.fillText(String(104233 + i * 7919), 26, 44);
    c.font = font(800, 40); c.fillText(a, 26, 92); c.font = font(600, 30); c.fillText(b, 26, 130);
    c.textAlign = 'right'; c.font = font(900, 150); c.fillText(d, 372, 292);
    c.textAlign = 'left'; c.font = font(900, 76); c.fillText(cts, 384, 232); c.fillRect(384, 246, 86, 8);
    s.tex.needsUpdate = true;
    return new THREE.MeshBasicMaterial({ map: s.tex, color: new THREE.Color(0.93, 0.93, 0.92) });
  });
  const retail = [0x5d83b0, 0xa8554e, 0x5f8a69, 0xcdb05a, 0xe6e8eb, 0x4a6499, 0xc98552, 0xeeeeea, 0xc49a6a];
  function rackRow(z, x0, bays) {
    const bayW = 2.7, depth = 1.1;
    for (let b = 0; b <= bays; b++) {
      const x = x0 + b * bayW;
      for (const dz of [-depth / 2, depth / 2]) mesh(new THREE.BoxGeometry(0.09, 7, 0.07), blue, { pos: [x, 3.5, z + dz], parent: g });
      for (const y of [0.6, 2.4, 4.2, 6]) mesh(new THREE.BoxGeometry(0.04, 0.04, depth), blue, { pos: [x, y, z], parent: g });
      if (b === bays) continue;
      levels.forEach((ly, li) => {
        if (li > 0) for (const dz of [-depth / 2, depth / 2]) mesh(new THREE.BoxGeometry(bayW - 0.09, 0.13, 0.05), orange, { pos: [x + bayW / 2, ly - 0.065, z + dz], parent: g });
        for (const px of [0.7, 2.0]) {
          const cx = x + px;
          mesh(new THREE.BoxGeometry(1.14, 0.13, 1.0), wood, { pos: [cx, ly + 0.065, z], parent: g });
          if (li === 0) mesh(new THREE.BoxGeometry(0.78, 0.5, 0.012), [tag, tag, tag, tag, signs[Math.floor(r() * signs.length)], tag], { pos: [cx, levels[1] - 0.22, z + depth / 2 + 0.04], cast: false, parent: g });
          else if (li === 1) mesh(new THREE.BoxGeometry(0.42, 0.26, 0.012), tag, { pos: [cx, levels[li + 1] - 0.065, z + depth / 2 + 0.035], cast: false, parent: g });
          const kind = r();
          const c = li === 0 ? retail[Math.floor(r() * retail.length)] : palette[Math.floor(r() * palette.length)];
          const maxH = (levels[li + 1] || 7.2) - ly - 0.45;
          if (kind < 0.45) {                       // one wrapped block
            const h = Math.min(maxH, 0.8 + r() * 0.7);
            put(cx, ly + 0.13 + h / 2, z, 1.08, h, 0.94, c);
          } else {                                  // layered cartons
            let y = ly + 0.13; const layers = 2 + Math.floor(r() * 2);
            for (let l = 0; l < layers; l++) {
              const h = 0.3 + r() * 0.16; if (y + h - ly > maxH + 0.13) break;
              const split = r() > 0.4;
              if (split) { put(cx - 0.275, y + h / 2, z, 0.53, h, 0.92, c); put(cx + 0.275, y + h / 2, z, 0.53, h, 0.92, li === 0 ? c : palette[Math.floor(r() * 5)]); }
              else put(cx, y + h / 2, z, 1.08 - l * 0.03, h, 0.94, c);
              y += h + 0.004;
            }
          }
        }
      });
    }
  }
  rackRow(-4.3, -17.5, 9);
  rackRow(-9.2, -18.2, 13);
  cartons.count = n; cartons.instanceMatrix.needsUpdate = true; cartons.instanceColor.needsUpdate = true;
  g.add(cartons);

  // checkout counter
  const lam = std(0x2e3e57, 0.55), steel = std(0xc4c8ce, 0.28, 0.9), black = std(0x121418, 0.6);
  mesh(new RoundedBoxGeometry(2.0, 0.86, 0.78, 3, 0.03), lam, { pos: [2.62, 0.43, 0.52], parent: g });
  mesh(new RoundedBoxGeometry(2.08, 0.04, 0.86, 2, 0.012), steel, { pos: [2.62, 0.88, 0.52], parent: g });
  mesh(new THREE.BoxGeometry(1.3, 0.012, 0.5), black, { pos: [2.42, 0.905, 0.52], parent: g });
  mesh(new THREE.BoxGeometry(0.3, 0.4, 0.3), std(0xb98d5e, 0.9), { pos: [2.2, 1.11, 0.5], rot: [0, 0.3, 0], parent: g });
  mesh(new THREE.BoxGeometry(0.24, 0.16, 0.2), std(0x3f6fb5, 0.6), { pos: [2.62, 0.99, 0.56], rot: [0, -0.2, 0], parent: g });
  // lane light
  mesh(new THREE.CylinderGeometry(0.02, 0.02, 1.7, 12), steel, { pos: [3.5, 1.75, 0.8], parent: g });
  const lane = canvasTex(256, 256);
  lane.ctx.fillStyle = '#c8202a'; lane.ctx.fillRect(0, 0, 256, 256);
  lane.ctx.fillStyle = '#fff'; lane.ctx.font = font(800, 190); lane.ctx.textAlign = 'center'; lane.ctx.textBaseline = 'middle'; lane.ctx.fillText('5', 128, 140);
  lane.tex.needsUpdate = true;
  const laneMat = new THREE.MeshBasicMaterial({ map: lane.tex, toneMapped: false });
  const laneBox = mesh(new THREE.BoxGeometry(0.34, 0.34, 0.34), [laneMat, laneMat, basic(0xc8202a), basic(0xc8202a), laneMat, laneMat], { pos: [3.5, 2.75, 0.8], parent: g, cast: false });
  laneBox.rotation.y = 0.5;

  mesh(new THREE.BoxGeometry(2.01, 0.1, 0.79), std(0xc8202a, 0.5), { pos: [2.62, 0.74, 0.52], parent: g });

  // food court at the end of the aisle: red header, lit menu boards, counter
  {
    const fc = new THREE.Group(); fc.position.set(13, 0, -7.2); g.add(fc);
    mesh(new THREE.BoxGeometry(12, 7, 0.3), std(0xeceeef, 0.8), { pos: [0, 3.5, -0.2], parent: fc });
    const hd = canvasTex(2048, 256); hd.ctx.fillStyle = '#c8202a'; hd.ctx.fillRect(0, 0, 2048, 256);
    hd.ctx.fillStyle = '#fff'; hd.ctx.font = font(900, 170); hd.ctx.textAlign = 'center'; hd.ctx.textBaseline = 'middle'; hd.ctx.fillText('FOOD COURT', 1024, 136); hd.tex.needsUpdate = true;
    mesh(new THREE.PlaneGeometry(11.6, 1.45), new THREE.MeshBasicMaterial({ map: hd.tex }), { pos: [0, 4.6, 0], cast: false, parent: fc });
    [['HOT DOG', '+ SODA', '1.50'], ['PIZZA', 'SLICE', '1.99'], ['CHICKEN', 'BAKE', '3.99'], ['ICE CREAM', 'SUNDAE', '2.49'], ['SMOOTHIE', 'BERRY', '2.99']].forEach(([a, b, pr], i) => {
      const m = canvasTex(384, 384), c = m.ctx; c.fillStyle = '#fff'; c.fillRect(0, 0, 384, 384);
      c.fillStyle = ['#d9a441', '#c8553a', '#b98d5e', '#e6c9d0', '#8c4a6e'][i]; c.beginPath(); c.arc(192, 120, 84, 0, 7); c.fill();
      c.fillStyle = '#111'; c.textAlign = 'center'; c.font = font(800, 40); c.fillText(a, 192, 254); c.font = font(600, 30); c.fillText(b, 192, 290);
      c.fillStyle = '#c8202a'; c.font = font(900, 64); c.fillText(pr, 192, 356); m.tex.needsUpdate = true;
      mesh(new THREE.PlaneGeometry(1.9, 1.5), new THREE.MeshBasicMaterial({ map: m.tex, color: new THREE.Color(1.15, 1.15, 1.15) }), { pos: [-4.6 + i * 2.3, 2.95, 0], cast: false, parent: fc });
    });
    mesh(new THREE.BoxGeometry(11.6, 1.05, 0.7), std(0xd7dadd, 0.4, 0.5), { pos: [0, 0.525, 0.5], parent: fc });
    mesh(new THREE.BoxGeometry(11.6, 0.12, 0.72), std(0xc8202a, 0.5), { pos: [0, 0.95, 0.5], parent: fc });
  }
  // floor pallets of bulk goods in the aisle, each with a price placard on a pole
  [[-7.4, 0x4f86c6, 0], [-9.3, 0xe9ebee, 1], [6.3, 0xd9b441, 3]].forEach(([x, c, si]) => {
    mesh(new THREE.BoxGeometry(1.14, 0.13, 1.0), wood, { pos: [x, 0.065, -2.95], parent: g });
    for (let l = 0; l < 4; l++) mesh(new THREE.BoxGeometry(1.06, 0.3, 0.92), new THREE.MeshStandardMaterial({ color: c, roughness: 0.8, map: bt.tex }), { pos: [x, 0.285 + l * 0.305, -2.95], parent: g });
    mesh(new THREE.CylinderGeometry(0.012, 0.012, 0.6, 8), steel, { pos: [x, 1.65, -2.95], parent: g });
    mesh(new THREE.BoxGeometry(0.78, 0.5, 0.012), [tag, tag, tag, tag, signs[si], tag], { pos: [x, 2.15, -2.95], cast: false, parent: g });
  });

  const tech = addStationTech(g);

  // shopper's cart and the queue behind
  const cart = createCart(); cart.position.set(2.3, 0, -0.42); g.add(cart);
  const q1 = createFigure({ top: 0x8a4c45, legs: 0x3b4f6e, hair: 0x6b4a2f, height: 1.78, style: 'shirt' }); q1.root.position.set(-3.0, 0, -0.2); q1.root.rotation.y = 1.2; g.add(q1.root);
  mesh(new THREE.BoxGeometry(0.42, 0.3, 0.3), new THREE.MeshStandardMaterial({ color: 0xb98d5e, roughness: 0.85, map: bt.tex }), { pos: [-2.72, 1.02, -0.08], rot: [0, 1.2, 0], parent: g });
  q1.arms.L.shoulder.rotation.set(-0.55, 0, -0.1); q1.arms.L.elbow.rotation.x = -1.25; q1.arms.R.shoulder.rotation.set(-0.55, 0, 0.1); q1.arms.R.elbow.rotation.x = -1.25;
  const q2 = createFigure({ top: 0xd9c9a8, legs: 0x4a5568, hair: 0x1c1c1c, skin: 0xa9795a, height: 1.64, hairStyle: 'bob', style: 'tee' }); q2.root.position.set(-6.0, 0, -0.3); q2.root.rotation.y = 1.7; g.add(q2.root);
  const c2 = createCart(); c2.position.set(-4.85, 0, -0.3); g.add(c2);

  // lighting
  const hemi = new THREE.HemisphereLight(0xf2f6ff, 0x8a7f74, 0.3); g.add(hemi);
  const key = new THREE.DirectionalLight(0xffeed6, 2.05); key.position.set(4.5, 10, 6.5); key.target.position.set(0, 0, -1); g.add(key, key.target);
  setupShadow(key, 9);
  const rim = new THREE.DirectionalLight(0xbfd6ff, 0.75); rim.position.set(-6, 5, -6); g.add(rim);

  return { group: g, ...tech, background: 0xc3c8ce, fog: [0xc3c8ce, 16, 46], env: 0.42,
    pos: ['TOTAL', '$212.40'], posDone: ['PAID', 'New card'] };
}

function setupShadow(light, range) {
  light.castShadow = true;
  light.shadow.mapSize.set(2048, 2048);
  const c = light.shadow.camera; c.left = -range; c.right = range; c.top = range; c.bottom = -range; c.near = 0.5; c.far = 40;
  light.shadow.bias = -0.0004; light.shadow.normalBias = 0.03; light.shadow.radius = 5; light.shadow.blurSamples = 16;
}

/* ======================= AIRPORT GATE ======================= */
export function createAirport() {
  const g = new THREE.Group();
  const r = rng(77);

  // carpet
  const ct = canvasTex(512, 512);
  ct.ctx.fillStyle = '#2b3852'; ct.ctx.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 9000; i++) { ct.ctx.fillStyle = `rgba(${r() > 0.5 ? '255,255,255' : '0,0,0'},${0.03 + r() * 0.05})`; ct.ctx.fillRect(r() * 512, r() * 512, 2, 2); }
  ct.ctx.strokeStyle = 'rgba(120,150,210,.16)'; ct.ctx.lineWidth = 3;
  for (let i = -512; i < 512; i += 64) { ct.ctx.beginPath(); ct.ctx.moveTo(i, 0); ct.ctx.lineTo(i + 512, 512); ct.ctx.stroke(); }
  ct.tex.wrapS = ct.tex.wrapT = THREE.RepeatWrapping; ct.tex.repeat.set(24, 18);
  mesh(new THREE.PlaneGeometry(80, 60), new THREE.MeshStandardMaterial({ map: ct.tex, roughness: 0.95 }), { rot: [-Math.PI / 2, 0, 0], cast: false, parent: g });
  // stone walkway strip along the windows
  mesh(new THREE.PlaneGeometry(80, 2.2), std(0xd8d6d0, 0.25), { pos: [0, 0.003, -5.6], rot: [-Math.PI / 2, 0, 0], cast: false, parent: g });

  // window wall
  const WZ = -6.8, frame = std(0x3a4350, 0.4, 0.6);
  for (let x = -24; x <= 24; x += 2.6) mesh(new THREE.BoxGeometry(0.1, 6.6, 0.16), frame, { pos: [x, 3.3, WZ], parent: g });
  for (const y of [0.35, 3.3, 6.5]) mesh(new THREE.BoxGeometry(50, y === 0.35 ? 0.7 : 0.1, 0.18), frame, { pos: [0, y, WZ], parent: g });
  mesh(new THREE.PlaneGeometry(50, 6.6), new THREE.MeshPhysicalMaterial({ color: 0x9fc4e8, roughness: 0.02, transparent: true, opacity: 0.1 }), { pos: [0, 3.3, WZ - 0.03], cast: false, receive: false, parent: g });

  // outside: sky, apron, aircraft
  const sky = canvasTex(16, 512);
  const sg = sky.ctx.createLinearGradient(0, 0, 0, 512);
  sg.addColorStop(0, '#5fa4ea'); sg.addColorStop(0.55, '#b9dcf8'); sg.addColorStop(0.8, '#f3f6f4'); sg.addColorStop(1, '#f6e9d2');
  sky.ctx.fillStyle = sg; sky.ctx.fillRect(0, 0, 16, 512); sky.tex.needsUpdate = true;
  mesh(new THREE.PlaneGeometry(400, 90), new THREE.MeshBasicMaterial({ map: sky.tex, toneMapped: false, fog: false }), { pos: [0, 30, -150], cast: false, receive: false, parent: g });
  mesh(new THREE.PlaneGeometry(400, 160), new THREE.MeshBasicMaterial({ color: 0xb9bcbf, fog: false }), { pos: [0, -0.6, -86], rot: [-Math.PI / 2, 0, 0], cast: false, receive: false, parent: g });
  const jet = new THREE.Group(); jet.position.set(-2, 3.9, -34); jet.rotation.y = 0.1; g.add(jet);
  const jw = std(0xf5f6f8, 0.3), jg = std(0xa7b0ba, 0.35, 0.6), jd = std(0x16202e, 0.25), jb = std(0x2f6fed, 0.4);
  const o = { cast: false, receive: false, parent: jet };
  // fuselage: nose at -X, tail at +X
  mesh(lathe([[0.02, -19], [0.9, -18.3], [1.6, -16.8], [1.95, -14.5], [2.0, -10], [2.0, 8], [1.7, 13], [1.0, 17], [0.35, 19.5], [0.05, 20]], 40, 80), jw, { rot: [0, 0, -Math.PI / 2], ...o });
  mesh(new THREE.BoxGeometry(30, 0.5, 0.06), jb, { pos: [-1, -0.55, 1.93], ...o });                    // livery stripe
  for (let i = 0; i < 34; i++) mesh(new RoundedBoxGeometry(0.3, 0.42, 0.05, 2, 0.1), jd, { pos: [-13 + i * 0.74, 0.45, 1.99], ...o });
  for (const x of [-11.5, 4.5]) mesh(new RoundedBoxGeometry(0.85, 1.9, 0.05, 2, 0.12), jg, { pos: [x, -0.1, 1.99], ...o }); // doors
  mesh(new THREE.SphereGeometry(1.0, 20, 12), jd, { pos: [-16.6, 0.62, 0], scale: [1.25, 0.42, 1.25], ...o });      // cockpit glass
  const fin = new THREE.Shape(); fin.moveTo(0, 0); fin.lineTo(6.5, 0); fin.lineTo(8.6, 7.6); fin.lineTo(6.4, 7.6); fin.closePath();
  mesh(new THREE.ExtrudeGeometry(fin, { depth: 0.3, bevelEnabled: true, bevelSize: 0.08, bevelThickness: 0.08 }), jb, { pos: [10.5, 1.2, -0.15], ...o });
  const stab = new THREE.Shape(); stab.moveTo(0, 0); stab.lineTo(3.2, 0); stab.lineTo(4.8, 5.4); stab.lineTo(3.6, 5.4); stab.closePath();
  mesh(new THREE.ExtrudeGeometry(stab, { depth: 0.2, bevelEnabled: false }), jw, { pos: [13.2, 0.5, 0.6], rot: [Math.PI / 2, 0, 0], ...o });
  const wing = new THREE.Shape(); wing.moveTo(0, 0); wing.lineTo(6.5, 0); wing.lineTo(11.5, 17); wing.lineTo(9.8, 17); wing.closePath();
  mesh(new THREE.ExtrudeGeometry(wing, { depth: 0.4, bevelEnabled: true, bevelSize: 0.1, bevelThickness: 0.1 }), jg, { pos: [-4.5, -1.0, 1.4], rot: [Math.PI / 2 - 0.07, 0, 0], ...o });
  // engine under the near wing
  const eng = new THREE.Group(); eng.position.set(-2.6, -2.3, 6.4); jet.add(eng);
  mesh(lathe([[0.95, -1.9], [1.12, -1.2], [1.1, 0.6], [0.75, 1.9]], 32, 24), jw, { rot: [0, 0, -Math.PI / 2], cast: false, receive: false, parent: eng });
  mesh(new THREE.CircleGeometry(0.93, 32), jd, { pos: [-1.88, 0, 0], rot: [0, -Math.PI / 2, 0], cast: false, receive: false, parent: eng });
  mesh(new THREE.BoxGeometry(2.2, 0.9, 0.25), jg, { pos: [0.2, 1.2, 0], cast: false, receive: false, parent: eng });
  // landing gear
  for (const [x, z] of [[-13.5, 0], [0.5, 2.2], [0.5, -2.2]]) {
    mesh(new THREE.CylinderGeometry(0.14, 0.14, 2.6, 10), jg, { pos: [x, -3.1, z], ...o });
    mesh(new THREE.CylinderGeometry(0.6, 0.6, 0.7, 20), jd, { pos: [x, -4.0, z], rot: [Math.PI / 2, 0, 0], ...o });
  }
  // soft clouds
  const cloud = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.75, fog: false, depthWrite: false });
  for (const [x, y, sx] of [[-60, 34, 30], [-20, 42, 22], [30, 30, 34], [70, 40, 26], [5, 52, 18]])
    for (let k = 0; k < 4; k++) mesh(new THREE.SphereGeometry(1, 20, 12), cloud, { pos: [x + k * sx * 0.32 - sx * 0.5, y + (k % 2) * 1.6, -146], scale: [sx * 0.3, 3.2 + (k % 3), 1], cast: false, receive: false, parent: g });

  // ceiling with linear lights, columns
  mesh(new THREE.PlaneGeometry(80, 40), std(0xe9ebee, 0.9), { pos: [0, 6.6, 10], rot: [Math.PI / 2, 0, 0], cast: false, parent: g });
  const lm = basic(0xffffff); lm.color.multiplyScalar(5);
  for (const z of [-3.5, 0.5, 4.5]) mesh(new THREE.BoxGeometry(44, 0.04, 0.16), lm, { pos: [0, 6.56, z], cast: false, receive: false, parent: g });
  for (const x of [-9.2, 6.4]) mesh(new THREE.CylinderGeometry(0.32, 0.32, 6.6, 40), std(0xe4e6ea, 0.4), { pos: [x, 3.3, -5.4], parent: g });

  // seating
  const seatMat = std(0x243654, 0.6), chrome = std(0xc9cdd2, 0.25, 0.95);
  function bench(x0, z, seats, face = 1) {
    const b = new THREE.Group(); b.position.set(x0, 0, z); b.rotation.y = face > 0 ? 0 : Math.PI; g.add(b);
    const w = seats * 0.6;
    mesh(new THREE.BoxGeometry(w, 0.05, 0.07), chrome, { pos: [w / 2 - 0.3, 0.36, 0], parent: b });
    for (const x of [0, w - 0.6]) { mesh(new THREE.BoxGeometry(0.05, 0.36, 0.05), chrome, { pos: [x, 0.18, 0], parent: b }); mesh(new THREE.BoxGeometry(0.06, 0.03, 0.56), chrome, { pos: [x, 0.015, 0.02], parent: b }); }
    for (let i = 0; i < seats; i++) {
      mesh(new RoundedBoxGeometry(0.54, 0.09, 0.5, 4, 0.04), seatMat, { pos: [i * 0.6, 0.44, 0.06], parent: b });
      mesh(new RoundedBoxGeometry(0.54, 0.52, 0.08, 4, 0.035), seatMat, { pos: [i * 0.6, 0.76, -0.2], rot: [-0.16, 0, 0], parent: b });
      if (i < seats - 1) mesh(new RoundedBoxGeometry(0.04, 0.03, 0.4, 2, 0.012), chrome, { pos: [i * 0.6 + 0.3, 0.62, 0.06], parent: b });
    }
    return b;
  }
  bench(-8.2, -3.4, 5); bench(-4.4, -3.4, 5); bench(4.4, -3.4, 5);
  bench(-5.4, -4.5, 5, -1); bench(-1.6, -4.5, 5, -1);
  const sit = (x, z, opts) => { const f = createFigure({ sit: true, ...opts }); f.root.position.set(x, 0, z + 0.08); g.add(f.root); return f; };
  sit(-7.0, -3.4, { top: 0x8a5a44, legs: 0x2a2f38, hair: 0x3b2a1c });
  sit(-3.8, -3.4, { top: 0xd9c9a8, legs: 0x3a4a66, hair: 0x101010, skin: 0xa9795a, height: 1.62, hairStyle: 'bun' });
  sit(5.6, -3.4, { top: 0x5a6f8c, legs: 0x22262e, hair: 0x7a5a3a });
  const sc0 = createSuitcase(0x7a7f87); sc0.position.set(-6.3, 0, -2.95); sc0.rotation.y = 0.3; g.add(sc0);

  // gate podium
  const veneer = std(0x8a6a4a, 0.5), white = std(0xf1f2f4, 0.35);
  mesh(new RoundedBoxGeometry(1.5, 1.06, 0.62, 3, 0.03), veneer, { pos: [2.55, 0.53, 0.5], parent: g });
  mesh(new RoundedBoxGeometry(1.58, 0.045, 0.7, 2, 0.015), white, { pos: [2.55, 1.08, 0.5], parent: g });
  mesh(new THREE.BoxGeometry(1.5, 0.16, 0.012), std(0x2f6fed, 0.4), { pos: [2.55, 0.86, 0.19], parent: g });
  // hanging gate sign
  const sign = canvasTex(1024, 320);
  sign.ctx.fillStyle = '#0d1626'; sign.ctx.fillRect(0, 0, 1024, 320);
  sign.ctx.fillStyle = '#f2b544'; roundRect(sign.ctx, 40, 50, 300, 220, 24); sign.ctx.fill();
  sign.ctx.fillStyle = '#0d1626'; sign.ctx.font = font(800, 150); sign.ctx.textAlign = 'center'; sign.ctx.textBaseline = 'middle'; sign.ctx.fillText('B12', 190, 168);
  sign.ctx.textAlign = 'left'; sign.ctx.fillStyle = '#fff'; sign.ctx.font = font(700, 76); sign.ctx.fillText('Dallas DFW', 390, 118);
  sign.ctx.fillStyle = '#9fd9b5'; sign.ctx.font = font(600, 56); sign.ctx.fillText('Boarding · 4:10 PM', 390, 214);
  sign.tex.needsUpdate = true;
  const sg2 = new THREE.Group(); sg2.position.set(3.1, 3.1, -1.6); sg2.rotation.y = -0.25; g.add(sg2);
  mesh(new RoundedBoxGeometry(2.3, 0.74, 0.1, 2, 0.02), std(0x0d1626, 0.4), { parent: sg2 });
  mesh(new THREE.PlaneGeometry(2.24, 0.7), new THREE.MeshBasicMaterial({ map: sign.tex, toneMapped: false }), { pos: [0, 0, 0.052], cast: false, parent: sg2 });
  for (const x of [-0.9, 0.9]) mesh(new THREE.CylinderGeometry(0.012, 0.012, 3.2, 8), chrome, { pos: [x, 1.95, 0], parent: sg2 });
  // queue stanchions
  for (const x of [-4.6, -2.4, -0.4]) {
    mesh(new THREE.CylinderGeometry(0.16, 0.17, 0.03, 32), chrome, { pos: [x, 0.015, 0.55], parent: g });
    mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.95, 16), chrome, { pos: [x, 0.49, 0.55], parent: g });
  }
  mesh(new THREE.BoxGeometry(4.2, 0.05, 0.006), std(0x2f6fed, 0.7), { pos: [-2.5, 0.9, 0.55], parent: g });

  const tech = addStationTech(g);

  // boarding line
  const q1 = createFigure({ top: 0xb9cbe0, legs: 0x2b2f38, shoes: 0x2a2623, hair: 0x2b211c, height: 1.8, style: 'blazer', jacket: 0x3a4152, tucked: true }); q1.root.position.set(-3.0, 0, -0.25); q1.root.rotation.y = 1.5; g.add(q1.root);
  const s1 = createSuitcase(0x1f2630); s1.position.set(-2.95, 0, 0.2); s1.rotation.y = 1.5; g.add(s1);
  const q2 = createFigure({ top: 0xa9705c, legs: 0x39435a, hair: 0x8a6a45, height: 1.66, hairStyle: 'bob', style: 'tee' }); q2.root.position.set(-4.9, 0, -0.3); q2.root.rotation.y = 1.7; g.add(q2.root);
  const s2 = createSuitcase(0xb3261e); s2.position.set(-4.3, 0, -0.55); s2.rotation.y = 1.2; g.add(s2);
  const bag = createSuitcase(0x2a63c6); bag.position.set(1.42, 0, -0.78); bag.rotation.y = 0.9; g.add(bag);

  // lighting: low sun through the glass + soft interior fill
  const hemi = new THREE.HemisphereLight(0xeaf2ff, 0x55607a, 0.5); g.add(hemi);
  const sun = new THREE.DirectionalLight(0xffe2bd, 1.7); sun.position.set(-7, 8.5, -13); sun.target.position.set(0.5, 0, 0); g.add(sun, sun.target);
  setupShadow(sun, 11);
  const fill = new THREE.DirectionalLight(0xffffff, 0.7); fill.position.set(3, 5, 8); g.add(fill);

  return { group: g, ...tech, bag, background: 0xcfe2f6, fog: null, env: 0.45,
    pos: ['BOARDING', 'Group 6'], posDone: ['BOARDING', 'Priority'] };
}
