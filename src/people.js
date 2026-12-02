import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { lathe, mesh } from './util.js';

const matCache = new Map();
const matte = hex => {
  if (!matCache.has(hex)) matCache.set(hex, new THREE.MeshStandardMaterial({ color: hex, roughness: 0.88 }));
  return matCache.get(hex);
};

// tapered limb segment hanging down from the origin, rounded at both ends
function limb(r0, r1, len, mat, parent) {
  mesh(new THREE.CylinderGeometry(r0, r1, len, 24, 1, true), mat, { pos: [0, -len / 2, 0], parent });
  mesh(new THREE.SphereGeometry(r0, 24, 16), mat, { parent });
  mesh(new THREE.SphereGeometry(r1, 24, 16), mat, { pos: [0, -len, 0], parent });
}

/* Stylised figure. Front is +Z, origin on the floor.
   opts: top, legs, skin, hair, shoes (hex colours), height (m), sit, phone, hairStyle ('short' | 'bob' | 'bun'),
   style ('tee' | 'polo' | 'shirt' | 'blazer'), jacket (blazer colour), tucked (shirt tucked in, with a belt) */
export function createFigure(opts = {}) {
  const o = { top: 0xb9604a, legs: 0x1f2a3d, skin: 0xd8ac8e, hair: 0x2b211c, shoes: 0xecebe7, height: 1.72, sit: false, hairStyle: 'short', style: 'shirt', jacket: 0x2b3550, tucked: false, ...opts };
  const root = new THREE.Group();
  const g = new THREE.Group(); root.add(g);
  g.scale.setScalar(o.height / 1.72);
  const top = matte(o.top), legs = matte(o.legs), hair = matte(o.hair), shoes = matte(o.shoes), sole = matte(0x2a2a2c);
  const skinKey = 'skin' + o.skin;
  if (!matCache.has(skinKey)) matCache.set(skinKey, new THREE.MeshPhysicalMaterial({ color: o.skin, roughness: 0.55, sheen: 0.4, sheenRoughness: 0.5, sheenColor: 0xffc4a8 }));
  const skin = matCache.get(skinKey);
  const dark = matte(0x1a1512);
  const blazer = o.style === 'blazer', shortSleeve = o.style === 'tee' || o.style === 'polo';
  const coat = blazer ? new THREE.MeshStandardMaterial({ color: o.jacket, roughness: 0.8, side: THREE.DoubleSide }) : null;
  const trim = matte(new THREE.Color(o.top).multiplyScalar(0.82).getHex());

  const hipY = o.sit ? 0.5 : 0.92;
  const upper = new THREE.Group(); upper.position.y = hipY - 0.92; g.add(upper);
  const ZS = 0.68;                                   // torso depth relative to width

  // legs: straight-cut trousers with a hem
  for (const s of [-1, 1]) {
    const hip = new THREE.Group(); hip.position.set(s * 0.078, hipY, 0); g.add(hip);
    limb(0.076, 0.07, 0.43, legs, hip);
    const knee = new THREE.Group(); knee.position.y = -0.43; hip.add(knee);
    limb(0.07, 0.06, 0.4, legs, knee);
    mesh(new THREE.CylinderGeometry(0.064, 0.066, 0.05, 24), legs, { pos: [0, -0.405, 0], parent: knee });
    mesh(new RoundedBoxGeometry(0.1, 0.075, 0.26, 4, 0.036), shoes, { pos: [0, -0.445, 0.05], parent: knee });
    mesh(new RoundedBoxGeometry(0.104, 0.022, 0.265, 2, 0.01), sole, { pos: [0, -0.478, 0.05], parent: knee });
    if (o.sit) { hip.rotation.x = -Math.PI / 2 + 0.06; knee.rotation.x = Math.PI / 2 - 0.02; }
    else hip.rotation.z = s * 0.02;
  }
  // pelvis in the trouser colour, so the shirt hem sits cleanly over it
  mesh(lathe([[0.02, 0.8], [0.12, 0.81], [0.15, 0.86], [0.15, 0.95], [0.145, 1.0]], 56, 20), legs, { scale: [1, 1, ZS], parent: upper });

  // shirt body
  const hem = o.tucked ? [[0.155, 0.995], [0.153, 1.06]] : [[0.178, 0.865], [0.176, 0.93], [0.168, 1.02]];
  mesh(lathe([...hem, [0.153, 1.13], [0.162, 1.26], [0.174, 1.37], [0.156, 1.435], [0.09, 1.475], [0.05, 1.485]], 56), top, { scale: [1, 1, ZS], parent: upper });
  if (!o.tucked) mesh(new THREE.TorusGeometry(0.1775, 0.004, 8, 56), trim, { pos: [0, 0.867, 0], rot: [Math.PI / 2, 0, 0], scale: [1, ZS, 1.4], parent: upper });
  if (o.tucked) {
    mesh(new THREE.TorusGeometry(0.155, 0.012, 10, 56), matte(0x3a2a20), { pos: [0, 1.0, 0], rot: [Math.PI / 2, 0, 0], scale: [1, ZS, 1.5], parent: upper });
    mesh(new RoundedBoxGeometry(0.036, 0.03, 0.01, 2, 0.004), new THREE.MeshStandardMaterial({ color: 0xc9c2ae, roughness: 0.35, metalness: 0.8 }), { pos: [0, 1.0, 0.153 * ZS + 0.01], parent: upper });
  }
  // neck
  mesh(new THREE.CylinderGeometry(0.05, 0.058, 0.11, 24), skin, { pos: [0, 1.5, 0], parent: upper });
  if (o.style === 'tee') mesh(new THREE.TorusGeometry(0.06, 0.012, 10, 32), trim, { pos: [0, 1.476, 0.002], rot: [Math.PI / 2 + 0.12, 0, 0], scale: [1, 0.86, 1], parent: upper });
  else {
    // fold-down collar and buttons
    mesh(new THREE.TorusGeometry(0.06, 0.013, 10, 32), top, { pos: [0, 1.482, -0.004], rot: [Math.PI / 2 + 0.1, 0, 0], scale: [1, 0.86, 1.5], parent: upper });
    for (const s of [-1, 1]) mesh(new RoundedBoxGeometry(0.052, 0.036, 0.008, 2, 0.003), top, { pos: [s * 0.032, 1.462, 0.058], rot: [-0.55, s * 0.5, s * 0.55], parent: upper });
    const front = y => (y > 1.37 ? 0.168 : y > 1.26 ? 0.162 + (y - 1.26) * 0.11 : y > 1.13 ? 0.153 + (y - 1.13) * 0.07 : 0.158) * ZS;
    const ys = o.style === 'polo' ? [1.41, 1.36] : [1.4, 1.32, 1.24, 1.16, 1.08];
    for (const y of ys) mesh(new THREE.SphereGeometry(0.006, 10, 8), matte(0xf2efe6), { pos: [0, y, front(y) + 0.001], scale: [1, 1, 0.5], parent: upper, cast: false });
    if (o.style !== 'polo') mesh(new THREE.BoxGeometry(0.003, 0.36, 0.003), trim, { pos: [0.012, 1.23, front(1.23) - 0.002], parent: upper, cast: false });
  }
  if (blazer) {
    // open-front jacket: a slightly larger shell with a gap down the front, plus lapels
    const gap = 0.62, pts = [[0.192, 0.84], [0.188, 1.0], [0.168, 1.13], [0.176, 1.26], [0.188, 1.37], [0.17, 1.44], [0.1, 1.482], [0.066, 1.492]];
    const curve = new THREE.SplineCurve(pts.map(q => new THREE.Vector2(q[0], q[1])));
    mesh(new THREE.LatheGeometry(curve.getPoints(40), 56, gap / 2, Math.PI * 2 - gap), coat, { scale: [1, 1, ZS + 0.02], parent: upper });
    const lap = matte(new THREE.Color(o.jacket).multiplyScalar(1.25).getHex());
    for (const s of [-1, 1]) {
      mesh(new RoundedBoxGeometry(0.05, 0.27, 0.008, 2, 0.003), lap, { pos: [s * 0.064, 1.31, 0.112], rot: [-0.1, s * 0.45, s * 0.2], parent: upper });
    }
  }

  // head (slightly large for a friendlier, less mannequin-like read)
  const head = new THREE.Group(); head.position.set(0, 1.54, 0); head.scale.setScalar(1.1); upper.add(head);
  // one smooth egg shape: the lower half tapers into the chin (no separate jaw piece)
  const skull = new THREE.SphereGeometry(0.106, 48, 36), sp = skull.attributes.position;
  for (let i = 0; i < sp.count; i++) {
    const y = sp.getY(i); if (y >= 0) continue;
    const k = Math.pow(-y / 0.106, 1.6);
    sp.setXYZ(i, sp.getX(i) * (1 - 0.3 * k), y * 1.12, sp.getZ(i) * (1 - 0.2 * k) + 0.006 * k);
  }
  mesh(skull, skin, { pos: [0, 0.1, 0.004], scale: [0.92, 1.14, 1], parent: head });
  const white = new THREE.MeshBasicMaterial({ color: 0xffffff });
  for (const s of [-1, 1]) {
    mesh(new THREE.SphereGeometry(0.022, 16, 12), skin, { pos: [s * 0.098, 0.09, -0.005], scale: [0.5, 1, 0.8], parent: head });  // ears
    mesh(new THREE.SphereGeometry(0.0125, 16, 12), dark, { pos: [s * 0.037, 0.106, 0.096], scale: [1, 1.2, 0.5], parent: head, cast: false }); // eyes
    mesh(new THREE.SphereGeometry(0.0032, 8, 6), white, { pos: [s * 0.037 + 0.004, 0.111, 0.1025], parent: head, cast: false });
    mesh(new THREE.BoxGeometry(0.032, 0.006, 0.006), hair, { pos: [s * 0.038, 0.135, 0.097], rot: [0, 0, -s * 0.1], parent: head, cast: false }); // brows
  }
  mesh(new THREE.SphereGeometry(0.014, 16, 12), skin, { pos: [0, 0.078, 0.108], scale: [0.9, 1.3, 1], parent: head, cast: false });  // nose
  const arc = Math.PI * 0.62;                                                                                                    // gentle smile
  mesh(new THREE.TorusGeometry(0.026, 0.0032, 6, 20, arc), matte(0x8a4f47), { pos: [0, 0.068, 0.1005], scale: [1, 1, 0.5], rot: [-0.18, 0, -Math.PI / 2 - arc / 2], parent: head, cast: false });
  // hair
  mesh(new THREE.SphereGeometry(0.112, 48, 24, 0, Math.PI * 2, 0, Math.PI * 0.5), hair, { pos: [0, 0.118, -0.012], scale: [0.95, 1.1, 1.04], rot: [-0.34, 0, 0], parent: head });
  mesh(new THREE.SphereGeometry(0.109, 40, 24, 0, Math.PI * 2, 0, Math.PI * 0.6), hair, { pos: [0, 0.104, -0.02], scale: [0.96, 1.1, 0.98], rot: [-0.62, 0, 0], parent: head });
  if (o.hairStyle === 'bob') mesh(new THREE.SphereGeometry(0.118, 40, 24, 0, Math.PI * 2, 0, Math.PI * 0.74), hair, { pos: [0, 0.1, -0.03], scale: [0.98, 1.2, 0.9], rot: [-0.2, 0, 0], parent: head });
  if (o.hairStyle === 'bun') mesh(new THREE.SphereGeometry(0.046, 24, 16), hair, { pos: [0, 0.2, -0.09], parent: head });

  // arms
  const sleeve = blazer ? matte(o.jacket) : top;
  const arms = {};
  for (const [name, s] of [['L', -1], ['R', 1]]) {
    const shoulder = new THREE.Group(); shoulder.position.set(s * 0.192, 1.385, 0); upper.add(shoulder);
    if (shortSleeve) {
      limb(0.046, 0.041, 0.29, skin, shoulder);
      mesh(new THREE.SphereGeometry(0.059, 24, 16), top, { parent: shoulder });
      mesh(new THREE.CylinderGeometry(0.059, 0.056, 0.17, 24), top, { pos: [0, -0.085, 0], parent: shoulder });
      mesh(new THREE.CylinderGeometry(0.0575, 0.0575, 0.014, 24), trim, { pos: [0, -0.168, 0], parent: shoulder });
    } else limb(blazer ? 0.06 : 0.056, blazer ? 0.05 : 0.046, 0.29, sleeve, shoulder);
    const elbow = new THREE.Group(); elbow.position.y = -0.29; shoulder.add(elbow);
    if (shortSleeve) limb(0.041, 0.032, 0.235, skin, elbow);
    else {
      limb(blazer ? 0.05 : 0.046, blazer ? 0.042 : 0.037, 0.235, sleeve, elbow);
      mesh(new THREE.CylinderGeometry(blazer ? 0.044 : 0.04, blazer ? 0.044 : 0.04, 0.026, 20), blazer ? sleeve : trim, { pos: [0, -0.232, 0], parent: elbow });               // cuff
      if (blazer) mesh(new THREE.CylinderGeometry(0.037, 0.037, 0.02, 20), top, { pos: [0, -0.252, 0], parent: elbow });
    }
    const hand = mesh(new THREE.SphereGeometry(0.04, 24, 16), skin, { pos: [0, -0.285, 0], scale: [0.7, 1.05, 0.95], parent: elbow });
    mesh(new RoundedBoxGeometry(0.03, 0.055, 0.062, 3, 0.013), skin, { pos: [0, -0.325, 0.004], parent: elbow });               // fingers
    mesh(new THREE.SphereGeometry(0.014, 12, 10), skin, { pos: [0, -0.285, 0.036], scale: [0.9, 1.7, 1], parent: elbow });     // thumb
    shoulder.rotation.set(o.sit ? -0.5 : 0.04, 0, s * 0.1);
    elbow.rotation.x = o.sit ? -0.7 : -0.12;
    arms[name] = { shoulder, elbow, hand, side: s };
  }

  // optional phone in the right hand (screen faces the holder)
  let phone = null;
  if (o.phone) {
    phone = new THREE.Group(); phone.position.set(0, -0.335, 0.04); arms.R.elbow.add(phone);
    mesh(new RoundedBoxGeometry(0.074, 0.15, 0.009, 3, 0.004), new THREE.MeshPhysicalMaterial({ color: 0x0c0f14, roughness: 0.2, clearcoat: 1 }), { parent: phone });
    mesh(new THREE.PlaneGeometry(0.066, 0.14), new THREE.MeshBasicMaterial({ color: 0xbcd6ff }), { pos: [0, 0, 0.0052], parent: phone, cast: false });
  }

  return { root, upper, head, arms, phone };
}

export function createSuitcase(color = 0x2a63c6) {
  const g = new THREE.Group();
  const shell = new THREE.MeshPhysicalMaterial({ color, roughness: 0.38, clearcoat: 0.6, clearcoatRoughness: 0.3 });
  const dark = new THREE.MeshStandardMaterial({ color: 0x1a1d22, roughness: 0.6, metalness: 0.3 });
  mesh(new RoundedBoxGeometry(0.4, 0.58, 0.25, 5, 0.05), shell, { pos: [0, 0.37, 0], parent: g });
  for (const x of [-0.11, 0, 0.11]) mesh(new RoundedBoxGeometry(0.018, 0.5, 0.262, 2, 0.008), shell, { pos: [x, 0.37, 0], parent: g });
  for (const x of [-0.15, 0.15]) for (const z of [-0.08, 0.08]) mesh(new THREE.SphereGeometry(0.032, 16, 12), dark, { pos: [x, 0.035, z], parent: g });
  for (const x of [-0.09, 0.09]) mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.36, 10), dark, { pos: [x, 0.82, -0.07], parent: g });
  mesh(new RoundedBoxGeometry(0.22, 0.03, 0.03, 2, 0.012), dark, { pos: [0, 1.0, -0.07], parent: g });
  return g;
}

export function createCart() {
  const g = new THREE.Group();
  const steel = new THREE.MeshStandardMaterial({ color: 0xb9bec6, roughness: 0.3, metalness: 0.9 });
  const dark = new THREE.MeshStandardMaterial({ color: 0x1a1d22, roughness: 0.7 });
  const red = new THREE.MeshStandardMaterial({ color: 0xb3261e, roughness: 0.5 });
  const bar = (len, pos, rot = [0, 0, 0], r = 0.008) => mesh(new THREE.CylinderGeometry(r, r, len, 8), steel, { pos, rot, parent: g });
  const L = 0.86, W = 0.52, y0 = 0.5, y1 = 0.98;        // basket runs along X
  // rims
  for (const y of [y0, y1]) {
    const thick = y === y1 ? 0.013 : 0.009;
    bar(L, [0, y, -W / 2], [0, 0, Math.PI / 2], thick); bar(L, [0, y, W / 2], [0, 0, Math.PI / 2], thick);
    bar(W, [-L / 2, y, 0], [Math.PI / 2, 0, 0], thick); bar(W, [L / 2, y, 0], [Math.PI / 2, 0, 0], thick);
  }
  // wire sides
  for (let i = 0; i <= 12; i++) { const x = -L / 2 + (L * i) / 12; bar(y1 - y0, [x, (y0 + y1) / 2, -W / 2], [0, 0, 0], 0.004); bar(y1 - y0, [x, (y0 + y1) / 2, W / 2], [0, 0, 0], 0.004); }
  for (let i = 0; i <= 7; i++) { const z = -W / 2 + (W * i) / 7; bar(y1 - y0, [-L / 2, (y0 + y1) / 2, z], [0, 0, 0], 0.004); bar(y1 - y0, [L / 2, (y0 + y1) / 2, z], [0, 0, 0], 0.004); bar(L, [0, y0, z], [0, 0, Math.PI / 2], 0.004); }
  for (const y of [0.66, 0.82]) { bar(L, [0, y, -W / 2], [0, 0, Math.PI / 2], 0.004); bar(L, [0, y, W / 2], [0, 0, Math.PI / 2], 0.004); bar(W, [L / 2, y, 0], [Math.PI / 2, 0, 0], 0.004); bar(W, [-L / 2, y, 0], [Math.PI / 2, 0, 0], 0.004); }
  // chassis and wheels
  for (const z of [-W / 2 + 0.03, W / 2 - 0.03]) {
    bar(L + 0.05, [0, 0.16, z], [0, 0, Math.PI / 2], 0.012);
    bar(0.38, [-L / 2 + 0.05, 0.33, z], [0, 0, 0.12], 0.011);
    bar(0.62, [-L / 2 - 0.06, 0.82, z], [0, 0, 0.3], 0.011);
    for (const x of [-L / 2 + 0.06, L / 2 - 0.04]) mesh(new THREE.CylinderGeometry(0.055, 0.055, 0.03, 20), dark, { pos: [x, 0.055, z], rot: [Math.PI / 2, 0, 0], parent: g });
    for (const x of [-L / 2 + 0.06, L / 2 - 0.04]) bar(0.1, [x, 0.11, z], [0, 0, 0], 0.008);
  }
  mesh(new THREE.CylinderGeometry(0.017, 0.017, W, 12), red, { pos: [-L / 2 - 0.15, 1.11, 0], rot: [Math.PI / 2, 0, 0], parent: g });
  // groceries
  const card = new THREE.MeshStandardMaterial({ color: 0xb98d5e, roughness: 0.9 });
  const blue = new THREE.MeshStandardMaterial({ color: 0x3f6fb5, roughness: 0.6 });
  const white = new THREE.MeshStandardMaterial({ color: 0xeef0f2, roughness: 0.5 });
  mesh(new THREE.BoxGeometry(0.36, 0.34, 0.42), card, { pos: [-0.2, y0 + 0.18, 0], parent: g });
  mesh(new THREE.BoxGeometry(0.34, 0.5, 0.3), card, { pos: [0.2, y0 + 0.26, -0.06], rot: [0, 0.1, 0], parent: g });
  mesh(new THREE.BoxGeometry(0.3, 0.22, 0.26), blue, { pos: [-0.18, y0 + 0.46, 0.04], rot: [0, -0.2, 0], parent: g });
  mesh(new THREE.CylinderGeometry(0.07, 0.07, 0.3, 20), white, { pos: [0.24, y0 + 0.17, 0.17], parent: g });
  return g;
}
