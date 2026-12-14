/*
 * Draws the shared background across the whole master canvas, in either
 * direction, plus the meter and timeline components. Deterministic.
 * Anything with class "route" is checked by render.js so it never crosses text.
 */
(() => {
  const NS = "http://www.w3.org/2000/svg";
  const master = document.getElementById("master");
  const { width, height, slides, direction } = master.dataset;
  const w = +width, h = +height, n = +slides, across = direction === "horizontal";
  const W = across ? w * n : w, H = across ? h : h * n;
  const accent = getComputedStyle(document.documentElement).getPropertyValue("--accent").trim();
  document.documentElement.style.setProperty("--w", `${w}px`);
  document.documentElement.style.setProperty("--h", `${h}px`);

  const el = (parent, name, attrs) => {
    const node = document.createElementNS(NS, name);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    parent.appendChild(node);
    return node;
  };
  let seed = 4228;
  const rand = () => {
    seed = (seed + 0x6D2B79F5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };

  const bg = document.getElementById("bg-art");
  Object.entries({ width: W, height: H, viewBox: `0 0 ${W} ${H}` }).forEach(([k, v]) => bg.setAttribute(k, v));
  const defs = el(bg, "defs", {});

  // Warm glows on alternating sides of the boundaries
  for (let i = 0; i <= n; i++) {
    const g = el(defs, "radialGradient", { id: `g${i}` });
    [[0, 1], [0.35, 0.55], [0.7, 0.14], [1, 0]].forEach(([offset, a]) =>
      el(g, "stop", { offset, "stop-color": accent, "stop-opacity": a * (i % 2 ? 0.1 : 0.17) }));
    const side = i % 2 ? 0 : 1;
    el(bg, "ellipse", {
      cx: across ? i * w : side * w, cy: across ? side * h : i * h,
      rx: 580, ry: 580, fill: `url(#g${i})`,
    });
  }

  // Grid. 216px divides neither slide length evenly, so it never restarts
  const grid = el(bg, "g", { stroke: "#F8F8F8", "stroke-width": 1, opacity: 0.045 });
  for (let x = 108.5; x < W; x += 216) el(grid, "path", { d: `M${x} 0V${H}` });
  for (let y = 108.5; y < H; y += 216) el(grid, "path", { d: `M0 ${y}H${W}` });

  // Paired diagonals crossing each boundary
  for (let i = 1; i < n; i++) {
    const B = i * (across ? w : h);
    const [x1, y1, x2, y2] = across
      ? [B - 70, h * 0.04, B + 50, h * 0.26]
      : [w * 0.65, B - 220, w * 0.65 + 260, B + 190];
    [0, 34].forEach((d, j) => el(bg, "path", {
      class: "route", d: `M${x1 + d} ${y1}L${x2 + d} ${y2}`,
      stroke: accent, "stroke-width": j ? 1 : 2, opacity: j ? 0.25 : 0.45,
    }));
  }

  // The thread: one unbroken line. Reroute it around your content.
  let d;
  if (across) {
    // runs under the footer, swelling up through the empty margins at each boundary
    d = `M0 ${h - 30}`;
    for (let i = 1; i < n; i++) {
      const B = i * w;
      d += `L${B - 90} ${h - 30}C${B - 20} ${h - 30} ${B - 60} ${h * 0.55} ${B} ${h * 0.55}`;
      d += `C${B + 60} ${h * 0.55} ${B + 20} ${h - 30} ${B + 90} ${h - 30}`;
    }
    d += `L${W - w * 0.3} ${h - 30}`;
  } else {
    // runs in the right gutter, swinging inward just after each boundary
    const g = w - 48;
    d = `M${w} ${h * 0.5}C${g} ${h * 0.6} ${g} ${h * 0.6} ${g} ${h * 0.7}`;
    for (let i = 1; i < n; i++) {
      const B = i * h;
      d += `L${g} ${B - 70}C${g} ${B + 30} ${w - 190} ${B + 20} ${w - 190} ${B + 110}`;
      d += `C${w - 190} ${B + 200} ${g} ${B + 190} ${g} ${B + 300}`;
    }
    d += `L${g} ${H - 190}`;
  }
  el(bg, "path", { class: "route", d, fill: "none", stroke: accent, "stroke-width": 2, opacity: 0.6 });

  // Film grain
  const canvas = document.getElementById("grain");
  canvas.width = W; canvas.height = H;
  const ctx = canvas.getContext("2d");
  const img = ctx.createImageData(W, H);
  for (let i = 0; i < img.data.length; i += 4) {
    img.data[i] = img.data[i + 1] = img.data[i + 2] = rand() < 0.5 ? 0 : 255;
    img.data[i + 3] = Math.floor(rand() * 11);
  }
  ctx.putImageData(img, 0, 0);

  // <div class="meter" data-value="60">: 100 marks, value of them lit
  document.querySelectorAll(".meter").forEach(m => {
    const size = m.clientWidth, svg = el(m, "svg", { height: 48 });
    for (let i = 0; i < 100; i++) {
      const tall = (i + 1) % 10 === 0;
      el(svg, "rect", {
        x: (i * size / 100).toFixed(1), y: tall ? 0 : 12, width: 4, height: tall ? 48 : 36,
        fill: i < +m.dataset.value ? accent : "#F8F8F8", opacity: i < +m.dataset.value ? 1 : 0.2,
      });
    }
  });

  // <div class="timeline" data-steps="30" data-start="TODAY" data-end="+30 DAYS">
  document.querySelectorAll(".timeline").forEach(t => {
    const size = t.clientWidth, steps = +t.dataset.steps, svg = el(t, "svg", { height: 40 });
    el(svg, "path", { d: `M0 20H${size}`, stroke: accent, "stroke-width": 2 });
    for (let i = 0; i <= steps; i++) {
      const x = 1 + i * (size - 2) / steps, major = i === 0 || i === steps || i % 10 === 0;
      el(svg, "path", { d: `M${x} ${major ? 6 : 14}V${major ? 34 : 26}`, stroke: accent, "stroke-width": 2 });
    }
    el(svg, "circle", { cx: 9, cy: 20, r: 9, fill: "#F8F8F8" });
    const labels = document.createElement("div");
    [t.dataset.start, t.dataset.end].forEach(text => {
      labels.appendChild(document.createElement("span")).textContent = text;
    });
    t.appendChild(labels);
  });
})();
