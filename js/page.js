/* Page behaviour. The maths is in models.js and the drawing in gl.js. */
{
  const $ = id => document.getElementById(id), calm = matchMedia('(prefers-reduced-motion: reduce)');
  const css = (el, name) => getComputedStyle(el).getPropertyValue(name).trim();
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v)), ease = t => t * t * (3 - 2 * t);
  const guard = (name, fn) => { try { fn(); } catch (e) { console.error(name, e); } };

  /* Draw a canvas only while it is on screen and something has changed. */
  function live(canvas, frame) {
    let on = false, dirty = true, last = 0;
    const tick = t => {
      if (!on) return;
      const dt = Math.min(.05, (t - last) / 1000 || 0); last = t;
      if (frame(dt, dirty) !== false) dirty = false;
      requestAnimationFrame(tick);
    };
    new IntersectionObserver(es => { const v = es[es.length - 1].isIntersecting; if (v && !on) { on = true; last = performance.now(); requestAnimationFrame(tick); } else if (!v) on = false; }, { rootMargin: '80px' }).observe(canvas);
    new ResizeObserver(() => { dirty = true; }).observe(canvas);
    return () => { dirty = true; };
  }
  /* Drag to turn. Vertical touch movement still scrolls the page. */
  function turnable(canvas, view, moved) {
    let x = 0, y = 0, down = false;
    canvas.addEventListener('pointerdown', e => { down = true; view.held = true; x = e.clientX; y = e.clientY; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener('pointermove', e => { if (!down) return; view.yaw -= (e.clientX - x) * .006; view.pitch = clamp(view.pitch + (e.clientY - y) * .005, view.lo, view.hi); x = e.clientX; y = e.clientY; moved(); });
    for (const n of ['pointerup', 'pointercancel']) canvas.addEventListener(n, () => { down = false; });
  }
  const noGL = canvas => { const p = document.createElement('p'); p.className = 'nogl'; p.textContent = 'This drawing needs WebGL 2, which this browser has turned off. The numbers still work.'; canvas.replaceWith(p); };

  /* ---------- hero ---------- */
  guard('hero', () => {
    const canvas = $('c-hero'), fold = $('hero-fold'), play = $('hero-play');
    let st, mast; try { st = new GLX.Stage(canvas); } catch (e) { noGL(canvas); }
    if (st) mast = new GLX.Mast(st, CF.mast([1, 0, 0], [0, 1, 0], 2, 15, [.5, .5]));
    const view = { yaw: -.62, pitch: .30, lo: -.5, hi: 1.1 };
    let s = 0, clock = 12, playing = !!st && !calm.matches;
    const show = () => { fold.value = Math.round(s * 1000); $('hero-fill').textContent = (100 * CF.packing(s)).toFixed(s > .9995 ? 2 : 1) + '%'; fold.setAttribute('aria-valuetext', Math.round(s * 100) + '% folded'); play.textContent = playing ? 'Pause' : 'Play'; };
    /* packed, open out, hold, fold back; the page starts in the hold */
    const cycle = t => { t %= 22; return t < 1.6 ? 1 : t < 7.6 ? 1 - ease((t - 1.6) / 6) : t < 14 ? 0 : t < 20 ? ease((t - 14) / 6) : 1; };
    let wake = () => {};
    if (st) wake = live(canvas, (dt, dirty) => {
      if (playing) { clock += dt; s = cycle(clock); if (!view.held) view.yaw = Math.min(-.1, view.yaw + dt * .035); show(); } else if (!dirty) return;
      mast.set(s); st.begin();
      const tall = st.asp < 1.1, d = tall ? 25 : 21, cx = (mast.x0 + mast.x1) / 2 - 3, cp = Math.cos(view.pitch);
      const eye = [cx + d * cp * Math.sin(view.yaw), d * Math.sin(view.pitch), d * cp * Math.cos(view.yaw)];
      st.camera(eye, [cx + 1.5, 0, 0], tall ? .55 : .62, [0, 1, 0], tall ? [0, 0] : innerWidth <= 760 ? [.1, -.02] : [.30, -.36]);
      mast.draw([16, 62, .94], ease(clamp((s - .82) / .16, 0, 1)));
    });
    fold.addEventListener('input', () => { playing = false; s = fold.value / 1000; show(); wake(); });
    play.addEventListener('click', () => { playing = !playing; if (playing) { /* rejoin the cycle at the present fold */ let best = 0, err = 9; for (let t = 0; t < 22; t += .05) { const e = Math.abs(cycle(t) - s); if (e < err - 1e-6) { err = e; best = t; } } clock = best; } show(); wake(); });
    if (st) turnable(canvas, view, wake);
    calm.addEventListener('change', () => { if (calm.matches) { playing = false; show(); } });
    if (!st) play.disabled = true;
    show();
  });

  /* ---------- two masts, one motion ---------- */
  guard('fold', () => {
    const canvas = $('c-fold'), host = canvas.parentNode, range = $('fold-s'), balls = $('fold-balls'), H = innerWidth <= 600 ? 7 : 15, OPEN = H * (2 + Math.SQRT2);
    const A = [1, 0, 0], B = [0, 1, 1]; let st, a, b;
    try { st = new GLX.Stage(canvas); } catch (e) { noGL(canvas); }
    if (st) { a = new GLX.Mast(st, CF.mast(A, [0, 1, 0], 2, H, [.5, .5])); b = new GLX.Mast(st, CF.mast(B, [1, 0, 0], 2.2, H, [.5, 0])); }
    const lines = ['a', 'b'].map(k => { const o = document.createElement('i'), n = document.createElement('i'); o.className = 'dim o'; n.className = 'dim'; host.append(o, n); return n; });
    /* both masts share one scale; the canvas is made just tall enough for them and their labels */
    const TAG = 62, HA = 8.2, HB = 11.6, W = OPEN + 2.4; let ppu = 1;
    const fit = () => { const w = host.clientWidth; ppu = w / W; (st ? canvas : host).style.height = Math.round(2 * TAG + (HA + HB) * ppu + 18) + 'px'; $('tag-b').style.top = TAG + HA * ppu + 18 + 'px';
      [...host.querySelectorAll('.dim')].forEach((e, i) => { e.style.top = (i < 2 ? 0 : TAG + HA * ppu + 18) + TAG - 12 + 'px'; }); };
    new ResizeObserver(fit).observe(host); fit();
    const route = () => $('r-turn').checked ? 'turn' : 'direct';
    const text = () => {
      const s = range.value / 1000, w = route(), la = 100 / CF.lengthRatio(A, s, w), lb = 100 / CF.lengthRatio(B, s, w), x = 100 * (CF.longestCable(s, w) - 1);
      $('len-a').textContent = la.toFixed(0) + '%'; $('len-b').textContent = lb.toFixed(0) + '%'; lines[0].style.width = la + '%'; lines[1].style.width = lb + '%';
      range.setAttribute('aria-valuetext', `${Math.round(s * 100)}% folded`);
      $('fold-note').textContent = s === 0 ? 'Open. Every cable is just tight.' : s > .995 ? 'Packed. Every cable is slack, and each inner joint has twelve neighbors one bar length away.' :
        w === 'turn' ? (s < CF.TURN ? `Octahedra turned ${(60 * s / CF.TURN).toFixed(0)}°. No cable is longer than when open.` : 'Turned 60°, now closing. Still no cable is longer than when open.') :
        x > .05 ? `Two cables in twelve are ${x.toFixed(1)}% longer than when open. Our stretchiest carbon breaks at about 2%.` : 'Past the hump. Every cable is slack.';
    };
    let wake = () => {};
    if (st) wake = live(canvas, (dt, dirty) => {
      if (!dirty) return;
      const s = range.value / 1000, f = .16; st.begin();
      const px = canvas.clientHeight, mid = [TAG + HA * ppu / 2, 2 * TAG + 18 + (HA + HB / 2) * ppu].map(y => 1 - 2 * y / px);
      [[a, mid[0]], [b, mid[1]]].forEach(([m, y]) => {
        m.set(s, route()); const vis = W / st.asp, d = vis / (2 * Math.tan(f / 2)), x = m.x0 + W / 2 - 1.2;
        st.camera([x, d * .22, d * .975], [x, 0, 0], f, [0, 1, 0], [0, y]); m.draw([1e4, 2e4, 0], balls.checked ? 1 : 0);
      });
    });
    for (const e of [range, balls, $('r-turn'), $('r-direct')]) e.addEventListener('input', () => { text(); wake(); });
    text();
  });
  const bars = (id, rows, max) => { $(id).innerHTML = rows.map(([n, v, t, c]) => `<div><span class="l"><span>${n}</span><b>${t}</b></span><i class="${c || ''}" style="width:${100 * v / max}%"></i></div>`).join(''); };
  bars('stow', [['SAILMAST, 7 m ground test, very light duty', 1, 'under 1%', 'k'], ['Shuttle radar mast, 60 m, carbon', 4.83, '4.8%', 'k'], ['Space station FAST Mast', 7, 'under 7%', 'k'], ['Ours, cut at 45°', 50.7, '51%'], ['Ours, along the cube edge', 71.7, '72%']], 100);
  bars('used', [['Two plies glued to the surface', 18.6, '19%', 'r'], ['Same carbon in slots, if nothing debonds', 46.8, '47%']], 100);
  bars('dowel', [['8 mm dowels', 195.76, '196 kN'], ['16 mm dowels', 110.23, '110 kN', 'r']], 200);
  $('boom').innerHTML = [['3.59 <small>m</small>', 'stowed, joints and cables ignored'], ['10.0 <small>kg</small>', 'of bars'], ['365 <small>kN·m²</small>', 'bending stiffness, perfect joints'], ['5.7 <small>mm</small>', 'tip movement under 50 N'], ['36 <small>kN</small>', 'to buckle the whole mast'], ['5.5 <small>Hz</small>', 'first bending mode with 5 kg on the tip']].map(([v, t]) => `<div><dt>${v}</dt><dd>${t}</dd></div>`).join('');

  /* ---------- anchor ---------- */
  guard('anchor', () => {
    const LIMIT = { 8: 1.021, 9: 1.1486, 10: 1.2763 }, show = () => {
      const rows = +document.querySelector('input[name=dowels]:checked').value, k = 10 ** ($('kd').value / 10), sc = +$('scatter').value, graded = $('sleeves').checked, extra = $('extra').checked ? .2 : 0, lim = LIMIT[rows];
      const F = CF.dowelLoads({ rows, pitch: 220, EA: 46992, kDowel: k, graded, extra, scatter: sc / 100 }), peak = Math.max(...F), top = Math.max(2.2, peak * 1.04), at = F.indexOf(peak) + 1;
      $('kd-out').textContent = (k < 10 ? k.toFixed(1) : k.toFixed(0)) + ' kN/mm'; $('sc-out').textContent = '±' + sc + '%';
      $('rows').innerHTML = F.map((f, i) => `<div class="row"><span>${i + 1}</span><div class="t"><i class="${f > lim + 5e-4 ? 'over' : ''}" style="width:${100 * f / top}%"></i><u style="left:${100 * lim / top}%"></u></div><b>${f.toFixed(2)}</b></div>`).join('') +
        `<p class="cap">Load on the worst dowel in each row, as a multiple of the average. Row 1 is at the pulled end. The dark line is the most a dowel may carry, ${lim.toFixed(3)}: an M8 Class 8.8 bolt at 45° in combined tension and shear, under a factored pull of 180 kN. Bending of the bolt in a soft sleeve is not included. Rows are 220 mm apart on a 240 mm² strip.</p>`;
      $('rows').setAttribute('aria-label', 'Load on each dowel row as a multiple of the average, from the pulled end: ' + F.map(f => f.toFixed(2)).join(', ') + `. The limit is ${lim.toFixed(3)}.`);
      $('kd').setAttribute('aria-valuetext', $('kd-out').textContent); $('scatter').setAttribute('aria-valuetext', 'plus or minus ' + sc + ' percent');
      const ok = peak <= lim + 5e-4;
      $('anchor-verdict').innerHTML = (ok ? `<b>Holds on paper.</b> The worst dowel carries ${peak.toFixed(3)} times the average, under the limit of ${lim.toFixed(3)}.` : `<b>Fails.</b> Row ${at} carries ${peak.toFixed(2)} times the average. The limit is ${lim.toFixed(3)}.`) +
        (graded && sc === 0 ? ' Now move the dowel stiffness: nothing changes.' : !graded && sc === 0 ? ' Stiffer dowels make it worse. More rows barely help: the average falls, but the first row keeps almost the same load.' : graded && !ok && !extra ? ' Sleeves do not cure mismatch. A little extra give in every row helps.' : '') +
        (k < 1.35 || k > 17.5 ? ' This stiffness is outside the approvals we found.' : '');
    };
    $('anchor-form').addEventListener('input', show); $('anchor-form').addEventListener('submit', e => e.preventDefault()); show();
  });

  /* ---------- laminate ---------- */
  const lam = { stack: [0, 0, 90, 90] };
  guard('laminate', () => {
    const canvas = $('c-disc'), view = { yaw: .55, pitch: .52, lo: .08, hi: 1.35 };
    const SETS = [['Cross-ply', [0, 0, 90, 90]], ['Twister', [45, 45, -45, -45]], ['Off-axis', [0, 0, 30, 30]], ['Symmetric', [0, 90, 90, 0]], ['Flat but unsymmetric', [15, -75, -75, 15, -15, 75, 75, -15]], ['Quasi-isotropic', [0, 45, -45, 90, 90, -45, 45, 0]]];
    let st, disc, L, forms = [[0, 0, 0]], pick = 0, k = [0, 0, 0], vel = [0, 0, 0];
    try { st = new GLX.Stage(canvas); disc = new GLX.Disc(st); } catch (e) { noGL(canvas); }
    let wake = () => {};
    if (st) wake = live(canvas, (dt, dirty) => {
      const goal = forms[pick]; let moving = false;
      if (calm.matches) k = goal.slice(); else for (let n = 0; n < 4; n++) for (let i = 0; i < 3; i++) { const h = dt / 4; vel[i] += (260 * (goal[i] - k[i]) - 9 * vel[i]) * h; k[i] += vel[i] * h; if (Math.abs(vel[i]) > 1e-6 || Math.abs(goal[i] - k[i]) > 1e-7) moving = true; }
      if (!moving && !dirty) return;
      const R = +$('radius').value, z = .55 + .45 * R / 60, d = 3.5 / Math.min(1, st.asp) / z, cp = Math.cos(view.pitch);
      st.begin(); st.camera([d * cp * Math.sin(view.yaw), -d * cp * Math.cos(view.yaw), d * Math.sin(view.pitch)], [0, 0, 0], .62, [0, 0, 1], [0, .06]);
      disc.draw(k, R, Math.max(.008, L.h / R), lam.stack[0], lam.stack[lam.stack.length - 1]);
      return moving ? false : undefined;
    });
    /* stack[0] is drawn on top; the theory counts from the bottom */
    const solve = () => {
      const R = +$('radius').value, old = k.slice(); L = CF.abd(lam.stack.slice().reverse()); forms = CF.shapes(L, R);
      pick = forms.reduce((b, f, i) => Math.hypot(f[0] - old[0], f[1] - old[1], f[2] - old[2]) < Math.hypot(forms[b][0] - old[0], forms[b][1] - old[1], forms[b][2] - old[2]) ? i : b, 0);
      $('rad-out').textContent = R + ' mm'; $('radius').setAttribute('aria-valuetext', R + ' millimeters'); describe(); polar(); wake();
    };
    const describe = () => {
      const R = +$('radius').value, f = forms[pick], mean = (f[0] + f[1]) / 2, dev = Math.hypot((f[0] - f[1]) / 2, f[2] / 2), p = [mean + dev, mean - dev].sort((x, y) => Math.abs(y) - Math.abs(x));
      /* direction of the stronger curvature, from -90 to 90 degrees */
      let turn = (Math.atan2(f[2], f[0] - f[1]) * 90 / Math.PI + (p[0] === mean + dev ? 0 : 90)) % 180; turn = (turn > 90.5 ? turn - 180 : turn < -89.5 ? turn + 180 : turn).toFixed(0).replace(/^-0$/, '0').replace('-', '−');
      const flat = Math.abs(p[0]) < 1e-7, cyl = !flat && Math.abs(p[1]) < .25 * Math.abs(p[0]);
      $('disc-tag').textContent = flat ? (L.coupled ? 'Flat, though the stack is not symmetric. The cooling strains cancel, but pull it and it will twist or bend. Winckler described such stacks in 1985.' : 'Flat. Nothing in this stack couples stretching to bending.') : `${cyl ? 'Close to a cylinder' : p[0] * p[1] < 0 ? 'A saddle' : 'A dish'}, bend radius ${(1 / Math.abs(p[0])).toFixed(0)} mm, curling ${p[0] > 0 ? 'up' : 'down'} along ${turn}°. ${forms.length > 1 ? 'It has ' + (forms.length === 2 ? 'two' : forms.length) + ' stable shapes.' : 'It has one stable shape.'}`;
      $('snap').setAttribute('aria-disabled', String(forms.length < 2)); $('snap').textContent = forms.length < 2 ? 'Nothing to snap to' : 'Snap it';
      const c = L.cte.map(v => v * 1e6), g = v => (Math.abs(v) < .005 ? 0 : v).toFixed(1).replace('-', '−');
      $('lam-out').innerHTML = [['Thickness', L.h.toFixed(3).replace(/0$/, '') + ' mm'], ['Stiffness along 0°, held flat', CF.modulus(L, 0).toFixed(0) + ' GPa'], ['Stiffness along 90°, held flat', CF.modulus(L, 90).toFixed(0) + ' GPa'], ['Expansion, 0° and 90°, small disc free to warp', g(c[0]) + ' and ' + g(c[1]) + ' ppm/K'], ['Rim rises and falls by', (Math.abs(p[0] - p[1]) * R * R / 2).toFixed(2) + ' mm']].map(([a, b]) => `<div><dt>${a}</dt><dd>${b}</dd></div>`).join('');
    };
    const plies = () => { $('stack').innerHTML = lam.stack.map((a, i) => `<button type="button" data-i="${i}" aria-label="Ply ${i + 1}, ${a} degrees. Turn it 15 degrees" style="background-image:repeating-linear-gradient(${-a}deg,rgba(255,255,255,.17) 0 1px,transparent 1px 5px,rgba(126,162,255,.2) 5px 6px,transparent 6px 9px)"><span>${String(a).replace('-', '−')}°</span></button>`).join(''); $('ply-add').setAttribute('aria-disabled', String(lam.stack.length >= 8)); $('ply-del').setAttribute('aria-disabled', String(lam.stack.length <= 2));
      [...$('presets').children].forEach((b, i) => b.setAttribute('aria-pressed', String(SETS[i][1].join() === lam.stack.join()))); };
    const change = () => { plies(); solve(); };
    $('stack').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; const i = +b.dataset.i; let a = lam.stack[i] + 15; if (a > 90) a -= 180; lam.stack[i] = a; change(); $('stack').children[i].focus(); });
    $('ply-add').addEventListener('click', () => { if (lam.stack.length < 8) { lam.stack.push(0); change(); } }); $('ply-del').addEventListener('click', () => { if (lam.stack.length > 2) { lam.stack.pop(); change(); } });
    $('presets').innerHTML = SETS.map(([n], i) => `<button type="button" data-i="${i}">${n}</button>`).join('');
    $('presets').addEventListener('click', e => { const b = e.target.closest('button'); if (b) { lam.stack = SETS[b.dataset.i][1].slice(); change(); } });
    $('radius').addEventListener('input', solve); $('snap').addEventListener('click', () => { if (forms.length < 2) return; pick = (pick + 1) % forms.length; describe(); wake(); });
    if (st) turnable(canvas, view, wake);
    const polar = () => {
      const svg = $('polar'), w = svg.clientWidth || 260, h = 230, cx = w / 2, cy = h / 2, R = Math.min(w / 2 - 30, h / 2 - 18), vals = Array.from({ length: 181 }, (_, i) => CF.modulus(L, i * 2)), peak = Math.max(...vals), top = peak > 100 ? 200 : peak > 50 ? 100 : 50;
      const pt = (v, i) => { const t = i * 2 * Math.PI / 180, r = R * v / top; return (cx + r * Math.cos(t)).toFixed(1) + ' ' + (cy - r * Math.sin(t)).toFixed(1); };
      svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
      svg.innerHTML = [.5, 1].map(q => `<circle cx="${cx}" cy="${cy}" r="${R * q}" fill="none" stroke="var(--line)"/><text x="${cx + R * q * .707 + 3}" y="${cy - R * q * .707 - 3}" fill="var(--dim)" font-size="14">${top * q}</text>`).join('') + `<path d="M${cx - R} ${cy}H${cx + R}M${cx} ${cy - R}V${cy + R}" stroke="var(--line)"/><path d="M${vals.map(pt).join('L')}Z" fill="var(--mark)" fill-opacity=".3" stroke="var(--act)" stroke-width="2"/><text x="${cx + R + 5}" y="${cy + 4}" fill="var(--dim)" font-size="14">0°</text><text x="${cx}" y="${cy - R - 5}" text-anchor="middle" fill="var(--dim)" font-size="14">90°</text>`;
    };
    new ResizeObserver(() => { if (L) polar(); }).observe($('polar'));
    lam.set = s => { lam.stack = s; change(); }; change(); k = forms[pick].slice();
  });

  /* ---------- tolerance box ---------- */
  guard('heat', () => {
    const cv = $('heat'), B = CF.BOX, NX = 60, NY = 40, val = [], lo = [B.tf[0], B.Ef[0]], sp = [B.tf[1] - B.tf[0], B.Ef[1] - B.Ef[0]], m = { l: 58, r: 8, t: 8, b: 44 };
    for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) val.push(CF.boxMargin(lo[0] + sp[0] * i / (NX - 1), lo[1] + sp[1] * j / (NY - 1)));
    const mix = (a, b, t) => `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * t)).join()})`, grey = [236, 238, 241];
    const tint = v => v >= 0 ? mix(grey, [31, 75, 224], clamp(v / .0067, 0, 1) ** .8) : mix(grey, [197, 48, 15], clamp(-v / .0014, 0, 1) ** .6);
    let geo, moved = false, px = .5, py = .5; const draw = () => {
      const d = devicePixelRatio || 1, w = cv.clientWidth, h = cv.clientHeight, g = cv.getContext('2d'); if (!w) return; cv.width = w * d; cv.height = h * d; g.scale(d, d);
      const W = w - m.l - m.r, H = h - m.t - m.b; geo = { W, H };
      const o = document.createElement('canvas'); o.width = NX; o.height = NY; const q = o.getContext('2d');
      for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) { q.fillStyle = tint(val[j * NX + i]); q.fillRect(i, NY - 1 - j, 1, 1); }
      g.imageSmoothingQuality = 'high'; g.drawImage(o, m.l, m.t, W, H);
      g.font = '14px Archivo, Arial'; g.fillStyle = css(document.querySelector('.peel'), '--dim'); g.textAlign = 'left'; g.fillText('0.065', m.l, h - 24); g.textAlign = 'right'; g.fillText('0.077', w - m.r, h - 24); g.textAlign = 'center'; g.fillText('strip thickness, in', m.l + W / 2, h - 24);
      g.textAlign = 'right'; g.fillText('14,400', m.l - 6, m.t + 12); g.fillText('14,000', m.l - 6, m.t + H - 2); g.save(); g.translate(14, m.t + H / 2); g.rotate(-Math.PI / 2); g.textAlign = 'center'; g.fillText('stiffness, ksi', 0, 0); g.restore();
      const mark = (x, y, t, ax, ay) => { const X = m.l + W * x, Y = m.t + H * (1 - y); g.beginPath(); g.arc(X, Y, 6, 0, 7); g.fillStyle = '#121416'; g.fill(); g.lineWidth = 2; g.strokeStyle = '#fff'; g.stroke(); g.font = '700 15px Archivo, Arial'; g.textAlign = ax < 0 ? 'right' : 'left'; const tw = g.measureText(t).width, tx = X + 14 * ax, ty = Y + ay; g.fillStyle = '#fff'; g.fillRect(ax < 0 ? tx - tw - 5 : tx - 5, ty - 15, tw + 10, 21); g.fillStyle = '#121416'; g.fillText(t, tx, ty); };
      mark(.012, .02, 'passes', 1, -6); mark(.988, .02, 'passes', -1, -6); mark(.012, .98, 'passes', 1, 16); mark(.988, .98, 'passes', -1, 16); mark(.5, .5, 'fails', 1, 5);
      if (moved) for (const [c, l] of [['#fff', 5], ['#121416', 2]]) { g.beginPath(); g.arc(m.l + W * px, m.t + H * (1 - py), 10, 0, 7); g.lineWidth = l; g.strokeStyle = c; g.stroke(); }
    };
    const say = who => { const t = lo[0] + sp[0] * px, E = lo[1] + sp[1] * py, v = CF.boxMargin(t, E); $('heat-out').innerHTML = `${who}, ${t.toFixed(4)} in and ${Math.round(E).toLocaleString('en-US')} ksi: <b>${v < 0 ? 'fails' : 'passes'} by ${Math.abs(v).toFixed(4)} kip-ft</b> (${Math.abs(v * 1355.82).toFixed(1)} N·m) against a demand of ${B.demand} kip-ft (552 kN·m).`; };
    const mid = () => { px = py = .5; moved = false; draw(); say('Middle of the box'); };
    const point = e => { const r = cv.getBoundingClientRect(); px = clamp((e.clientX - r.left - m.l) / geo.W, 0, 1); py = clamp(1 - (e.clientY - r.top - m.t) / geo.H, 0, 1); moved = true; draw(); say('At this point'); };
    cv.addEventListener('pointermove', point); cv.addEventListener('pointerdown', point);
    cv.addEventListener('keydown', e => { const d = { ArrowLeft: [-.05, 0], ArrowRight: [.05, 0], ArrowUp: [0, .05], ArrowDown: [0, -.05] }[e.key]; if (!d) return; e.preventDefault(); px = clamp(px + d[0], 0, 1); py = clamp(py + d[1], 0, 1); moved = true; draw(); say('At this point'); });
    cv.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') mid(); }); new ResizeObserver(draw).observe(cv); document.fonts?.ready.then(draw); mid();
  });

  /* ---------- impedance arcs ---------- */
  guard('cole', () => {
    const S = [['Wet', '#1fa89a', { Rinf: 11.9, R0: 310, tau: 3.2e-6, alpha: .72 }], ['Bonded', '#3f74ff', { Rinf: 12, R0: 420, tau: 1.5e-6, alpha: .75 }], ['Debonded', '#ff5a36', { Rinf: 12.1, R0: 890, tau: 1.1e-6, alpha: .68 }]];
    const draw = () => {
      const svg = $('cole'), w = svg.clientWidth, h = svg.clientHeight, l = 46, b = 46, f = 10 ** ($('hz').value / 10); if (!w) return;
      const x = v => l + v / 960 * (w - l - 8), y = v => h - b - v / 330 * (h - b - 26), dot = S.map(c => CF.cole(f, c[2]));
      $('hz-out').textContent = f < 1e3 ? f.toFixed(0) + ' Hz' : f < 1e6 ? +(f / 1e3).toPrecision(2) + ' kHz' : +(f / 1e6).toPrecision(2) + ' MHz';
      $('hz').setAttribute('aria-valuetext', $('hz-out').textContent); svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
      svg.innerHTML = [0, 200, 400, 600, 800].map(v => `<path d="M${x(v)} ${h - b}v6" stroke="var(--dim)"/><text x="${x(v)}" y="${h - b + 22}" text-anchor="middle" fill="var(--dim)" font-size="14">${v}</text>`).join('') + [100, 200, 300].map(v => `<path d="M${l} ${y(v)}H${w - 8}" stroke="var(--line)"/><text x="${l - 8}" y="${y(v) + 4}" text-anchor="end" fill="var(--dim)" font-size="14">${v}</text>`).join('') +
        `<path d="M${l} ${h - b}H${w - 8}" stroke="var(--dim)"/><text x="${w - 8}" y="${h - 6}" text-anchor="end" fill="var(--dim)" font-size="14">resistance, Ω</text><text x="0" y="14" fill="var(--dim)" font-size="14">capacitive reactance, Ω</text>` +
        S.map(([n, c, p], i) => { const P = []; for (let e = 0; e <= 9.5; e += .05) { const z = CF.cole(10 ** e, p); P.push(x(z[0]).toFixed(1) + ' ' + y(z[1]).toFixed(1)); } return `<path d="M${P.join('L')}" fill="none" stroke="${c}" stroke-width="2.5"/><circle cx="${x(dot[i][0])}" cy="${y(dot[i][1])}" r="7" fill="${c}" stroke="var(--bg)" stroke-width="2"/>`; }).join('') +
        S.map(([n, , p]) => { const top = CF.cole(1 / (2 * Math.PI * p.tau), p); return `<text x="${x(top[0])}" y="${y(top[1]) - 10}" text-anchor="middle" fill="var(--ink)" stroke="var(--bg)" stroke-width="5" paint-order="stroke" font-weight="700" font-size="15">${n}</text>`; }).join('');
    };
    $('hz').addEventListener('input', draw); new ResizeObserver(draw).observe($('cole'));
  });

  /* ---------- lists ---------- */
  const PR = (repo, n, t) => `<a href="https://github.com/aska-physical/${repo}/${n ? 'pull/' + n : ''}">${t || repo}</a>`;
  $('fail-table').tBodies[0].innerHTML = [
    ['Folding straight in, with fixed cables', 'Two cables in twelve would have to stretch far past breaking.', '13.2% stretch against about 2%', 'Avoidable: turn the octahedra first, or let two cables out. Calculated, not built. <a href="https://github.com/aska-physical/cf-world/tree/main/research/turn-first">Study</a>'],
    ['Mast two cells wide, on ball joints', 'Two loose motions remain in every bay, and cable tension cannot stop them.', '2 per bay against 0', `With the base clamped, four short struts per bay stop them for about 3% more mass, but need a latch. Pins may do it with no struts. ${PR('cfrp-masts', 9, 'Pull request 9')}`],
    ['Bare carbon dowels in the end anchor', 'They shear at the crack, at an assumed strength.', '128 kN against 27 kN', `Switched to 8 mm steel bolts. ${PR('cfrp-truss', 8, 'Pull request 8')}`],
    ['Sixteen steel dowels, no sleeves', 'The first row takes far more than its share.', '1.70 against 1.02 times average', `Stiffness is assumed. Test first. ${PR('cfrp-truss', 13, 'Pull request 13')}`],
    ['Strengthened beam, worked example', 'Strong enough, but the concrete is overstressed in everyday service.', '3.38 ksi against 2.40', `Recorded as a failed design. ${PR('cfrp-strengthening', 25, 'Pull request 25')}`],
    ['Vaulted floor collar', 'Punching shear when one bay is loaded and the next is empty.', '107% of capacity', `Needs a wider capital. Not designed. ${PR('funi-floors', 0)}`],
    ['Data hall roof', 'The carbon and memory-steel tie lets the arch move too much under live load.', 'span/187 against span/360', `A stiffer tie would fix it. ${PR('funi-frame', 5, 'Pull request 5')}`],
    ['Duct reed on piezo film alone', 'Too little power to run a sensor.', '0.048 mW against 0.080', `Magnet and coil added. ${PR('venturi-collars', 0)}`]
  ].map(r => '<tr>' + r.map(c => `<td>${c}</td>`).join('') + '</tr>').join('');
  $('tests').innerHTML = [
    ['Pull ten single dowels', 'Bonded 8 mm steel bolts at 45°, load against slip, one at a time.', 'It gives the stiffness and, more important, the scatter. The twenty-dowel anchor allows ±10% with everything else at its worst. If real dowels differ by much more, that design is dead.'],
    ['Fold two small blocks by hand', 'Eight cells of 125 mm each, two each way, with 24 cables that do not stretch. One block has pins, the other ball joints.', 'With pins it should not fold until four of the cables are let out. With ball joints it should give way by turning when pushed, and reach the packed state if guided through the 60° turn. If the pinned block folds with every cable tight, or the guided one jams, our geometry misses something.'],
    ['Crush short K13D2U tubes', 'Lengths of about 52 mm, end-potted, strain-gauged for bending.', 'Every strut in the mast rests on an assumed compressive strength of 350 MPa. A lower number resizes the whole boom.'],
    ['Shake a joint', 'One collar joint, load cycled through zero, slop measured in microns.', 'The mast stiffness assumes perfect joints. In deployable booms the joints usually decide.'],
    ['Hide a debond', 'Three beams: one sound, one with release film under the strip, one soaked. Four-wire contacts on all.', 'The impedance arcs on this page are assumed. This would replace all three with measured ones.'],
    ['Put a reed in a duct', 'One M55J reed, a laser on the tip, air from 1 to 6 m/s.', 'Power goes with amplitude squared. We assumed the tip reaches a 4 mm stop. At half that, the power drops to a quarter.']
  ].map(([t, a, b]) => `<li><h3>${t}</h3><p class="k">${a}</p><p>${b}</p></li>`).join('');
  $('projects').innerHTML = [
    ['cfrp-masts', 'Folding lattice masts and booms'], ['cfrp-truss', 'Truss-anchored strengthening kits for concrete'], ['cfrp-strengthening', 'Beam strengthening to ACI 440, with proofs over tolerance boxes'],
    ['fibral-rigidity', 'How to grade bars in a carbon lattice for stiffness'], ['composite-laminate-clt-tsai-wu-certs', 'Laminate theory in exact fractions'], ['impedence-analyzers', 'Electrical checks on bondlines'],
    ['funi-floors', 'Thin vaulted floors'], ['funi-frame', 'Data hall walls, roof and rack seats'], ['venturi-collars', 'Sensor power from duct airflow']
  ].map(([n, t]) => `<li><a href="https://github.com/aska-physical/${n}">${n.replace(/-/g, '-<wbr>')}</a><p>${t}</p></li>`).join('');

  /* On claude.ai a new version reloads the page: put the reader's settings back. */
  guard('state', () => {
    const ids = ['fold-s', 'fold-balls', 'r-turn', 'r-direct', 'd16', 'd18', 'd20', 'kd', 'sleeves', 'extra', 'scatter', 'radius', 'hz'], hot = window.claude?.hot; if (!hot) return;
    hot.snapshot?.(() => ({ v: ids.map(i => { const e = $(i); return e.type === 'range' ? e.value : e.checked; }), stack: lam.stack }));
    hot.ready?.(d => { if (!d?.v) return; ids.forEach((i, n) => { const e = $(i); if (e.type === 'range') e.value = d.v[n]; else e.checked = d.v[n]; e.dispatchEvent(new Event('input', { bubbles: true })); }); if (Array.isArray(d.stack)) lam.set?.(d.stack); });
  });
}
