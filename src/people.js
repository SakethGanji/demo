import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { lathe, mesh } from './util.js';

const matCache = new Map();
const matte = hex => {
  if (!matCache.has(hex)) matCache.set(hex, new THREE.MeshStandardMaterial({ color: hex, roughness: 0.78 }));
  return matCache.get(hex);
};

/* Stylised, faceless figure. Front is +Z, origin on the floor.
   opts: top, legs, skin, hair, shoes (hex colours), height (m), sit (bool), phone (bool) */
export function createFigure(opts = {}) {
  const o = { top: 0xc8553a, legs: 0x1f2a3d, skin: 0xd8b095, hair: 0x2b211c, shoes: 0xf2f2f0, height: 1.72, sit: false, ...opts };
  const root = new THREE.Group();
  const g = new THREE.Group(); root.add(g);
  g.scale.setScalar(o.height / 1.72);
  const top = matte(o.top), legs = matte(o.legs), skin = matte(o.skin), hair = matte(o.hair), shoes = matte(o.shoes);

  const hipY = o.sit ? 0.5 : 0.9;
  const upper = new THREE.Group(); upper.position.y = hipY - 0.9; g.add(upper);

  // legs
  for (const s of [-1, 1]) {
    const hip = new THREE.Group(); hip.position.set(s * 0.085, hipY, 0); g.add(hip);
    mesh(new THREE.CapsuleGeometry(0.074, 0.3, 8, 20), legs, { pos: [0, -0.21, 0], parent: hip });
    const knee = new THREE.Group(); knee.position.y = -0.43; hip.add(knee);
    mesh(new THREE.CapsuleGeometry(0.06, 0.3, 8, 20), legs, { pos: [0, -0.2, 0], parent: knee });
    mesh(new RoundedBoxGeometry(0.1, 0.075, 0.25, 3, 0.035), shoes, { pos: [0, -0.43, 0.05], parent: knee });
    if (o.sit) { hip.rotation.x = -Math.PI / 2 + 0.06; knee.rotation.x = Math.PI / 2 - 0.02; }
  }

  // torso, neck, head
  mesh(lathe([[0.02, 0.86], [0.15, 0.88], [0.162, 0.96], [0.148, 1.1], [0.168, 1.28], [0.178, 1.38], [0.14, 1.44], [0.06, 1.47]], 48), top,
    { scale: [1, 1, 0.68], parent: upper });
  mesh(new THREE.CylinderGeometry(0.047, 0.052, 0.09, 24), skin, { pos: [0, 1.49, 0], parent: upper });
  const head = new THREE.Group(); head.position.set(0, 1.52, 0); upper.add(head);
  mesh(new THREE.SphereGeometry(0.108, 40, 32), skin, { pos: [0, 0.1, 0.005], scale: [0.93, 1.13, 1], parent: head });
  mesh(new THREE.SphereGeometry(0.113, 40, 24, 0, Math.PI * 2, 0, Math.PI * 0.52), hair, { pos: [0, 0.112, -0.012], scale: [0.95, 1.1, 1.03], rot: [-0.32, 0, 0], parent: head });

  // arms
  const arms = {};
  for (const [name, s] of [['L', -1], ['R', 1]]) {
    const shoulder = new THREE.Group(); shoulder.position.set(s * 0.196, 1.385, 0); upper.add(shoulder);
    mesh(new THREE.SphereGeometry(0.058, 24, 16), top, { parent: shoulder });
    mesh(new THREE.CapsuleGeometry(0.047, 0.2, 8, 20), top, { pos: [0, -0.15, 0], parent: shoulder });
    const elbow = new THREE.Group(); elbow.position.y = -0.29; shoulder.add(elbow);
    mesh(new THREE.SphereGeometry(0.046, 20, 16), top, { parent: elbow });
    mesh(new THREE.CapsuleGeometry(0.042, 0.18, 8, 20), top, { pos: [0, -0.12, 0], parent: elbow });
    const hand = mesh(new THREE.SphereGeometry(0.043, 20, 16), skin, { pos: [0, -0.275, 0], scale: [0.8, 1.15, 1], parent: elbow });
    shoulder.rotation.set(o.sit ? -0.5 : 0.04, 0, s * 0.1);
    elbow.rotation.x = o.sit ? -0.7 : -0.12;
    arms[name] = { shoulder, elbow, hand, side: s };
  }

  // optional phone in the right hand (screen faces the holder)
  let phone = null;
  if (o.phone) {
    phone = new THREE.Group(); phone.position.set(0, -0.33, 0.03); arms.R.elbow.add(phone);
    mesh(new RoundedBoxGeometry(0.074, 0.15, 0.009, 3, 0.004), new THREE.MeshPhysicalMaterial({ color: 0x0c0f14, roughness: 0.2, clearcoat: 1 }), { parent: phone });
    mesh(new THREE.PlaneGeometry(0.066, 0.14), new THREE.MeshBasicMaterial({ color: 0xbcd6ff, toneMapped: false }), { pos: [0, 0, 0.0052], parent: phone, cast: false });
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
