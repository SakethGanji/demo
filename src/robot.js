import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { lathe, mesh, canvasTex, roundRect, rng, font } from './util.js';

/* A smooth, humanoid service robot built entirely from code.
   Front of the robot is +Z. Origin is on the floor. */
export function createRobot() {
  const shell = new THREE.MeshPhysicalMaterial({ color: 0xf3f5f7, roughness: 0.28, clearcoat: 1, clearcoatRoughness: 0.12 });
  const joint = new THREE.MeshStandardMaterial({ color: 0x23272e, roughness: 0.45, metalness: 0.5 });
  const rubber = new THREE.MeshStandardMaterial({ color: 0x15171b, roughness: 0.85 });
  const glass = new THREE.MeshPhysicalMaterial({ color: 0x04070c, roughness: 0.06, clearcoat: 1, clearcoatRoughness: 0.03 });
  const led = new THREE.MeshBasicMaterial({ color: 0x4f9bff });
  const eyeMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(0x7fe6ff).multiplyScalar(3.2) });
  const accent = new THREE.MeshStandardMaterial({ color: 0x2f6fed, roughness: 0.35, metalness: 0.2 });

  const root = new THREE.Group();
  const body = new THREE.Group(); root.add(body);

  // ---- mobile base ----
  mesh(new THREE.CylinderGeometry(0.235, 0.235, 0.05, 48), rubber, { pos: [0, 0.03, 0], parent: body });
  mesh(lathe([[0.262, 0.045], [0.286, 0.075], [0.29, 0.13], [0.275, 0.2], [0.24, 0.28], [0.19, 0.34], [0.158, 0.372]]), shell, { parent: body });
  mesh(new THREE.TorusGeometry(0.268, 0.02, 16, 72), rubber, { pos: [0, 0.052, 0], rot: [Math.PI / 2, 0, 0], parent: body });
  // sensor band (lidar window) with a thin light strip above it
  mesh(new THREE.CylinderGeometry(0.2905, 0.2885, 0.038, 72, 1, true), glass, { pos: [0, 0.128, 0], parent: body });
  mesh(new THREE.TorusGeometry(0.2835, 0.0045, 8, 96), led, { pos: [0, 0.165, 0], rot: [Math.PI / 2, 0, 0], parent: body, cast: false });
  // charging contacts at the back
  mesh(new RoundedBoxGeometry(0.07, 0.03, 0.01, 2, 0.004), joint, { pos: [0, 0.24, -0.255], rot: [0.42, 0, 0], parent: body });

  // ---- torso ----
  const torso = new THREE.Group(); body.add(torso);
  mesh(new THREE.TorusGeometry(0.153, 0.011, 12, 64), joint, { pos: [0, 0.374, 0], rot: [Math.PI / 2, 0, 0], parent: torso });
  mesh(lathe([[0.15, 0.37], [0.134, 0.46], [0.127, 0.55], [0.142, 0.67], [0.176, 0.79], [0.196, 0.88], [0.18, 0.955], [0.12, 1.0], [0.062, 1.018]]), shell,
    { scale: [1, 1, 0.84], parent: torso });
  // shoulder accent line
  mesh(new THREE.TorusGeometry(0.189, 0.004, 8, 96), accent, { pos: [0, 0.93, 0], rot: [Math.PI / 2, 0, 0], scale: [1, 0.84, 1], parent: torso, cast: false });
  // depth-camera strip under the neck
  mesh(new RoundedBoxGeometry(0.11, 0.022, 0.02, 3, 0.009), glass, { pos: [0, 0.905, 0.152], rot: [-0.18, 0, 0], parent: torso });
  for (const x of [-0.035, 0, 0.035]) mesh(new THREE.CircleGeometry(0.006, 20), joint, { pos: [x, 0.905, 0.1625], rot: [-0.18, 0, 0], parent: torso, cast: false });

  // ---- chest tablet ----
  const screen = canvasTex(768, 512);
  const tablet = new THREE.Group(); tablet.position.set(0, 0.7, 0.162); tablet.rotation.x = -0.24; torso.add(tablet);
  mesh(new RoundedBoxGeometry(0.06, 0.07, 0.05, 3, 0.012), joint, { pos: [0, 0, -0.03], parent: tablet });
  mesh(new RoundedBoxGeometry(0.3, 0.208, 0.014, 4, 0.007), glass, { parent: tablet });
  const screenMat = new THREE.MeshBasicMaterial({ map: screen.tex, color: new THREE.Color(1.25, 1.25, 1.25) });
  mesh(new THREE.PlaneGeometry(0.276, 0.184), screenMat, { pos: [0, 0, 0.0075], parent: tablet, cast: false });

  // ---- head ----
  mesh(new THREE.CylinderGeometry(0.043, 0.05, 0.08, 32), joint, { pos: [0, 1.045, 0], parent: body });
  const head = new THREE.Group(); head.position.set(0, 1.075, 0); body.add(head);
  const skull = new THREE.Group(); skull.position.y = 0.125; skull.scale.set(1.06, 0.9, 0.96); head.add(skull);
  mesh(new THREE.SphereGeometry(0.158, 64, 48), shell, { parent: skull });
  // wrap-around visor: a patch of a slightly larger sphere, centred on +Z
  mesh(new THREE.SphereGeometry(0.1605, 64, 32, Math.PI / 2 - 1.02, 2.04, Math.PI * 0.335, Math.PI * 0.3), glass, { parent: skull, cast: false });
  const eyes = [];
  for (const s of [-1, 1]) {
    const pivot = new THREE.Group(); pivot.rotation.set(-0.04, s * 0.34, 0); skull.add(pivot);
    const eye = mesh(new THREE.SphereGeometry(0.024, 24, 16), eyeMat, { pos: [0, 0, 0.158], scale: [1, 1.25, 0.2], parent: pivot, cast: false });
    const smile = mesh(new THREE.TorusGeometry(0.02, 0.0055, 8, 24, Math.PI), eyeMat, { pos: [0, -0.008, 0.159], parent: pivot, cast: false });
    smile.visible = false; eye.userData.smile = smile;
    eyes.push(eye);
  }
  for (const s of [-1, 1]) {
    mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.024, 40), joint, { pos: [s * 0.156, 0, 0], rot: [0, 0, Math.PI / 2], parent: skull });
    mesh(new THREE.TorusGeometry(0.034, 0.004, 8, 48), led, { pos: [s * 0.1695, 0, 0], rot: [0, Math.PI / 2, 0], parent: skull, cast: false });
  }

  // ---- arms ----
  const arms = {};
  for (const [name, s] of [['L', -1], ['R', 1]]) {
    const shoulder = new THREE.Group(); shoulder.position.set(s * 0.218, 0.9, 0); body.add(shoulder);
    mesh(new THREE.SphereGeometry(0.052, 32, 24), joint, { parent: shoulder });
    mesh(new THREE.CapsuleGeometry(0.039, 0.15, 8, 24), shell, { pos: [0, -0.125, 0], parent: shoulder });
    const elbow = new THREE.Group(); elbow.position.y = -0.24; shoulder.add(elbow);
    mesh(new THREE.SphereGeometry(0.037, 24, 16), joint, { parent: elbow });
    mesh(new THREE.CapsuleGeometry(0.033, 0.13, 8, 24), shell, { pos: [0, -0.105, 0], parent: elbow });
    mesh(new THREE.CylinderGeometry(0.028, 0.028, 0.02, 24), joint, { pos: [0, -0.2, 0], parent: elbow });
    mesh(new THREE.SphereGeometry(0.043, 24, 16), shell, { pos: [0, -0.24, 0], scale: [0.82, 1.1, 1], parent: elbow });
    arms[name] = { shoulder, elbow, side: s };
  }

  // ---- screen drawing ----
  const r = rng(23);
  const N = 25, grid = [];
  for (let i = 0; i < N; i++) { grid.push([]); for (let j = 0; j < N; j++) grid[i].push(r() > 0.52); }
  const finder = (ctx, x, y, c) => {
    ctx.fillStyle = '#0b1220'; ctx.fillRect(x, y, c * 7, c * 7);
    ctx.fillStyle = '#fff'; ctx.fillRect(x + c, y + c, c * 5, c * 5);
    ctx.fillStyle = '#0b1220'; ctx.fillRect(x + c * 2, y + c * 2, c * 3, c * 3);
  };
  function drawQR(ctx, x, y, size) {
    const c = size / N;
    ctx.fillStyle = '#fff'; roundRect(ctx, x - 22, y - 22, size + 44, size + 44, 22); ctx.fill();
    ctx.fillStyle = '#0b1220';
    for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) {
      const inFinder = (i < 8 && j < 8) || (i < 8 && j >= N - 8) || (i >= N - 8 && j < 8);
      if (!inFinder && grid[i][j]) ctx.fillRect(x + j * c, y + i * c, c + 0.5, c + 0.5);
    }
    finder(ctx, x, y, c); finder(ctx, x + (N - 7) * c, y, c); finder(ctx, x, y + (N - 7) * c, c);
  }

  let drawn = '';
  function setScreen(state, text = {}, phase = 0) {
    const key = state + (text.headline || '') + (state === 'wait' ? Math.floor(phase * 8) : '');
    if (key === drawn) return;
    drawn = key;
    const { ctx, canvas, tex } = screen, W = canvas.width, H = canvas.height;
    const g = ctx.createLinearGradient(0, 0, W, H);
    g.addColorStop(0, '#0d1b33'); g.addColorStop(1, '#081122');
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    if (state === 'ad') {
      // card advert: card art on the left, card name and headline benefit on the right
      const cg = ctx.createLinearGradient(40, 90, 330, 300); cg.addColorStop(0, '#3b82f6'); cg.addColorStop(1, '#1e3a8a');
      ctx.fillStyle = cg; roundRect(ctx, 44, 96, 300, 190, 22); ctx.fill();
      ctx.fillStyle = '#f2cf7a'; roundRect(ctx, 74, 150, 58, 44, 8); ctx.fill();
      ctx.fillStyle = 'rgba(255,255,255,.8)'; ctx.fillRect(74, 232, 170, 10); ctx.fillRect(74, 254, 110, 8);
      ctx.textAlign = 'left';
      ctx.fillStyle = '#7fb0ff'; ctx.font = font(700, 28); (text.name || []).forEach((l, i) => ctx.fillText(l.toUpperCase(), 376, 112 + i * 36));
      ctx.fillStyle = '#fff'; ctx.font = font(800, 54); (text.lines || []).forEach((l, i) => ctx.fillText(l, 376, 206 + i * 62));
      ctx.textAlign = 'center';
      ctx.fillStyle = '#2f6fed'; roundRect(ctx, W / 2 - 230, H - 130, 460, 78, 39); ctx.fill();
      ctx.fillStyle = '#fff'; ctx.font = font(700, 36); ctx.fillText('Ask me how it works', W / 2, H - 90);
    } else if (state === 'idle') {
      ctx.strokeStyle = '#7fe6ff'; ctx.lineWidth = 16; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.arc(W / 2, H / 2 - 50, 110, Math.PI * 0.2, Math.PI * 0.8); ctx.stroke();
      ctx.fillStyle = '#9fb6d8'; ctx.font = font(600, 40); ctx.fillText('Ask me anything', W / 2, H - 90);
    } else if (state === 'offer' || state === 'help') {
      ctx.fillStyle = '#7fb0ff'; ctx.font = font(700, 30); ctx.fillText((text.kicker || '').toUpperCase(), W / 2, 74);
      ctx.fillStyle = '#ffffff'; ctx.font = font(800, 62);
      const lines = (text.headline || '').split('\n');
      lines.forEach((l, i) => ctx.fillText(l, W / 2, 190 + i * 76 - (lines.length - 1) * 30));
      if (state === 'help') { ctx.fillStyle = '#9fb6d8'; ctx.font = font(600, 36); ctx.fillText('Happy to help', W / 2, 410); } else {
      const cg = ctx.createLinearGradient(0, 330, 260, 480); cg.addColorStop(0, '#3b82f6'); cg.addColorStop(1, '#1e3a8a');
      ctx.fillStyle = cg; roundRect(ctx, W / 2 - 300, 340, 190, 120, 16); ctx.fill();
      ctx.fillStyle = '#f2cf7a'; roundRect(ctx, W / 2 - 280, 372, 40, 30, 6); ctx.fill();
      ctx.fillStyle = 'rgba(255,255,255,.75)'; ctx.fillRect(W / 2 - 280, 426, 110, 8);
      ctx.fillStyle = '#2f6fed'; roundRect(ctx, W / 2 - 80, 362, 380, 78, 39); ctx.fill();
      ctx.fillStyle = '#fff'; ctx.font = font(700, 36); ctx.fillText('Scan to apply  →', W / 2 + 110, 402); }
    } else if (state === 'qr') {
      drawQR(ctx, 70, 96, 320);
      ctx.textAlign = 'left';
      ctx.fillStyle = '#7fb0ff'; ctx.font = font(700, 28); ctx.fillText('STEP 1', 450, 140);
      ctx.fillStyle = '#fff'; ctx.font = font(800, 54); ctx.fillText('Scan with', 450, 210); ctx.fillText('your phone', 450, 274);
      ctx.fillStyle = '#9fb6d8'; ctx.font = font(500, 28); ctx.fillText('Apply privately', 450, 350); ctx.fillText('on your device', 450, 388);
    } else if (state === 'wait') {
      for (let i = 0; i < 3; i++) {
        const a = 0.3 + 0.7 * Math.max(0, Math.sin(phase * 7 - i * 0.9));
        ctx.fillStyle = `rgba(127,230,255,${a})`; ctx.beginPath(); ctx.arc(W / 2 - 80 + i * 80, H / 2 - 20, 24, 0, 7); ctx.fill();
      }
      ctx.fillStyle = '#9fb6d8'; ctx.font = font(600, 38); ctx.fillText('Application in progress', W / 2, H - 110);
    } else if (state === 'ok') {
      ctx.fillStyle = '#22c07a'; ctx.beginPath(); ctx.arc(W / 2, 200, 120, 0, 7); ctx.fill();
      ctx.strokeStyle = '#fff'; ctx.lineWidth = 26; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      ctx.beginPath(); ctx.moveTo(W / 2 - 56, 204); ctx.lineTo(W / 2 - 14, 246); ctx.lineTo(W / 2 + 62, 160); ctx.stroke();
      ctx.fillStyle = '#fff'; ctx.font = font(800, 60); ctx.fillText(text.headline || 'All set', W / 2, 410);
    }
    tex.needsUpdate = true;
  }

  // soft pool of light on the floor under the base
  const gt = canvasTex(256, 256);
  { const c = gt.ctx, gr = c.createRadialGradient(128, 128, 40, 128, 128, 128);
    gr.addColorStop(0, 'rgba(255,255,255,0)'); gr.addColorStop(0.42, 'rgba(255,255,255,.75)'); gr.addColorStop(0.6, 'rgba(255,255,255,.28)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
    c.fillStyle = gr; c.fillRect(0, 0, 256, 256); gt.tex.needsUpdate = true; }
  const glowMat = new THREE.MeshBasicMaterial({ map: gt.tex, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, color: 0x4f9bff });
  mesh(new THREE.PlaneGeometry(1.5, 1.5), glowMat, { pos: [0, 0.006, 0], rot: [-Math.PI / 2, 0, 0], parent: root, cast: false, receive: false });

  const ledColor = new THREE.Color();
  function setLed(hex, intensity = 1) { ledColor.set(hex).multiplyScalar(intensity); led.color.copy(ledColor); glowMat.color.set(hex).multiplyScalar(0.28 + intensity * 0.035); }
  function setHappy(v) { eyes.forEach(e => { e.visible = !v; e.userData.smile.visible = v; }); }

  return { root, body, head, skull, arms, eyes, setScreen, setLed, setHappy, tablet };
}
