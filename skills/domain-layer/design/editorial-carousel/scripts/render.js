/*
 * Copy next to index.html, then: npm install && node render.js
 * Renders the master canvas once at full size, cuts it into slides without
 * resampling, and builds the contact sheet and PDF. Size, slide count and
 * direction are read from the data-* attributes on #master.
 */
const path = require("path");
const fs = require("fs");
const { pathToFileURL } = require("url");
const { chromium } = require("playwright-core");
const sharp = require("sharp");

const OUT = path.join(__dirname, "export");

function copyFonts() {
  const dest = path.join(__dirname, "fonts");
  fs.mkdirSync(dest, { recursive: true });
  for (const [family, weights] of [["inter", [400, 500, 700, 800]], ["ibm-plex-mono", [400, 500, 600]]]) {
    for (const weight of weights) {
      const file = `${family}-latin-${weight}-normal.woff2`;
      const source = path.join(__dirname, "node_modules", "@fontsource", family, "files", file);
      if (fs.existsSync(source)) fs.copyFileSync(source, path.join(dest, file));
    }
  }
}

async function launch() {
  const channels = process.env.BROWSER_CHANNEL ? [process.env.BROWSER_CHANNEL] : ["msedge", "chrome", "chromium"];
  let last;
  for (const channel of channels) {
    try { return await chromium.launch({ channel }); } catch (e) { last = e; }
  }
  throw last;
}

(async () => {
  copyFonts();
  fs.mkdirSync(OUT, { recursive: true });

  const browser = await launch();
  const page = await browser.newPage({ deviceScaleFactor: 1 });
  const problems = [];
  page.on("pageerror", e => problems.push(`script error: ${e.message}`));
  page.on("requestfailed", r => problems.push(`failed to load: ${r.url()}`));
  const url = pathToFileURL(path.join(__dirname, "index.html")).href;
  await page.goto(url, { waitUntil: "load" });

  const spec = await page.evaluate(() => ({ ...document.getElementById("master").dataset }));
  const W = +spec.width, H = +spec.height, N = +spec.slides, across = spec.direction === "horizontal";
  const MW = across ? W * N : W, MH = across ? H : H * N;
  await page.setViewportSize({ width: MW, height: MH });

  // Pre-flight: slide count, fonts, safe area, text collisions, lines through text
  problems.push(...await page.evaluate(async () => {
    await Promise.allSettled([...document.fonts].map(f => f.load()));
    await document.fonts.ready;
    const issues = [];
    document.fonts.forEach(f => { if (f.status !== "loaded") issues.push(`font not loaded: ${f.family} ${f.weight}`); });

    const slides = [...document.querySelectorAll(".slide")];
    const expected = +document.getElementById("master").dataset.slides;
    if (slides.length !== expected) issues.push(`data-slides is ${expected} but there are ${slides.length} slides`);

    const all = [];
    slides.forEach((slide, i) => {
      const s = slide.getBoundingClientRect();
      const boxes = [];
      const walker = document.createTreeWalker(slide, NodeFilter.SHOW_TEXT);
      while (walker.nextNode()) {
        const node = walker.currentNode, text = node.textContent.trim();
        if (!text) continue;
        const range = document.createRange();
        range.selectNodeContents(node);
        // Trim the empty leading above and below the glyphs
        const inset = parseFloat(getComputedStyle(node.parentElement).fontSize) * 0.14;
        for (const r of range.getClientRects()) {
          boxes.push({ text, owner: node.parentElement.closest("p,h1,h2,h3,li,div"),
            l: r.left, t: r.top + inset, r: r.right, b: r.bottom - inset });
        }
      }
      boxes.forEach((a, j) => {
        if (a.l - s.left < 60 || s.right - a.r < 60 || a.t - s.top < 50 || s.bottom - a.b < 45)
          issues.push(`slide ${i + 1}: "${a.text}" is outside the safe area`);
        boxes.slice(j + 1).forEach(b => {
          if (a.owner === b.owner || a.owner.contains(b.owner) || b.owner.contains(a.owner)) return;
          if (Math.min(a.r, b.r) - Math.max(a.l, b.l) > 4 && Math.min(a.b, b.b) - Math.max(a.t, b.t) > 4)
            issues.push(`slide ${i + 1}: "${a.text}" overlaps "${b.text}"`);
        });
      });
      all.push(...boxes.map(box => ({ ...box, slide: i + 1 })));
    });

    const hit = new Set();
    document.querySelectorAll(".route").forEach(route => {
      for (let d = 0; d <= route.getTotalLength(); d += 4) {
        const p = route.getPointAtLength(d);
        for (const b of all) {
          if (p.x > b.l - 8 && p.x < b.r + 8 && p.y > b.t && p.y < b.b) hit.add(`slide ${b.slide}: a background line crosses "${b.text}"`);
        }
      }
    });
    return [...issues, ...hit];
  }));

  const master = await page.screenshot({ type: "png" });
  await browser.close();
  fs.writeFileSync(path.join(OUT, "master-preview.png"), master);
  const meta = await sharp(master).metadata();
  if (meta.width !== MW || meta.height !== MH) throw new Error(`master is ${meta.width}x${meta.height}, expected ${MW}x${MH}`);

  const slides = [];
  for (let i = 0; i < N; i++) {
    const buf = await sharp(master)
      .extract({ left: across ? i * W : 0, top: across ? 0 : i * H, width: W, height: H })
      .png({ compressionLevel: 9 }).toBuffer();
    fs.writeFileSync(path.join(OUT, `slide-${String(i + 1).padStart(2, "0")}.png`), buf);
    slides.push(buf);
  }

  const cols = Math.min(N, across ? 2 : 3), rows = Math.ceil(N / cols);
  const tw = W / 2, th = H / 2, gap = 36;
  const thumbs = await Promise.all(slides.map(s => sharp(s).resize(tw, th).png().toBuffer()));
  await sharp({ create: { width: tw * cols + gap * (cols + 1), height: th * rows + gap * (rows + 1), channels: 3, background: "#0d0d0d" } })
    .composite(thumbs.map((input, i) => ({ input, left: gap + (i % cols) * (tw + gap), top: gap + Math.floor(i / cols) * (th + gap) })))
    .png({ compressionLevel: 9 })
    .toFile(path.join(OUT, "contact-sheet.png"));

  const printer = await launch();
  const sheet = await printer.newPage();
  await sheet.setContent(
    `<style>@page{size:${W}px ${H}px;margin:0}body{margin:0}img{display:block;width:${W}px;height:${H}px}</style>` +
    slides.map(s => `<img src="data:image/png;base64,${s.toString("base64")}">`).join(""), { waitUntil: "load" });
  await sheet.pdf({ path: path.join(OUT, "carousel.pdf"), preferCSSPageSize: true, printBackground: true });
  await printer.close();

  console.log(problems.length ? "ISSUES:\n" + problems.join("\n") : "Pre-flight clean.");
  console.log(`${N} slides at ${W}x${H}, master ${MW}x${MH}, exported to ${OUT}`);
})().catch(e => { console.error(e); process.exit(1); });
