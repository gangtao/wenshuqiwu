/* 首页右上角的宣传动画“学会这条线”，纯 Canvas，8 秒一个循环，不依赖任何外部资源。
   散点图（数据）→ 一条细线分三步逼近这些点，误差线越缩越短（学习）
   → 毛笔一笔写实，把点串成珠子，尽头落下一颗红点 → 坐标轴隐去，线舞起来 → 散回原处。
   画面是时间的函数 draw(ctx, t)，没有内部状态，所以可以画任意一帧。
   颜色取自页面的 CSS 变量，深浅色都跟着变。点一下画布可以暂停或继续。 */
(function () {
  var cv = document.getElementById('hero-canvas');
  if (!cv || !cv.getContext) return;
  var ctx = cv.getContext('2d');

  var SW = 500, SH = 400, T = 8, STILL = 4.15;          // 设计尺寸、循环长度、静止时画的那一帧
  var TAU = Math.PI * 2;
  function cl(x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
  function seg(t, a, b) { return cl((t - a) / (b - a)); }
  function ez(x) { x = cl(x); return x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; }
  function back(x) { x = cl(x); var k = 1.4; return 1 + (k + 1) * Math.pow(x - 1, 3) + k * Math.pow(x - 1, 2); }
  function lerp(a, b, k) { return a + (b - a) * k; }
  function rnd(i) { var x = Math.sin(i * 78.233 + 1.7) * 43758.5453; return x - Math.floor(x); }

  var col = { ink: '#24211c', red: '#b23a2a', muted: '#7a7166', bg: '#f6f2ea' }, stamp = 0;
  function colors() {
    var now = Date.now(); if (now - stamp < 500) return; stamp = now;
    var s = getComputedStyle(document.documentElement);
    col.ink = s.getPropertyValue('--ink').trim() || col.ink;
    col.red = s.getPropertyValue('--accent').trim() || col.red;
    col.muted = s.getPropertyValue('--muted').trim() || col.muted;
    col.bg = s.getPropertyValue('--bg').trim() || col.bg;      // 画面没有外框，直接落在页面背景上
  }

  /* 时间表（秒） */
  var LEARN = [[1.0, 1.45], [1.6, 2.05], [2.2, 2.65]];  // 细线的三步
  var INK0 = 2.7, INK1 = 4.0;                           // 毛笔从左写到右
  var DANCE0 = 4.0, DANCE1 = 6.5;                       // 起舞
  var OUT0 = 6.4, OUT1 = 7.3;                           // 线从左边收走，点散回去

  var N = 11, X0 = 60, XW = 388;
  function X(u) { return X0 + XW * u; }
  // 细线先后的四个样子：平线、斜线、弯线、贴合数据的曲线
  function f0() { return 214; }
  function f1(u) { return 286 - 132 * u; }
  function f2(u) { return 300 - 176 * Math.pow(u, 1.25); }
  function f3(u) { return 296 - 176 * Math.pow(u, 1.5) + 22 * Math.sin(u * Math.PI * 2.2); }
  function fit(u, t) {
    var a = back(seg(t, LEARN[0][0], LEARN[0][1])), b = back(seg(t, LEARN[1][0], LEARN[1][1])), d = back(seg(t, LEARN[2][0], LEARN[2][1]));
    return lerp(lerp(lerp(f0(u), f1(u), a), f2(u), b), f3(u), d);
  }
  function wave(u, t) {
    var A = 38 * Math.pow(Math.sin(Math.PI * seg(t, DANCE0, DANCE1)), 1.2);
    return A * Math.sin(TAU * (1.4 * u - (t - DANCE0) * .62)) * Math.pow(Math.sin(Math.PI * Math.min(1, cl(u) * 1.05)), .5);
  }
  var dots = [];
  for (var k = 0; k < N; k++) dots.push({ u: (k + .55) / (N + .9), dx: (rnd(k + 3) - .5) * 22, dy: (rnd(k + 31) - .5) * 92 });

  // 那一笔：中间粗，两头尖
  function brush(c, curve, tail, head) {
    if (head <= tail) return;
    var n = 90, L = [], R = [], i;
    for (i = 0; i <= n; i++) {
      var u = lerp(tail, head, i / n), p = curve(u), q = curve(u + .004);
      var nx = -(q[1] - p[1]), ny = q[0] - p[0], m = Math.hypot(nx, ny) || 1;
      var w = (1 + 5.6 * Math.pow(Math.sin(Math.PI * cl(u)), .7)) * Math.min(1, (head - u) / .05 + .08) * Math.min(1, (u - tail) / .05 + .08);
      L.push([p[0] + nx / m * w, p[1] + ny / m * w]); R.push([p[0] - nx / m * w, p[1] - ny / m * w]);
    }
    c.fillStyle = col.ink; c.beginPath(); c.moveTo(L[0][0], L[0][1]);
    for (i = 1; i <= n; i++) c.lineTo(L[i][0], L[i][1]);
    for (i = n; i >= 0; i--) c.lineTo(R[i][0], R[i][1]);
    c.closePath(); c.fill();
  }
  // 数据点；串到线上以后变成空心的珠子
  function dot(c, x, y, r, on, red) {
    c.globalAlpha = red ? 1 : lerp(.5, 1, cl(on));
    c.fillStyle = red ? col.red : col.ink; c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill();
    c.globalAlpha = 1;
    if (!red && on > .05) { c.fillStyle = col.bg; c.beginPath(); c.arc(x, y, r * .5 * cl(on), 0, TAU); c.fill(); }
  }

  function scene(c, t) {
    colors();
    function curve(u) { return [X(u), f3(u) + wave(u, t)]; }
    var head = ez(seg(t, INK0, INK1)), tail = ez(seg(t, OUT0, OUT1)), span = INK1 - INK0, i, k, d, on, p;

    // 坐标轴：起舞时隐去，收尾时回来
    var chart = cl(1 - ez(seg(t, 3.9, 4.5)) + ez(seg(t, 6.9, 7.7)));
    c.strokeStyle = col.muted; c.lineWidth = 1.2; c.lineCap = 'round'; c.globalAlpha = .55 * chart;
    c.beginPath(); c.moveTo(38.5, 62); c.lineTo(38.5, 340.5); c.lineTo(470, 340.5);
    for (i = 1; i <= 7; i++) { c.moveTo(38.5 + i * 56, 340.5); c.lineTo(38.5 + i * 56, 345.5); }
    for (i = 1; i <= 4; i++) { c.moveTo(38.5, 340.5 - i * 60); c.lineTo(33.5, 340.5 - i * 60); }
    c.stroke(); c.globalAlpha = 1;

    // 学习中的细线，和每个点到线的误差线
    var thin = seg(t, .7, 1.0) * (1 - seg(t, INK1, INK1 + .2));
    if (thin > 0) {
      for (k = 0; k < N; k++) {
        d = dots[k]; on = ez(seg(t, INK0 + d.u * span - .15, INK0 + d.u * span + .2));
        if (on >= 1) continue;
        var x = X(d.u) + d.dx, y = f3(d.u) + d.dy + Math.sin(t / T * TAU + k * 1.3) * 4;
        c.strokeStyle = col.red; c.globalAlpha = .5 * thin * (1 - on); c.lineWidth = 1.2;
        c.beginPath(); c.moveTo(x, y); c.lineTo(x, fit((x - X0) / XW, t)); c.stroke();
      }
      if (head < 1) {
        c.strokeStyle = col.ink; c.globalAlpha = .8 * thin; c.lineWidth = 1.6;
        c.beginPath();
        for (i = 0; i <= 60; i++) { var uu = lerp(head, 1, i / 60); if (i) c.lineTo(X(uu), fit(uu, t)); else c.moveTo(X(uu), fit(uu, t)); }
        c.stroke();
      }
      c.globalAlpha = 1;
    }

    brush(c, curve, tail, head);

    for (k = 0; k < N; k++) {
      d = dots[k];
      on = back(seg(t, INK0 + d.u * span - .12, INK0 + d.u * span + .3)) * (1 - ez(seg(t, OUT0 + d.u * .9 - .05, OUT0 + d.u * .9 + .45)));
      p = curve(d.u);
      var drift = Math.sin(t / T * TAU + k * 1.3) * 4;
      dot(c, p[0] + d.dx * (1 - on), p[1] + (d.dy + drift) * (1 - on), 5.2 * (1 + .25 * cl(on) * Math.sin(Math.PI * cl(on))), on, false);
    }

    // 线的尽头：一颗红点
    var r = back(seg(t, INK1 - .15, INK1 + .2)) * (1 - ez(seg(t, 7.15, 7.5)));
    if (r > 0) { p = curve(1); dot(c, p[0], p[1], 9 * r, 1, true); }
  }

  /* 运行：尺寸、循环、暂停、减少动态效果 */
  var W = 0, dpr = 1;
  function size() {
    var r = cv.getBoundingClientRect();
    if (!r.width) return false;
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    W = Math.round(r.width);
    cv.width = W * dpr; cv.height = Math.round(r.height) * dpr;
    return true;
  }
  function draw(t) {
    t = ((t % T) + T) % T;
    var s = W / SW * dpr;
    ctx.setTransform(s, 0, 0, s, 0, 0);
    ctx.clearRect(0, 0, SW, SH);
    scene(ctx, t);
  }
  var still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  var clock = 0, prev = 0, on = true, raf = 0;
  function frame(now) {
    raf = 0;
    if (prev) clock += Math.min(.1, (now - prev) / 1000);
    prev = now; draw(clock);
    if (on && !document.hidden) raf = requestAnimationFrame(frame);
  }
  function kick() {
    if (!W) return;
    if (still) { draw(STILL); return; }
    if (!raf && on && !document.hidden) { prev = 0; raf = requestAnimationFrame(frame); }
  }
  function start() { if (size()) kick(); }
  if ('IntersectionObserver' in window) new IntersectionObserver(function (es) { on = es[0].isIntersecting && !cv.classList.contains('paused'); if (!W) size(); kick(); }).observe(cv);
  document.addEventListener('visibilitychange', kick);
  var rt;
  window.addEventListener('resize', function () {
    clearTimeout(rt);
    rt = setTimeout(function () { if (Math.round(cv.getBoundingClientRect().width) !== W && size()) draw(still ? STILL : clock); }, 150);
  });
  // 换深浅色时，暂停或静止的画面也要跟着换颜色
  new MutationObserver(function () { stamp = 0; if (W && (still || !on)) draw(still ? STILL : clock); }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  cv.addEventListener('click', function () { if (still) return; cv.classList.toggle('paused'); on = !cv.classList.contains('paused'); kick(); });
  start();

  // 供截图和调试用：停下循环，画指定的一帧
  window.heroAnim = { draw: function (t) { on = false; if (raf) { cancelAnimationFrame(raf); raf = 0; } clock = t; if (W || size()) draw(t); }, total: T };
})();
