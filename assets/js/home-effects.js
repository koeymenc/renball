/* Renball homepage effects.
   1. Hero: a night pitch, almost dark. The ball carries the light, so the lines appear where the play goes.
      The passing moves are illustrative, not match data.
   2. Cards: a soft light on the border that follows the pointer.
   On touch screens the hero light follows the finger and fades after it lifts.
   Everything stands still for visitors who prefer reduced motion. */
(function () {
  'use strict';

  const still = window.matchMedia('(prefers-reduced-motion: reduce)');
  const finePointer = window.matchMedia('(hover: hover) and (pointer: fine)').matches;

  /* ---------- Card light ---------- */
  if (finePointer) {
    document.addEventListener('pointermove', e => {
      const card = e.target.closest && e.target.closest('.hero-card, .project-card');
      if (!card) return;
      const r = card.getBoundingClientRect();
      card.style.setProperty('--mx', (e.clientX - r.left) + 'px');
      card.style.setProperty('--my', (e.clientY - r.top) + 'px');
    }, { passive: true });
  }

  /* ---------- Hero pitch ---------- */
  const canvas = document.getElementById('hero-pitch');
  const hero = canvas && canvas.closest('.hero');
  const ctx = canvas && canvas.getContext('2d');
  if (!ctx) return;
  const button = document.getElementById('motion-toggle');

  // Pitch in metres: u across (-34 to 34), v towards the goal being attacked (0 to 105)
  // Each step: [u, v, lofted]. A run is how far the receiver travels to meet the ball.
  const MOVES = [
    [[-6, 57], [-23, 66], [-13, 76], [-28, 88], [4, 95, 1], [2.6, 105]],
    [[12, 56], [-4, 63], [20, 72], [27, 86], [10, 90], [-2.8, 105]],
    [[0, 54], [-18, 61], [22, 74, 1], [13, 84], [-5, 92], [-2.4, 105]],
    [[-14, 58], [2, 67], [-9, 79], [6, 85], [2.9, 105]]
  ];
  const HOLD = 0.3, REST = 2.6, INTRO = 1.6;

  let W, H, dpr, cam, dim, lit, mix, mixCtx, hush;
  let move = 0, steps = [], clock = 0, total = 0, intro = 0;
  let last = 0, frame = 0, onScreen = true, paused = false;
  const pointer = { x: 0, y: 0, tx: 0, ty: 0, a: 0, ta: 0 };

  const clamp = x => Math.max(0, Math.min(1, x));
  const ease = t => t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
  const lime = a => `rgba(193,255,114,${a})`;

  function project(u, v, up) {
    const s = cam.k / (cam.z0 + v);
    return { x: cam.cx + u * s, y: cam.hy + cam.h * s - (up || 0) * s, s };
  }

  function layer() {
    const c = document.createElement('canvas');
    c.width = canvas.width; c.height = canvas.height;
    const g = c.getContext('2d');
    g.scale(dpr, dpr);
    return [c, g];
  }

  function path(g, pts) {
    g.beginPath();
    pts.forEach((p, i) => { const q = project(p[0], p[1], p[2]); i ? g.lineTo(q.x, q.y) : g.moveTo(q.x, q.y); });
    g.stroke();
  }
  function arc(cu, cv, r, from, to) {
    const pts = [];
    for (let i = 0; i <= 72; i++) {
      const a = from + (to - from) * i / 72;
      pts.push([cu + r * Math.cos(a), cv + r * Math.sin(a)]);
    }
    return pts;
  }

  function drawPitch(g, width) {
    g.strokeStyle = lime(1); g.lineWidth = width; g.lineJoin = 'round';
    path(g, [[-34, 30], [-34, 105], [34, 105], [34, 30]]);
    path(g, [[-34, 52.5], [34, 52.5]]);
    path(g, arc(0, 52.5, 9.15, 0, Math.PI * 2));
    path(g, [[-20.16, 105], [-20.16, 88.5], [20.16, 88.5], [20.16, 105]]);
    path(g, [[-9.16, 105], [-9.16, 99.5], [9.16, 99.5], [9.16, 105]]);
    const d = Math.acos(5.5 / 9.15);
    path(g, arc(0, 94, 9.15, -Math.PI / 2 - d, -Math.PI / 2 + d));
    path(g, arc(-34, 105, 1.4, -Math.PI / 2, 0));
    path(g, arc(34, 105, 1.4, -Math.PI, -Math.PI / 2));
    path(g, [[-3.66, 105, 0], [-3.66, 105, 2.44], [3.66, 105, 2.44], [3.66, 105, 0]]);
    g.fillStyle = lime(1);
    [[0, 94], [0, 52.5]].forEach(p => { const q = project(p[0], p[1]); g.beginPath(); g.arc(q.x, q.y, width * 1.3, 0, 7); g.fill(); });
    // Net
    g.globalAlpha = 0.35; g.lineWidth = width * 0.5;
    for (let i = 1; i < 8; i++) { const u = -3.66 + i * 0.915; path(g, [[u, 105, 0], [u, 105, 2.44]]); }
    for (let i = 1; i < 4; i++) path(g, [[-3.66, 105, i * 0.61], [3.66, 105, i * 0.61]]);
    g.globalAlpha = 1;
  }

  function resize() {
    W = hero.clientWidth;
    H = Math.min(hero.clientHeight, Math.max(window.innerHeight, 640));
    dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    canvas.style.height = H + 'px';

    // The far goal line sits just under the navigation, the halfway line near the bottom
    const top = W < 900 ? 98 : 128, z0 = 10.5, near = 2.2;
    const far = Math.min(W * (W < 900 ? 0.92 : 0.6), 1150) / 68;
    cam = { cx: W / 2, z0, k: far * (z0 + 105) };
    cam.h = (H - top) / (far * (near - 1));
    cam.hy = top - cam.h * far;

    let g;
    [dim, g] = layer(); drawPitch(g, 1);
    [lit, g] = layer();
    // Mown stripes, only visible in the light
    for (let v = 30; v < 105; v += 10.5) {
      const a = project(-34, v), b = project(34, v), c = project(34, v + 5.25), d = project(-34, v + 5.25);
      g.fillStyle = lime(0.1);
      g.beginPath(); g.moveTo(a.x, a.y); g.lineTo(b.x, b.y); g.lineTo(c.x, c.y); g.lineTo(d.x, d.y); g.fill();
    }
    drawPitch(g, 1.4);
    [mix, mixCtx] = layer();

    // Soft shade behind the headline and tagline, so the play never competes with the words
    [hush, g] = layer();
    const box = canvas.getBoundingClientRect();
    // Drawn as the shadow of an off-canvas box, because Safari has no canvas blur filter
    const off = W + 200;
    g.shadowBlur = 40 * dpr; g.shadowOffsetX = off * dpr; g.fillStyle = '#000';
    [['.hero h1', 0.72], ['.hero-tagline', 0.85]].forEach(([sel, a]) => {
      const r = hero.parentNode.querySelector(sel).getBoundingClientRect();
      g.shadowColor = `rgba(0,0,0,${a})`;
      g.fillRect(r.left - box.left - 12 - off, r.top - box.top - 4, r.width + 24, r.height + 8);
    });
  }

  function startMove() {
    const pts = MOVES[move % MOVES.length];
    let t = 0;
    steps = pts.map((p, i) => {
      const prev = pts[i - 1];
      if (prev) t += HOLD;
      const from = t;
      if (prev) {
        const shot = i === pts.length - 1;
        t += Math.hypot(p[0] - prev[0], p[1] - prev[1]) / (shot ? 26 : 17) + (shot ? 0.15 : 0.35);
      }
      return { u: p[0], v: p[1], loft: p[2] ? 3.5 : (i === pts.length - 1 ? 0.9 : 0), from, at: t, run: (i % 2 ? -1 : 1) * 3 };
    });
    total = t + REST;
    clock = 0;
  }

  function ballAt(t) {
    for (let i = 1; i < steps.length; i++) {
      const s = steps[i], p = steps[i - 1];
      if (t < s.from) return { u: p.u, v: p.v, up: 0, i: i - 1, k: 1 };
      if (t < s.at) {
        const raw = (t - s.from) / (s.at - s.from), k = 1 - Math.pow(1 - raw, 1.7);
        return { u: p.u + (s.u - p.u) * k, v: p.v + (s.v - p.v) * k, up: s.loft * 4 * k * (1 - k), i, k };
      }
    }
    const e = steps[steps.length - 1];
    return { u: e.u, v: e.v, up: 0, i: steps.length - 1, k: 1 };
  }

  function glow(g, x, y, r, a, squash) {
    if (a <= 0 || r <= 0) return;
    g.save();
    g.translate(x, y); g.scale(1, squash);
    const grad = g.createRadialGradient(0, 0, 0, 0, 0, r);
    grad.addColorStop(0, lime(a)); grad.addColorStop(0.45, lime(a * 0.42)); grad.addColorStop(1, lime(0));
    g.fillStyle = grad;
    g.fillRect(-r, -r, 2 * r, 2 * r);
    g.restore();
  }

  function draw() {
    const end = steps[steps.length - 1].at;
    const fade = clamp((total - clock) / 1.4) * clamp(clock / 0.8);
    const b = ballAt(clock), ground = project(b.u, b.v), ball = project(b.u, b.v, b.up);
    const goal = clock > end ? clamp((clock - end) / 1.5) : 0;
    const open = still.matches ? 1 : ease(clamp(intro / INTRO));
    const R = Math.max(210, Math.min(W * 0.24, 360));

    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);

    // The unlit pitch
    ctx.globalAlpha = 0.085 * open;
    ctx.drawImage(dim, 0, 0, W, H);
    ctx.globalAlpha = 1;

    // The lines and grass inside the light
    mixCtx.globalCompositeOperation = 'source-over';
    mixCtx.clearRect(0, 0, W, H);
    glow(mixCtx, ground.x, ground.y, R, 0.75 * fade, 0.8);
    if (pointer.a > 0.01) glow(mixCtx, pointer.x, pointer.y, R * 0.85, 0.5 * pointer.a, 0.8);
    if (open < 1) glow(mixCtx, W / 2, H * 0.5, W * (0.15 + 0.7 * open), 0.6 * Math.sin(Math.PI * open), 0.7);
    if (goal > 0 && goal < 1) { const g = project(0, 105, 1.2); glow(mixCtx, g.x, g.y, R * 1.5, 0.6 * Math.sin(Math.PI * goal), 0.6); }
    mixCtx.globalCompositeOperation = 'source-in';
    mixCtx.drawImage(lit, 0, 0, W, H);
    ctx.drawImage(mix, 0, 0, W, H);
    glow(ctx, ground.x, ground.y, R * 0.7, 0.05 * fade, 0.7);

    // Passes already played
    ctx.lineCap = 'round';
    for (let i = 1; i <= b.i; i++) {
      const p = steps[i - 1], s = steps[i], k = i < b.i ? 1 : b.k;
      if (clock < s.from) break;
      const age = still.matches ? 0.75 : Math.max(0.28, 1 - Math.max(0, clock - s.at) / 5);
      ctx.strokeStyle = lime(0.5 * age * fade); ctx.lineWidth = 1.2;
      ctx.beginPath();
      for (let j = 0; j <= 24; j++) {
        const t = k * j / 24;
        const q = project(p.u + (s.u - p.u) * t, p.v + (s.v - p.v) * t, s.loft * 4 * t * (1 - t));
        j ? ctx.lineTo(q.x, q.y) : ctx.moveTo(q.x, q.y);
      }
      ctx.stroke();
    }

    // Players: each one runs to where the ball will arrive
    steps.slice(0, -1).forEach((s, i) => {
      const left = 1 - ease(clamp((clock - s.at + 1.8) / 1.8));
      const q = project(s.u + s.run * left, s.v - 3.2 * left);
      const had = clock >= s.at, r = 3.1 * q.s / cam.k * (cam.z0 + 75);
      ctx.beginPath(); ctx.arc(q.x, q.y, r, 0, 7);
      if (had) { ctx.fillStyle = lime(0.7 * fade); ctx.fill(); }
      else { ctx.strokeStyle = lime(0.3 * fade); ctx.lineWidth = 1; ctx.stroke(); }
      const ping = clamp((clock - s.at) / 0.9);
      if (i && ping > 0 && ping < 1) {
        ctx.strokeStyle = lime(0.45 * (1 - ping)); ctx.lineWidth = 1;
        ctx.beginPath(); ctx.ellipse(q.x, q.y, r + 20 * ping, (r + 20 * ping) * 0.7, 0, 0, 7); ctx.stroke();
      }
    });

    // The ball
    glow(ctx, ball.x, ball.y, 20, 0.5 * fade, 1);
    ctx.fillStyle = `rgba(240,255,225,${fade})`;
    ctx.beginPath(); ctx.arc(ball.x, ball.y, 3, 0, 7); ctx.fill();

    ctx.globalCompositeOperation = 'destination-out';
    ctx.drawImage(hush, 0, 0, W, H);
    ctx.globalCompositeOperation = 'source-over';
  }

  function tick(now) {
    frame = 0;
    const dt = Math.min((now - last) / 1000, 0.05);
    last = now;
    intro += dt;
    if (intro > INTRO * 0.6) clock += dt;
    if (clock >= total) { move++; startMove(); }
    const follow = 1 - Math.exp(-dt * 6);
    pointer.x += (pointer.tx - pointer.x) * follow;
    pointer.y += (pointer.ty - pointer.y) * follow;
    pointer.a += (pointer.ta - pointer.a) * follow;
    draw();
    run();
  }

  function run() {
    if (frame || paused || still.matches || !onScreen || document.hidden) return;
    frame = requestAnimationFrame(tick);
  }
  function wake() { if (!frame) { last = performance.now(); run(); } }

  // One finished move, fully drawn, for reduced motion
  function poster() {
    cancelAnimationFrame(frame); frame = 0;
    move = 0; startMove();
    clock = steps[steps.length - 1].at;
    pointer.a = 0;
    draw();
  }

  function applyMotion() {
    button.hidden = still.matches;
    if (still.matches) poster(); else wake();
  }

  resize(); startMove(); applyMotion();

  new ResizeObserver(() => {
    const h = Math.min(hero.clientHeight, Math.max(window.innerHeight, 640));
    // Phone address bars change the height while scrolling: ignore those small steps
    if (hero.clientWidth === W && Math.abs(h - H) < 120) return;
    resize(); draw();
  }).observe(hero);
  new IntersectionObserver(es => { onScreen = es[es.length - 1].isIntersecting; if (onScreen) wake(); }).observe(canvas);
  // Web fonts can change where the headline sits
  if (document.fonts) document.fonts.ready.then(() => { resize(); draw(); });
  document.addEventListener('visibilitychange', wake);
  still.addEventListener('change', applyMotion);

  button.addEventListener('click', () => {
    paused = !paused;
    button.textContent = paused ? 'Play motion' : 'Pause motion';
    if (paused) { cancelAnimationFrame(frame); frame = 0; } else wake();
  });

  if (finePointer) {
    hero.addEventListener('pointermove', e => {
      const r = canvas.getBoundingClientRect();
      pointer.tx = e.clientX - r.left; pointer.ty = e.clientY - r.top;
      if (pointer.a < 0.02) { pointer.x = pointer.tx; pointer.y = pointer.ty; }
      pointer.ta = 1;
    }, { passive: true });
    hero.addEventListener('pointerleave', () => { pointer.ta = 0; });
  } else {
    // Passive listeners, so scrolling is never blocked
    let fadeOut = 0;
    const touch = e => {
      const t = e.touches[0], r = canvas.getBoundingClientRect();
      clearTimeout(fadeOut);
      pointer.tx = t.clientX - r.left; pointer.ty = t.clientY - r.top;
      if (pointer.a < 0.02) { pointer.x = pointer.tx; pointer.y = pointer.ty; }
      pointer.ta = 1;
    };
    const lift = () => { clearTimeout(fadeOut); fadeOut = setTimeout(() => { pointer.ta = 0; }, 900); };
    hero.addEventListener('touchstart', touch, { passive: true });
    hero.addEventListener('touchmove', touch, { passive: true });
    hero.addEventListener('touchend', lift, { passive: true });
    hero.addEventListener('touchcancel', lift, { passive: true });
  }
})();
