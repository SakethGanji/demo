import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { BokehPass } from 'three/addons/postprocessing/BokehPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { clamp, seg, ease, easeOut, lerp } from './util.js';
import { createRobot } from './robot.js';
import { createFigure } from './people.js';
import { createWarehouse, createAirport, TERMINAL, MONITOR } from './sets.js';

const $ = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
const CAPTURE = params.has('capture');
if (CAPTURE) document.body.classList.add('capture');

/* ---------------- story ---------------- */
const PH = [0, 4, 8, 12.5, 16.5, 20.5, 24];
const DUR = 24;
const STORY = [
  {
    brand: 'Citi × Costco · Concept', card: ['Costco Anywhere', 'Visa Card by Citi'], adLines: ['Cash back on', 'today’s cart'], signLines: ['Cash back', 'on every', 'Costco run'],
    call: 'Costco member? Earn cash back today.', ask: 'How much would I get back on this?', help: 'About 2% here, so roughly $4 on this cart.',
    helpK: 'On this cart', helpH: 'About $4 back\n2% at Costco', kicker: 'Costco Anywhere Visa Card by Citi', offer: 'Apply in\n2 minutes',
    say: 'Want to apply? It takes two minutes.', reply: 'Sure, let’s do it.', scan: 'Scan my screen to apply on your phone.',
    ok: 'You’re approved. It’s in your wallet.', bye: 'Happy shopping!', chip: 'Cash back earned on this basket', chip2: null,
    tag: 'The Costco card by Citi.\nRight where you shop.', end: 'Citi × Costco · partner concept',
    caps: [
      ['A card ambassador where members shop', 'Citi issues the Costco co-brand card. The robot stands on one marked spot and advertises it to members as they pass.'],
      ['Answers card questions on the spot', 'It explains what the card is worth on today’s cart, in plain words. Not interested? Just walk past.'],
      ['Hand-off to the member’s own phone', 'A QR code opens Citi’s secure application. The robot never sees personal details.'],
      ['Decision in seconds, privately', 'Identity, disclosures and consent happen on the phone. The answer shows there only.'],
      ['Use it at this register', 'A digital card lands in the wallet instantly, so the first purchase is the cart already in line.'],
      ['Ready for the next member', 'Every step is measured: questions answered, offers shown, scanned, applied, approved.'],
    ],
  },
  {
    brand: 'Citi × American Airlines · Concept', card: ['Citi / AAdvantage', 'credit card'], adLines: ['Miles on', 'every trip'], signLines: ['Earn miles', 'on every', 'purchase'],
    call: 'Flying American? Earn miles today.', ask: 'What do I get with the card?', help: 'Bonus miles, plus a free first checked bag.',
    helpK: 'Citi / AAdvantage card', helpH: 'Bonus miles\n+ free checked bag', kicker: 'Citi / AAdvantage credit card', offer: 'Apply in\n2 minutes',
    say: 'Want to apply? It takes two minutes.', reply: 'I have 40 minutes. Go on.', scan: 'Scan my screen to apply on your phone.',
    ok: 'You’re approved. Your AAdvantage account is linked.', bye: 'Enjoy your flight!', chip: 'Card linked to AAdvantage', chip2: 'Miles start counting today',
    tag: 'The AAdvantage card by Citi.\nRight where you fly.', end: 'Citi × American Airlines · partner concept',
    caps: [
      ['A card ambassador where travellers wait', 'Citi issues the AAdvantage co-brand cards. The robot stands on one marked spot at the gate and advertises them to travellers.'],
      ['Answers card questions on the spot', 'It explains what the card gives an American flyer, in plain words. Not interested? Just walk past.'],
      ['Hand-off to the traveller’s own phone', 'A QR code opens Citi’s secure application. The robot never sees personal details.'],
      ['Decision in seconds, privately', 'Identity, disclosures and consent happen on the phone. The answer shows there only.'],
      ['Linked before boarding', 'The digital card links to the AAdvantage account, so miles start counting on this trip’s purchases.'],
      ['Ready for the next traveller', 'Every step is measured: questions answered, offers shown, scanned, applied, approved.'],
    ],
  },
];

/* ---------------- renderer ---------------- */
const stage = $('stage');
const renderer = new THREE.WebGLRenderer({ antialias: false, powerPreference: 'high-performance', preserveDrawingBuffer: CAPTURE });
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.VSMShadowMap;
renderer.toneMapping = THREE.NeutralToneMapping;
renderer.toneMappingExposure = 1.0;
stage.prepend(renderer.domElement);

const scene = new THREE.Scene();
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.03).texture;

const camera = new THREE.PerspectiveCamera(30, 16 / 9, 0.1, 400);

const rt = new THREE.WebGLRenderTarget(16, 9, { type: THREE.HalfFloatType, samples: 4 });
const composer = new EffectComposer(renderer, rt);
composer.addPass(new RenderPass(scene, camera));
const gtao = new GTAOPass(scene, camera, 16, 9);
gtao.updateGtaoMaterial({ radius: 0.4, distanceExponent: 1.2, thickness: 1.2, scale: 1.25, samples: 12 });
gtao.blendIntensity = 1;
if (!params.has('noao')) composer.addPass(gtao);
const bokeh = new BokehPass(scene, camera, { focus: 4, aperture: 0.0003, maxblur: 0.0045 });
if (!params.has('nodof')) composer.addPass(bokeh);
const bloom = new UnrealBloomPass(new THREE.Vector2(16, 9), 0.3, 0.6, 2.0);
composer.addPass(bloom);
composer.addPass(new OutputPass());
// final grade: gentle contrast curve, a touch more saturation, warm highlights / cool shadows
composer.addPass(new ShaderPass({
  uniforms: { tDiffuse: { value: null } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  fragmentShader: `uniform sampler2D tDiffuse; varying vec2 vUv;
    void main(){ vec3 x = texture2D(tDiffuse, vUv).rgb;
      x = mix(x, x * x * (3.0 - 2.0 * x), 0.38);
      float l = dot(x, vec3(0.2126, 0.7152, 0.0722));
      x = mix(vec3(l), x, 1.03);
      x += vec3(0.018, 0.004, -0.02) * (l - 0.45);
      gl_FragColor = vec4(clamp(x, 0.0, 1.0), 1.0); }`,
}));

function resize() {
  const w = stage.clientWidth, h = stage.clientHeight;
  const dpr = CAPTURE ? 1 : Math.min(window.devicePixelRatio || 1, 2);
  renderer.setPixelRatio(dpr); renderer.setSize(w, h, false);
  composer.setPixelRatio(dpr); composer.setSize(w, h);
  camera.aspect = w / h; camera.updateProjectionMatrix();
}

/* ---------------- world ---------------- */
const sets = [createWarehouse(), createAirport()];
sets.forEach(s => scene.add(s.group));

const robot = createRobot(); scene.add(robot.root);
const CUST = new THREE.Vector3(1.0, 0, -0.3);
const customers = [
  createFigure({ top: 0x2f6f78, legs: 0xb7a37e, shoes: 0xf1efe9, style: 'polo', phone: true }),
  createFigure({ top: 0xeae4d6, legs: 0x343a46, shoes: 0x2a2623, hair: 0x1c1c1c, skin: 0xb98a68, phone: true, hairStyle: 'bob', style: 'blazer', jacket: 0x2f5d57 }),
];
customers.forEach(c => { c.root.position.copy(CUST); scene.add(c.root); });

const ROBOT_STOP = new THREE.Vector3(-0.2, 0, -1.1);
let drawSign = () => {};
// fixed station: floor mat with a lit ring, and a sign totem behind the robot
{
  const st = new THREE.Group(); st.position.copy(ROBOT_STOP); scene.add(st);
  const dark = new THREE.MeshStandardMaterial({ color: 0x1b2230, roughness: 0.6 });
  const mat = new THREE.Mesh(new THREE.CylinderGeometry(0.62, 0.64, 0.014, 64), dark); mat.position.y = 0.007; mat.receiveShadow = true; st.add(mat);
  const ring = new THREE.Mesh(new THREE.RingGeometry(0.55, 0.575, 64), new THREE.MeshBasicMaterial({ color: new THREE.Color(0.5, 1.1, 2.2) }));
  ring.rotation.x = -Math.PI / 2; ring.position.y = 0.0155; st.add(ring);
  const tot = new THREE.Group(); tot.position.set(-1.15, 0, -0.75); tot.rotation.y = 0.45; st.add(tot);
  const base = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.22, 0.03, 32), dark); base.position.y = 0.015; base.castShadow = true; tot.add(base);
  const post = new THREE.Mesh(new THREE.BoxGeometry(0.05, 1.5, 0.03), dark); post.position.set(0, 0.76, -0.03); post.castShadow = true; tot.add(post);
  const cv = document.createElement('canvas'); cv.width = 512; cv.height = 640; const c = cv.getContext('2d');
  drawSign = S => {
    const gr = c.createLinearGradient(0, 0, 0, 640); gr.addColorStop(0, '#16335f'); gr.addColorStop(1, '#0c1d3a'); c.fillStyle = gr; c.fillRect(0, 0, 512, 640);
    c.textAlign = 'center'; c.fillStyle = '#8fb8ff'; c.font = '700 33px system-ui, sans-serif';
    S.card.forEach((l, i) => c.fillText(l.toUpperCase(), 256, 84 + i * 42));
    c.fillStyle = '#fff'; c.font = '800 80px system-ui, sans-serif'; S.signLines.forEach((l, i) => c.fillText(l, 256, 250 + i * 92));
    c.fillStyle = '#2f6fed'; c.beginPath(); c.roundRect(96, 508, 320, 74, 37); c.fill();
    c.fillStyle = '#fff'; c.font = '700 34px system-ui, sans-serif'; c.fillText('Ask the robot', 256, 557);
    tex.needsUpdate = true;
  };
  const tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  const panel = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.62, 0.025), dark); panel.position.y = 1.55; panel.castShadow = true; tot.add(panel);
  const face = new THREE.Mesh(new THREE.PlaneGeometry(0.47, 0.59), new THREE.MeshBasicMaterial({ map: tex })); face.position.set(0, 1.55, 0.0135); tot.add(face);
}
const FACE_CUST = Math.atan2(CUST.x - ROBOT_STOP.x, CUST.z - ROBOT_STOP.z);
const CUST_FACE_ROBOT = Math.atan2(ROBOT_STOP.x - CUST.x, ROBOT_STOP.z - CUST.z);   // about -2.16

/* ---------------- camera shots ---------------- */
const V = (x, y, z) => new THREE.Vector3(x, y, z);
const SHOTS = [
  { a: V(2.4, 1.95, 4.4), b: V(1.7, 1.75, 3.9), ta: V(-0.9, 0.95, -1.0), tb: V(-0.35, 0.95, -1.0), fov: 31, focus: 'robot' },
  { a: V(2.05, 1.5, 1.75), b: V(1.85, 1.45, 1.5), ta: V(-0.1, 0.93, -1.05), tb: V(-0.12, 0.93, -1.08), fov: 27, focus: 'robot' },
  { a: V(1.35, 1.12, 1.35), b: V(1.1, 1.08, 1.1), ta: V(0.02, 0.88, -0.9), tb: V(0.0, 0.86, -0.95), fov: 25, focus: 'robot' },
  { a: V(0.1, 1.3, 3.9), b: V(0.35, 1.3, 3.5), ta: V(0.4, 0.98, -0.7), tb: V(0.4, 1.0, -0.7), fov: 27, focus: 'robot' },
  { a: V(-1.2, 1.55, 3.0), b: V(-0.9, 1.5, 2.7), ta: V(1.7, 1.2, 0.0), tb: V(1.75, 1.2, 0.0), fov: 30, focus: 'cust' },
  { a: V(-0.2, 1.6, 5.2), b: V(-0.8, 1.55, 4.7), ta: V(-0.7, 0.98, -0.8), tb: V(-1.4, 0.98, -0.8), fov: 30, focus: 'robot' },
];

/* ---------------- overlay helpers ---------------- */
const tmp = new THREE.Vector3();
const easeOutBack = x => 1 + 2.4 * Math.pow(x - 1, 3) + 1.4 * Math.pow(x - 1, 2);
// time-driven pop: fades and scales in at s, fades out before e
function pop(el, world, s, e) {
  const a = seg(t, s, s + 0.2) * (1 - seg(t, e - 0.2, e));
  anchor(el, world, a, 0.8 + 0.2 * easeOutBack(seg(t, s, s + 0.32)));
}
function anchor(el, world, on, scale = 1) {
  if (!on) { el.style.opacity = 0; return; }
  tmp.copy(world).project(camera);
  const w = stage.clientWidth, h = stage.clientHeight;
  const x = clamp((tmp.x * 0.5 + 0.5) * w, w * 0.14, w * 0.86), y = clamp((-tmp.y * 0.5 + 0.5) * h, h * 0.16, h * 0.9);
  el.style.transform = `translate(${x}px, ${y}px) translate(-50%, -100%) scale(${scale})`;
  el.style.opacity = tmp.z < 1 ? on : 0;
}

const stepsEl = $('steps'), fills = [];
for (let i = 0; i < 6; i++) {
  const b = document.createElement('button'); b.setAttribute('aria-label', 'Jump to step ' + (i + 1)); b.innerHTML = '<i><b></b></i>';
  b.onclick = () => { t = PH[i] + 0.02; render(); };
  stepsEl.appendChild(b); fills.push(b.querySelector('b'));
}

/* ---------------- state ---------------- */
let sceneIdx = 0, t = 0, playing = true, last = null, lastCap = -1, lastBubble = ['', ''];
if (matchMedia('(prefers-reduced-motion: reduce)').matches && !CAPTURE) { playing = false; t = 9.5; }

function setScene(i) {
  sceneIdx = i;
  sets.forEach((s, k) => (s.group.visible = k === i));
  customers.forEach((c, k) => (c.root.visible = k === i));
  const s = sets[i];
  scene.background = new THREE.Color(s.background);
  scene.fog = s.fog ? new THREE.Fog(...s.fog) : null;
  scene.environmentIntensity = s.env;
  $('tab-0').setAttribute('aria-selected', i === 0); $('tab-1').setAttribute('aria-selected', i === 1);
  $('endS').textContent = STORY[i].end; $('endT').textContent = STORY[i].tag; drawSign(STORY[i]); $('brandT').textContent = STORY[i].brand;
  $('chip').textContent = STORY[i].chip; $('chip2').textContent = STORY[i].chip2 || '';
  lastCap = -1;
}

const Q = { rest: new THREE.Quaternion(), hold: new THREE.Quaternion(), tap: new THREE.Quaternion(), out: new THREE.Quaternion() };
const E = new THREE.Euler(), DOWN = new THREE.Vector3(0, -1, 0), v1 = new THREE.Vector3(), v2 = new THREE.Vector3();
const headPos = new THREE.Vector3(), custHead = new THREE.Vector3(), chipPos = new THREE.Vector3(), bagPos = new THREE.Vector3();

function setBubble(i, el, text) { if (lastBubble[i] !== text) { lastBubble[i] = text; if (text) el.textContent = text; } }

function render() {
  const S = STORY[sceneIdx], set = sets[sceneIdx], cust = customers[sceneIdx];
  const p = Math.min(5, PH.findIndex((v, i) => t < PH[i + 1]));

  // captions and step bar
  if (p !== lastCap) { lastCap = p; $('capN').textContent = '0' + (p + 1); $('capT').textContent = S.caps[p][0]; $('capD').textContent = S.caps[p][1]; }
  fills.forEach((f, i) => (f.style.transform = `scaleX(${seg(t, PH[i], PH[i + 1])})`));
  { const cu = seg(t, PH[p] + 0.1, PH[p] + 0.6); $('caption').style.opacity = cu; $('caption').style.transform = `translateY(${(1 - easeOut(cu)) * 1.4}em)`; }

  /* ---- robot ---- */
  // the robot stays on its station: it only turns to face people
  const rx = ROBOT_STOP.x;
  robot.root.position.copy(ROBOT_STOP);
  const yawIn = ease(seg(t, 2.5, 3.5)), yawNext = ease(seg(t, 21.5, 22.7));
  robot.root.rotation.y = lerp(lerp(0.15 + Math.sin(t * 0.9) * 0.1 * (1 - yawIn), FACE_CUST, yawIn), -1.0, yawNext);
  robot.body.rotation.x = 0;
  robot.body.position.y = Math.sin(t * 2.1) * 0.004;

  const approved = t >= 13.5 && t < 20.6;
  robot.setLed(approved ? 0x35e08c : 0x4f9bff, 5.5 + 1.5 * Math.sin(t * 4));
  const state = t < 4.2 ? 'ad' : t < 6.1 ? 'help' : t < 8 ? 'offer' : t < 12.5 ? 'qr' : t < 13.5 ? 'wait' : t < 20.6 ? 'ok' : 'ad';
  robot.setScreen(state, state === 'ad' ? { headline: S.card[0], name: S.card, lines: S.adLines } : state === 'help' ? { kicker: S.helpK, headline: S.helpH } : state === 'offer' ? { kicker: S.kicker, headline: S.offer } : state === 'ok' ? { headline: 'Approved' } : {}, t);

  // head: look at the customer, nod while talking, glance at own screen during the scan
  const talking = (t > 0.7 && t < 2.6) || (t > 4.3 && t < 7.8) || (t > 13.6 && t < 16);
  const glance = ease(seg(t, 8.0, 8.6)) * (1 - ease(seg(t, 9.6, 10.4)));
  robot.head.rotation.x = -0.1 + glance * 0.42 + (talking ? Math.sin(t * 6) * 0.035 : 0);
  robot.head.rotation.y = (1 - yawIn) * (Math.sin(t * 1.3) * 0.45 + 0.4 * seg(t, 1.8, 2.6)) - 0.25 * yawNext;
  robot.head.rotation.z = Math.sin(t * 0.9) * 0.03 + (approved ? Math.sin(t * 5) * 0.05 * (1 - seg(t, 14.6, 15.4)) : 0);
  const blink = (t % 3.3) > 3.18 ? 0.12 : 1;
  robot.eyes.forEach(e => (e.scale.y = 1.25 * blink));
  robot.setHappy(t > 13.55 && t < 15.7);

  // arms
  const waveA = ease(seg(t, 4.2, 4.7)) * (1 - ease(seg(t, 5.7, 6.3)));
  const wave0 = ease(seg(t, 0.6, 1.0)) * (1 - ease(seg(t, 2.0, 2.6)));
  const waveB = ease(seg(t, 20.45, 20.8)) * (1 - ease(seg(t, 21.3, 21.8)));
  const waveC = ease(seg(t, 22.5, 22.9));
  const wave = Math.max(wave0, waveA, waveB, waveC);
  const present = ease(seg(t, 6.2, 6.9)) * (1 - ease(seg(t, 12.2, 12.9)));
  const cheer = ease(seg(t, 13.5, 13.95)) * (1 - ease(seg(t, 15.2, 15.9)));
  const L = robot.arms.L, R = robot.arms.R;
  // left arm (camera side while talking): wave / cheer
  L.shoulder.rotation.set(0.08 - present * 0.25, 0, -0.14 - wave * 2.3 - cheer * 2.45);
  L.elbow.rotation.set(-0.3 * (1 - wave) * (1 - cheer), 0, -wave * (0.55 + 0.45 * Math.sin(t * 9.5)) - cheer * (0.25 + 0.2 * Math.sin(t * 11)));
  // right arm: gesture to the tablet / cheer
  R.shoulder.rotation.set(0.08 - present * 0.55, 0, 0.14 + cheer * 2.45 - present * 0.1);
  R.elbow.rotation.set(-0.3 - present * 1.25, 0, cheer * (0.25 + 0.2 * Math.sin(t * 11 + 1)) - present * 0.55);

  /* ---- customer ---- */
  const turnA = ease(seg(t, 2.0, 3.0)), turnB = ease(seg(t, 16.6, 17.7));
  cust.root.rotation.y = lerp(lerp(1.25, CUST_FACE_ROBOT, turnA), 0.62, turnB);
  cust.root.updateMatrixWorld(true);
  cust.head.rotation.x = 0.16 * ease(seg(t, 10, 10.6)) * (1 - ease(seg(t, 13.6, 14.2))) + 0.05;
  cust.head.rotation.y = -0.75 * ease(seg(t, 1.0, 1.8)) * (1 - turnA) + Math.sin(t * 0.7) * 0.04;
  cust.upper.rotation.z = Math.sin(t * 1.1) * 0.012;
  cust.upper.rotation.x = Math.sin(t * 1.7) * 0.006;

  const A = cust.arms.R;
  Q.rest.setFromEuler(E.set(0.04, 0, 0.1));
  const lift = 0.12 * ease(seg(t, 8.2, 8.8)) * (1 - ease(seg(t, 9.8, 10.3)));
  Q.hold.setFromEuler(E.set(-0.5 - lift, 0, 0.02));
  // aim a straight arm at the tap terminal
  v1.copy(TERMINAL); cust.upper.worldToLocal(v1); v1.sub(A.shoulder.position).normalize();
  Q.tap.setFromUnitVectors(DOWN, v1);
  const wHold = ease(seg(t, 7.3, 8.1)), wTap = ease(seg(t, 17.3, 18.1)) * (1 - ease(seg(t, 19.3, 20.1))), wEnd = ease(seg(t, 20.2, 21));
  Q.out.copy(Q.rest).slerp(Q.hold, wHold).slerp(Q.tap, wTap).slerp(Q.rest, wEnd);
  A.shoulder.quaternion.copy(Q.out);
  A.elbow.rotation.x = lerp(lerp(lerp(-0.12, -1.45, wHold), -0.08, wTap), -0.12, wEnd);
  cust.arms.L.shoulder.rotation.x = 0.04 + Math.sin(t * 1.3) * 0.015;

  /* ---- station ---- */
  const done = t > 18.2;
  const m = done ? set.posDone : set.pos;
  set.setMonitor(m[0], m[1], done);

  /* ---- camera ---- */
  const shot = SHOTS[p], u = seg(t, PH[p], PH[p + 1]);
  const k = u * 0.75 + easeOut(u) * 0.25;
  camera.position.lerpVectors(shot.a, shot.b, k);
  v2.lerpVectors(shot.ta, shot.tb, k);
  camera.lookAt(v2);
  if (camera.fov !== shot.fov) { camera.fov = shot.fov; camera.updateProjectionMatrix(); }
  camera.updateMatrixWorld();
  const focusPt = shot.focus === 'robot' ? v1.set(rx, 0.9, ROBOT_STOP.z) : v1.set(CUST.x, 1.1, CUST.z);
  bokeh.uniforms.focus.value = camera.position.distanceTo(focusPt);

  /* ---- overlays ---- */
  robot.skull.getWorldPosition(headPos); headPos.y += 0.2;
  const RB = [[0.7, 2.75, S.call], [4.2, 6.0, S.help], [6.15, 7.95, S.say], [8.15, 10.4, S.scan], [13.7, 16.3, S.ok], [20.6, 22.0, S.bye]];
  const cur = RB.find(b => t > b[0] && t < b[1]);
  setBubble(0, $('rb'), cur ? cur[2] : '');
  if (cur) pop($('rb'), headPos, cur[0], cur[1]); else $('rb').style.opacity = 0;
  setBubble(1, $('cb'), t < 5 ? S.ask : S.reply);
  cust.head.getWorldPosition(custHead); custHead.y += 0.27;
  if (t < 5) pop($('cb'), custHead, 2.85, 3.95); else pop($('cb'), custHead, 7.0, 7.95);

  chipPos.copy(MONITOR); chipPos.y += 0.3;
  pop($('chip'), chipPos, 18.4, 20.4);
  if (set.bag) { set.bag.getWorldPosition(bagPos); bagPos.y += 1.15; }
  if (S.chip2) pop($('chip2'), bagPos, 18.9, 20.4); else $('chip2').style.opacity = 0;

  // phone UI
  const pin = ease(seg(t, 8.2, 8.9)) * (1 - ease(seg(t, 16.1, 16.5)));
  const phone = $('phone');
  phone.style.opacity = pin; phone.style.transform = `translateY(${(1 - pin) * 6}%)`;
  $('phA').style.opacity = 1 - seg(t, 10.0, 10.25);
  $('phB').style.opacity = seg(t, 10.15, 10.4) * (1 - seg(t, 12.3, 12.5));
  $('phC').style.opacity = seg(t, 12.5, 12.7) * (1 - seg(t, 13.35, 13.5));
  $('phD').style.opacity = seg(t, 13.5, 13.7);
  phone.style.setProperty('--scan', (Math.sin(t * 3.6) * 0.5 + 0.5).toFixed(3));
  phone.style.setProperty('--bar', seg(t, 10.2, 12.3).toFixed(3));
  phone.style.setProperty('--spin', (t * 400).toFixed(0) + 'deg');
  for (let i = 0; i < 3; i++) $('row' + i).classList.toggle('on', t > 10.6 + i * 0.55);
  $('phD').style.setProperty('--pop', easeOut(seg(t, 13.5, 14.1)).toFixed(3));

  // stats
  $('hudQ').textContent = t > 4.4 ? 38 : 37; $('hudQ').classList.toggle('hot', t > 4.4 && t < 5.8);
  $('endcard').style.opacity = ease(seg(t, 22.5, 23.1));
  $('hudA').textContent = t > 10.2 ? 15 : 14; $('hudA').classList.toggle('hot', t > 10.2 && t < 11.6);
  $('hudB').textContent = t > 13.5 ? 10 : 9; $('hudB').classList.toggle('hot', t > 13.5 && t < 14.9);

  // fade at the ends of the loop
  $('fade').style.opacity = Math.max(1 - seg(t, 0, 0.5), seg(t, DUR - 0.45, DUR - 0.05));

  composer.render();
}

/* ---------------- playback: continuous, or one step at a time ---------------- */
let stepMode = false, stopAt = Infinity;
const curStep = () => Math.min(5, PH.findIndex((v, i) => t < PH[i + 1]));
const stepEnd = p => (p < 5 ? PH[p + 1] - 0.04 : 23.45);       // last step stops on the end card, before the fade

function frame(now) {
  if (last == null) last = now;
  const dt = Math.min(0.1, (now - last) / 1000); last = now;
  if (playing) {
    t += dt;
    if (stepMode && t >= stopAt) { t = stopAt; setPlaying(false); }
    else if (t >= DUR) { t = 0; setScene(1 - sceneIdx); }
    render(); showWhere();
  }
  requestAnimationFrame(frame);
}

function showWhere() { $('where').textContent = `Slide ${sceneIdx + 1} of 2 · Step ${curStep() + 1} of 6`; }
function setPlaying(v) { playing = v; $('play').textContent = v ? 'Pause' : 'Play'; }
function playStep(p) { t = PH[p] + 0.02; stopAt = stepEnd(p); setPlaying(true); render(); showWhere(); }
function goSlide(i) { setScene((i + 2) % 2); t = 0; stopAt = stepEnd(0); if (stepMode) setPlaying(true); render(); showWhere(); }
function next() {
  const p = curStep();
  if (stepMode && !playing && t < stopAt - 0.05) { setPlaying(true); return; }   // resume a step paused part-way
  if (p < 5) playStep(p + 1); else goSlide(sceneIdx + 1);
}
function prev() {
  const p = curStep();
  if (t - PH[p] > 1.2 || p === 0) playStep(p); else playStep(p - 1);
}
function setMode(v) {
  stepMode = v; $('mode').textContent = v ? 'Mode: Step by step' : 'Mode: Play all'; $('mode').classList.toggle('on', v);
  stopAt = stepEnd(curStep()); if (!v) setPlaying(true);
}
$('play').onclick = () => { if (stepMode && !playing && t >= stopAt - 0.05) next(); else setPlaying(!playing); };
$('restart').onclick = () => goSlide(sceneIdx);
$('next').onclick = next; $('prev').onclick = prev;
$('mode').onclick = () => setMode(!stepMode);
$('full').onclick = () => (document.fullscreenElement ? document.exitFullscreen() : stage.requestFullscreen());
$('tab-0').onclick = () => goSlide(0);
$('tab-1').onclick = () => goSlide(1);
fills.forEach((f, i) => (f.closest('button').onclick = () => { if (stepMode) playStep(i); else { t = PH[i] + 0.02; render(); showWhere(); } }));
window.addEventListener('keydown', e => {
  if (e.target.closest && e.target.closest('input, textarea')) return;
  const k = e.key;
  if (k === 'ArrowRight' || k === 'PageDown') next();
  else if (k === 'ArrowLeft' || k === 'PageUp') prev();
  else if (k === 'ArrowDown') goSlide(sceneIdx + 1);
  else if (k === 'ArrowUp') goSlide(sceneIdx - 1);
  else if (k === ' ') $('play').onclick();
  else if (k === 'm' || k === 'M') setMode(!stepMode);
  else if (k === 'f' || k === 'F') $('full').onclick();
  else if (k === 'r' || k === 'R') goSlide(sceneIdx);
  else return;
  e.preventDefault();
});
window.addEventListener('resize', () => { resize(); render(); });
document.addEventListener('fullscreenchange', () => { resize(); render(); });

// deterministic seek used for frame-by-frame video export
window.__seek = (s, time) => { playing = false; if (s !== sceneIdx) setScene(s); t = time; render(); };

resize();
setScene(params.has('scene') ? +params.get('scene') : 0);
setPlaying(playing && !CAPTURE);
render();
requestAnimationFrame(frame);
showWhere();
window.__ready = true;
