/* 首页右上角的宣传动画（纯 Canvas，无依赖）。
   一群数字像声波一样涌来，依次聚成“智能体、论文、开源、数据”，最后聚成“起舞”，配一条飘动的绸带。
   每个粒子的位置都是时间的函数，没有累积状态，所以可以从任意时刻画出任意一帧。 */
(function () {
  var cv = document.getElementById('hero-canvas');
  if (!cv || !cv.getContext) return;
  var cap = document.getElementById('hero-cap');
  var ctx = cv.getContext('2d');
  var root = document.documentElement;

  var SCENES = [
    { d: 3.8, cap: '数据、论文、代码，每天涌来' },
    { d: 3.0, word: '智能体', cap: '智能体是怎么干活的' },
    { d: 3.0, word: '论文', cap: '论文到底说了什么' },
    { d: 3.0, word: '开源', cap: '开源社区这周在做什么' },
    { d: 3.0, word: '数据', cap: '数据工程绕不开的老问题' },
    { d: 6.0, word: '起舞', dance: true, cap: '闻数起舞，把这些事讲明白' }
  ];
  var TR = 1.25, TOTAL = 0;
  SCENES.forEach(function (s) { s.t0 = TOTAL; TOTAL += s.d; });

  var W = 0, H = 0, dpr = 1, N = 0;
  var seed, spd, jit, sgn, size, digit;          // 每个粒子的固定属性
  var col = {}, atlas = {}, CELL = 14;

  function cssVar(n) { return getComputedStyle(root).getPropertyValue(n).trim(); }
  function rnd(i, k) { var x = Math.sin(i * 127.1 + k * 311.7) * 43758.5453; return x - Math.floor(x); }
  function ease(x) { x = x < 0 ? 0 : x > 1 ? 1 : x; return x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; }

  function readColors() {
    col = { ink: cssVar('--ink'), accent: cssVar('--accent'), teal: cssVar('--teal'), muted: cssVar('--muted') };
    ['teal', 'muted'].forEach(function (k) {
      var c = document.createElement('canvas');
      c.width = CELL * 10 * dpr; c.height = CELL * dpr;
      var g = c.getContext('2d');
      g.scale(dpr, dpr);
      g.fillStyle = col[k];
      g.font = '600 11px ui-monospace, "SF Mono", Menlo, Consolas, monospace';
      g.textAlign = 'center'; g.textBaseline = 'middle';
      for (var d = 0; d < 10; d++) g.fillText(String(d), d * CELL + CELL / 2, CELL / 2 + .5);
      atlas[k] = c;
    });
  }

  // 把一个词画到离屏画布上，从笔画里均匀取 N 个点
  function sample(s) {
    var c = document.createElement('canvas');
    c.width = W; c.height = H;
    var g = c.getContext('2d', { willReadFrequently: true });
    var n = s.word.length;
    var fs = Math.min(H * (s.dance ? .5 : .52), W * .88 / n);
    g.font = '900 ' + fs + 'px "Songti SC","STSong","Noto Serif SC","Source Han Serif SC","Noto Serif CJK SC",serif';
    g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText(s.word, W / 2, H * (s.dance ? .4 : .5));
    var data = g.getImageData(0, 0, W, H).data, pts = [];
    for (var y = 0; y < H; y += 2) for (var x = 0; x < W; x += 2)
      if (data[(y * W + x) * 4 + 3] > 120) pts.push(x, y);
    var m = pts.length / 2;
    s.x = new Float32Array(N); s.y = new Float32Array(N);
    s.nChar = s.dance ? Math.floor(N * .84) : N;
    // 洗牌后按顺序取点，笔画上的点才铺得均匀
    var order = new Uint32Array(m), i, j, tmp;
    for (i = 0; i < m; i++) order[i] = i;
    for (i = m - 1; i > 0; i--) { j = Math.floor(rnd(i, s.t0 + 3) * (i + 1)); tmp = order[i]; order[i] = order[j]; order[j] = tmp; }
    for (i = 0; i < N; i++) {
      if (!m) { s.x[i] = W / 2; s.y[i] = H / 2; continue; }
      var k = order[i % m];
      s.x[i] = pts[k * 2] + rnd(i, 5) * 1.6;
      s.y[i] = pts[k * 2 + 1] + rnd(i, 6) * 1.6;
    }
  }

  function setup() {
    var r = cv.getBoundingClientRect();
    if (!r.width) return false;
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    W = Math.round(r.width); H = Math.round(r.height);
    cv.width = W * dpr; cv.height = H * dpr;
    N = W < 380 ? 2600 : 4200;
    seed = new Float32Array(N); spd = new Float32Array(N); jit = new Float32Array(N);
    sgn = new Float32Array(N); size = new Float32Array(N); digit = new Uint8Array(N);
    for (var i = 0; i < N; i++) {
      seed[i] = rnd(i, 1); spd[i] = .05 + rnd(i, 2) * .05; jit[i] = rnd(i, 3) - .5;
      sgn[i] = rnd(i, 4) < .5 ? -1 : 1; size[i] = 1.3 + rnd(i, 7) * .8; digit[i] = Math.floor(rnd(i, 8) * 10);
    }
    SCENES.forEach(function (s) { if (s.word) sample(s); });
    readColors();
    return true;
  }

  // 场景 s 里第 i 个粒子在时刻 t 的位置，结果写进 P：[x, y, 透明度]
  var P = [0, 0, 1], Q = [0, 0, 1];
  function pos(s, i, t, o) {
    if (!s.word) {                                   // 数字像声波一样流过
      var lane = i % 5;
      var u = (seed[i] + t * spd[i]) % 1;
      var x = u * (W + 60) - 30;
      var env = .55 + .45 * Math.sin(t * 1.7 + lane * 1.3);
      o[0] = x;
      o[1] = H * .5 + (lane - 2) * H * .1 + Math.sin(x * .022 - t * 2.4 + lane * .9) * H * .075 * env + jit[i] * 10;
      o[2] = Math.max(0, Math.min(1, Math.min(x, W - x) / 36)) * (i % 8 === 0 ? .95 : 0);   // 流动时只显示八分之一
      return;
    }
    if (s.dance && i >= s.nChar) {                   // 绸带
      var v = (i - s.nChar) / (N - s.nChar);
      o[0] = W * (.07 + .86 * v) + jit[i] * 3;
      // 绸带：中线是一条行进的波，宽度随扭转变化
      o[1] = H * .82 + Math.sin(v * 7.5 - t * 2.6) * H * .055 * (.5 + v) + Math.cos(v * 3 - t * 1.3) * H * .02 + jit[i] * (2 + 20 * Math.abs(Math.sin(v * 5.5 - t * 1.6)));
      o[2] = .85;
      return;
    }
    var tx = s.x[i], ty = s.y[i];
    if (s.dance) {                                   // 字随节拍摆动
      o[0] = tx + Math.sin(t * 1.3 + ty * .03) * 3;
      o[1] = ty + Math.sin(t * 2.6 - tx * .02) * H * .024;
    } else {
      o[0] = tx + Math.sin(t * 2 + i) * .6;
      o[1] = ty + Math.cos(t * 2.3 + i * 1.7) * .6;
    }
    o[2] = 1;
  }

  var curScene = -1;
  function draw(t) {
    t = ((t % TOTAL) + TOTAL) % TOTAL;
    var si = 0;
    for (var k = 0; k < SCENES.length; k++) if (t >= SCENES[k].t0) si = k;
    var s = SCENES[si], p = SCENES[(si + SCENES.length - 1) % SCENES.length], lt = t - s.t0;
    if (si !== curScene) {
      curScene = si;
      if (cap) { cap.classList.remove('show'); void cap.offsetWidth; cap.textContent = s.cap; cap.classList.add('show'); }
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    var last = '';
    for (var i = 0; i < N; i++) {
      var delay = s.word ? s.x[i] / W * .5 + seed[i] * .25 : seed[i] * .6;
      var e = ease((lt - delay) / TR);
      var x, y, a;
      if (e >= 1) { pos(s, i, t, P); x = P[0]; y = P[1]; a = P[2]; }
      else {
        pos(p, i, t, Q); pos(s, i, t, P);
        var dx = P[0] - Q[0], dy = P[1] - Q[1], sw = Math.sin(Math.PI * e) * .16 * sgn[i];
        x = Q[0] + dx * e - dy * sw; y = Q[1] + dy * e + dx * sw;
        a = Q[2] + (P[2] - Q[2]) * e;
      }
      if (a < .02) continue;
      var from = e < .5 ? p : s;                     // 前半程保持上一幕的样子
      ctx.globalAlpha = a;
      if (!from.word) {
        ctx.drawImage(atlas[(i >> 3) % 3 ? 'teal' : 'muted'], digit[i] * CELL * dpr, 0, CELL * dpr, CELL * dpr, x - CELL / 2, y - CELL / 2, CELL, CELL);
      } else {
        var c = from.dance ? (i >= from.nChar ? col.teal : col.accent) : col.ink;
        if (c !== last) { ctx.fillStyle = c; last = c; }
        var z = size[i];
        ctx.fillRect(x - z / 2, y - z / 2, z, z);
      }
    }
    ctx.globalAlpha = 1;
  }

  var still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  var STILL_T = SCENES[5].t0 + 3.2;
  var clock = 0, prev = 0, visible = true, raf = 0;
  function frame(now) {
    raf = 0;
    if (prev) clock += Math.min(.1, (now - prev) / 1000);
    prev = now;
    draw(clock);
    if (visible && !document.hidden) raf = requestAnimationFrame(frame);
  }
  function kick() {
    if (still) { draw(STILL_T); return; }
    if (!raf && visible && !document.hidden) { prev = 0; raf = requestAnimationFrame(frame); }
  }
  function start() {
    if (!setup()) return;
    kick();
  }

  if ('IntersectionObserver' in window)
    new IntersectionObserver(function (es) { visible = es[0].isIntersecting; kick(); }).observe(cv);
  document.addEventListener('visibilitychange', kick);
  var rt;
  window.addEventListener('resize', function () { clearTimeout(rt); rt = setTimeout(function () { if (Math.round(cv.getBoundingClientRect().width) !== W) start(); }, 150); });
  new MutationObserver(function () { readColors(); if (still) draw(STILL_T); }).observe(root, { attributes: true, attributeFilter: ['data-theme'] });
  if (window.matchMedia) {
    var mq = matchMedia('(prefers-color-scheme: dark)'), onScheme = function () { readColors(); if (still) draw(STILL_T); };
    if (mq.addEventListener) mq.addEventListener('change', onScheme);
  }
  // 点一下：暂停或继续
  cv.addEventListener('click', function () { if (still) return; visible = !visible; cv.classList.toggle('paused', !visible); kick(); });

  window.heroAnim = { draw: draw, total: TOTAL };
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(start); else start();
})();
