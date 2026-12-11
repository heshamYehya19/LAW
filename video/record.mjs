// Records the real LAW SIMPLY site scene-by-scene (1920x1080 @30fps) into video/build/scenes/*.mp4.
// Drives actual interactions in Chrome; adds only a cursor overlay + camera zoom (CSS transform on <body>).
//   E2E_NODE_MODULES=<dir with puppeteer-core> node video/record.mjs
import fs from 'node:fs';
import path from 'node:path';
import { spawn, execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const require = createRequire(process.env.E2E_NODE_MODULES ? path.join(process.env.E2E_NODE_MODULES, 'x.js') : import.meta.url);
const puppeteer = require('puppeteer-core');

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const BUILD = path.join(ROOT, 'build');
const SCENES = path.join(BUILD, 'scenes');
fs.mkdirSync(SCENES, { recursive: true });
const FF = execFileSync('python', ['-c', 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())']).toString().trim();
const BASE = process.env.SITE || 'http://localhost:5179/';
const DUR = JSON.parse(fs.readFileSync(path.join(BUILD, 'durations.json'), 'utf8'));
const LEAD = 0.35, TAIL = 0.55; // narration starts LEAD s into a scene; scene lasts at least narration + LEAD + TAIL
const QUESTION = 'صاحب الشغل أنهى عقد العمل بدون إشعار';
const only = process.argv.slice(2);

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ---------- overlay helpers injected into the page (cursor, ripple, camera, eased scroll) ----------
const OVERLAY = () => {
  if (window.__demo) return;
  const css = document.createElement('style');
  css.textContent = `
    html{background:#fdfbf6;scroll-behavior:auto!important}
    #demo-cursor{position:fixed;left:0;top:0;width:28px;height:28px;z-index:2147483647;pointer-events:none;
      transition:opacity .35s ease;filter:drop-shadow(0 3px 6px rgba(0,0,0,.28));will-change:transform}
    .demo-ripple{position:fixed;z-index:2147483646;pointer-events:none;width:14px;height:14px;margin:-7px 0 0 -7px;border-radius:50%;
      border:3px solid #cfa95a;background:rgba(207,169,90,.25);animation:demoRipple .6s ease-out forwards}
    @keyframes demoRipple{to{transform:scale(4.2);opacity:0}}
    body.demo-cam{transition:transform var(--cam-ms,900ms) cubic-bezier(.65,0,.35,1);transform-origin:0 0;will-change:transform}
    ::-webkit-scrollbar{display:none}`;
  document.documentElement.appendChild(css);
  const c = document.createElement('div');
  c.id = 'demo-cursor';
  c.innerHTML = '<svg viewBox="0 0 28 28" width="28" height="28"><path d="M4 2 L4 22 L9.5 17 L13 25.5 L16.5 24 L13 15.8 L20.5 15.8 Z" fill="#fff" stroke="#0b2618" stroke-width="1.6" stroke-linejoin="round"/></svg>';
  document.documentElement.appendChild(c);
  window.__cur = { x: 1100, y: 480 };
  const place = () => { c.style.transform = `translate(${window.__cur.x - 4}px, ${window.__cur.y - 2}px)`; };
  place();
  const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
  window.__cursorTo = (x, y, ms) => new Promise((res) => {
    const sx = window.__cur.x, sy = window.__cur.y, t0 = performance.now();
    // slight arc for a natural hand movement
    const mx = (sx + x) / 2 + (y - sy) * 0.08, my = (sy + y) / 2 - (x - sx) * 0.08;
    const step = (now) => {
      const t = Math.min(1, (now - t0) / ms), e = ease(t), u = 1 - e;
      window.__cur.x = u * u * sx + 2 * u * e * mx + e * e * x;
      window.__cur.y = u * u * sy + 2 * u * e * my + e * e * y;
      place();
      t < 1 ? requestAnimationFrame(step) : res();
    };
    requestAnimationFrame(step);
  });
  window.__ripple = () => {
    const r = document.createElement('div');
    r.className = 'demo-ripple';
    r.style.left = window.__cur.x + 'px'; r.style.top = window.__cur.y + 'px';
    document.documentElement.appendChild(r);
    setTimeout(() => r.remove(), 700);
  };
  window.__cursorShow = (v) => { c.style.opacity = v ? '1' : '0'; };
  window.__scrollTo = (y, ms) => new Promise((res) => {
    const sy = window.scrollY, t0 = performance.now();
    const max = document.documentElement.scrollHeight - innerHeight;
    y = Math.max(0, Math.min(max, y));
    const step = (now) => { const t = Math.min(1, (now - t0) / ms); window.scrollTo(0, sy + (y - sy) * ease(t)); t < 1 ? requestAnimationFrame(step) : res(); };
    requestAnimationFrame(step);
  });
  window.__demo = true;
  window.__cam = (sel, scale, ms, pad) => {
    const b = document.body;
    b.style.setProperty('--cam-ms', ms + 'ms');
    b.classList.add('demo-cam');
    if (!sel) { b.style.transform = 'none'; return; }
    const el = typeof sel === 'string' ? document.querySelector(sel) : sel;
    if (!el) return;
    const prev = b.style.transform; b.style.transition = 'none'; b.style.transform = 'none';
    const r = el.getBoundingClientRect(); void b.offsetWidth; b.style.transition = ''; b.style.transform = prev;
    const s = scale || Math.min(1.6, (innerWidth * 0.86) / (r.width + (pad || 0)), (innerHeight * 0.8) / (r.height + (pad || 0)));
    const cx = r.left + r.width / 2 + scrollX, cy = r.top + r.height / 2 + scrollY;
    let tx = innerWidth / 2 + scrollX - s * cx, ty = innerHeight / 2 + scrollY - s * cy;
    const W = document.documentElement.scrollWidth, H = document.documentElement.scrollHeight;
    tx = Math.min(scrollX, Math.max(scrollX + innerWidth - s * W, tx));      // keep page edges off-screen
    ty = Math.min(scrollY, Math.max(scrollY + innerHeight - s * H, ty));
    b.style.transform = `translate(${tx}px, ${ty}px) scale(${s})`;
  };
};

// ---------- recording ----------
let latest = null;
async function startCapture(page) {
  const cdp = await page.createCDPSession();
  cdp.on('Page.screencastFrame', (f) => {
    latest = Buffer.from(f.data, 'base64');
    cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
  });
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 94, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1 });
  return cdp;
}

async function recordScene(id, page, actions) {
  if (only.length && !only.includes(id)) return null;
  const out = path.join(SCENES, `${id}.mp4`);
  const ff = spawn(FF, ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', '30', '-c:v', 'mjpeg', '-i', '-',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '15', '-pix_fmt', 'yuv420p', '-r', '30', out], { stdio: ['pipe', 'inherit', 'inherit'] });
  let frames = 0, recording = true;
  console.log(`  [${id}] start at`, await page.evaluate(() => location.hash.slice(0, 40)));
  if (process.env.DEBUG_SHOTS) await page.screenshot({ path: path.join(BUILD, `start-${id}.png`) });
  const t0 = Date.now();
  const pump = (async () => {
    while (recording) {
      const due = Math.floor(((Date.now() - t0) / 1000) * 30);
      while (frames < due && latest) { ff.stdin.write(latest); frames++; }
      await sleep(8);
    }
  })();
  const minDur = (DUR[id] ?? 0) + LEAD + TAIL;
  const at = (s) => sleep(Math.max(0, t0 + s * 1000 - Date.now())); // wait until scene time s
  await actions(at);
  await at(minDur);
  recording = false;
  await pump;
  ff.stdin.end();
  await new Promise((r) => ff.on('close', r));
  const secs = frames / 30;
  console.log(`${id}: ${secs.toFixed(2)}s (narration ${DUR[id]}s)`);
  return { id, secs };
}

// ---------- interaction helpers ----------
async function center(page, sel) {
  return page.evaluate((s) => {
    const el = typeof s === 'string' ? document.querySelector(s) : null;
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { x: r.left + r.width / 2, y: r.top + r.height / 2, top: r.top + scrollY, h: r.height };
  }, sel);
}
async function byText(page, tag, text) {
  const h = await page.evaluateHandle((t, x) => [...document.querySelectorAll(t)].find((e) => e.textContent.trim().includes(x) && e.offsetParent !== null), tag, text);
  return h.asElement();
}
async function moveToEl(page, el, ms = 900, dx = 0, dy = 0) {
  const p = await el.evaluate((e) => { const r = e.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; });
  const x = p.x + dx, y = p.y + dy;
  await Promise.all([page.evaluate((x, y, ms) => window.__cursorTo(x, y, ms), x, y, ms), page.mouse.move(x, y, { steps: Math.max(4, Math.round(ms / 40)) })]);
  return { x, y };
}
async function click(page, el, ms = 800) {
  await moveToEl(page, el, ms);
  await page.evaluate(() => window.__ripple());
  await sleep(120);
  await el.click();
}
const scrollTo = (page, y, ms = 900) => page.evaluate((y, ms) => window.__scrollTo(y, ms), y, ms);
async function scrollToEl(page, sel, offset = 120, ms = 1000) {
  const top = await page.evaluate((s) => { const e = document.querySelector(s); return e ? e.getBoundingClientRect().top + scrollY : 0; }, sel);
  await scrollTo(page, top - offset, ms);
}
const cam = (page, sel, scale, ms = 900, pad = 0) => page.evaluate((s, sc, ms, pad) => window.__cam(s, sc, ms, pad), sel, scale ?? null, ms, pad);
const camOff = (page, ms = 800) => page.evaluate((ms) => window.__cam(null, 1, ms), ms);
const cursor = (page, v) => page.evaluate((v) => window.__cursorShow(v), v);

// ---------- main ----------
const browser = await puppeteer.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
  args: ['--lang=ar', '--window-size=1440,810', '--hide-scrollbars', '--force-color-profile=srgb', '--font-render-hinting=none'],
  defaultViewport: { width: 1440, height: 810, deviceScaleFactor: 4 / 3 }, // renders 1920x1080 pixels, larger UI
});
const page = await browser.newPage();
const ctx = browser.defaultBrowserContext();
await ctx.overridePermissions(new URL(BASE).origin, ['clipboard-read', 'clipboard-write', 'clipboard-sanitized-write']);
const dl = await page.createCDPSession();
const DL_DIR = path.join(BUILD, 'download');
fs.rmSync(DL_DIR, { recursive: true, force: true });
fs.mkdirSync(DL_DIR, { recursive: true });
await dl.send('Browser.setDownloadBehavior', { behavior: 'allow', downloadPath: DL_DIR });
const errors = [];
page.on('pageerror', (e) => errors.push(e.message));

// clean state: no previous history shown on the homepage
await page.goto(BASE, { waitUntil: 'networkidle0' });
await page.evaluate(() => { try { localStorage.clear(); } catch { /* ignore */ } });
await page.goto(BASE + '#/', { waitUntil: 'networkidle0' });
await page.evaluate(() => document.fonts.ready);
await page.evaluate(OVERLAY);
await page.waitForFunction(() => /مادة من/.test(document.querySelector('[data-home-stats]')?.textContent ?? ''), { timeout: 10000 }).catch(() => {});
await sleep(500);
await startCapture(page);
await sleep(400);

const results = [];

// 1. Homepage
results.push(await recordScene('s01_home', page, async (at) => {
  await at(0.2);
  const h1 = await page.$('h1');
  page.evaluate(() => window.__cursorTo(930, 230, 1600));
  await at(0.8); await cam(page, 'main h1', 1.28, 1300);
  await at(3.6); await camOff(page, 1100);
  await at(4.4); await moveToEl(page, await page.$('form'), 1300, 200, -20);
  await at(5.4); await cam(page, 'form', 1.18, 1100);
  await at(7.4); await camOff(page, 900);
  void h1;
}));

// 2. Topics
results.push(await recordScene('s02_topics', page, async (at) => {
  const grid = await page.evaluate(() => { const b = [...document.querySelectorAll('button[aria-pressed]')].find((x) => x.textContent.includes('العمل')); return b.getBoundingClientRect().top + scrollY; });
  await scrollTo(page, grid - 330, 1000);
  const labor = await page.evaluateHandle(() => [...document.querySelectorAll('button[aria-pressed]')].find((x) => x.textContent.includes('العمل')));
  await at(1.1); await click(page, labor.asElement(), 800);
  await at(2.4);
  const chip = await page.$('a[href^="#/answer"]');
  if (chip) await moveToEl(page, chip, 900);
  await at(3.2); await cam(page, 'section .max-w-4xl:last-of-type', 1.25, 1000);
  await at(5.3); await camOff(page, 700);
}));

// 3. Ask question (type in Arabic; hover the mic button — not clicked: no microphone in the recording environment)
results.push(await recordScene('s03_ask', page, async (at) => {
  await scrollTo(page, 260, 900);
  await at(0.9);
  const ta = await page.$('#q');
  await click(page, ta, 700);
  await cam(page, 'form', 1.3, 900);
  await at(1.9);
  for (const ch of QUESTION) { await page.keyboard.type(ch); await sleep(ch === ' ' ? 55 : 62); }
  await at(Math.max(4.6, 0));
  await camOff(page, 700);
  const mic = await byText(page, 'button', 'اسأل بصوتك');
  if (mic) { await at(5.0); await moveToEl(page, mic, 800); }
  await at(6.6);
  const submit = await page.$('button[type=submit]');
  await moveToEl(page, submit, 700);
}));

// 4. Results
results.push(await recordScene('s04_results', page, async (at) => {
  await page.evaluate(() => window.__ripple());
  await (await page.$('button[type=submit]')).click();
  await page.waitForSelector('[data-evidence]', { timeout: 15000 });
  await page.evaluate(() => window.__cursorTo(1120, 400, 900));
  await at(1.6); await cam(page, 'main section[aria-labelledby="exp"]', 1.22, 1200);
  await at(3.4); await page.evaluate(() => window.__scrollTo(scrollY + 120, 1400));
  await at(6.0); await camOff(page, 900);
}));

// 5. Layout: caveats + disclaimer
results.push(await recordScene('s05_layout', page, async (at) => {
  await scrollTo(page, 150, 800);
  const aside = await page.$('main aside');
  await at(0.6); await moveToEl(page, aside, 1100, 0, -120);
  await at(1.4); await cam(page, 'main aside', 1.3, 1200);
  await at(4.4); await cam(page, 'main aside [role=note]', 1.6, 1000);
  await at(6.9); await camOff(page, 800);
}));

// 6. Evidence card: source, page, version, method, verification
results.push(await recordScene('s06_source', page, async (at) => {
  await scrollToEl(page, '[data-evidence]', 110, 1200);
  await at(1.4); await cam(page, '[data-evidence] header', 1.35, 1100);
  await at(3.6); await cam(page, '[data-evidence] dl', 1.12, 1200);
  await at(4.6);
  const link = await page.$('[data-evidence] dl a');
  if (link) await moveToEl(page, link, 900);
  await at(7.9); await camOff(page, 900);
}));

// 7. Text-to-speech controls (browser SpeechSynthesis)
results.push(await recordScene('s07_audio', page, async (at) => {
  await scrollToEl(page, 'main section[aria-labelledby="exp"]', 100, 1000);
  await at(1.0);
  const play = await byText(page, 'button', 'استمع للشرح');
  await page.evaluate((e) => e.scrollIntoView({ block: 'center' }), play);
  await click(page, play, 800);
  await cam(page, '[aria-label="الاستماع للشرح"]', 1.5, 900);
  await at(3.8);
  const pause = await byText(page, 'button', 'إيقاف مؤقت');
  if (pause) { await page.evaluate(() => window.__ripple()); await pause.click(); }
  await at(5.0);
  const stop = await page.evaluateHandle(() => [...document.querySelectorAll('button')].find((b) => b.textContent.trim() === 'إيقاف'));
  if (stop.asElement()) { await page.evaluate(() => window.__ripple()); await stop.asElement().click(); }
  await at(5.8); await camOff(page, 700);
}));

// 8. Interactive simulation
results.push(await recordScene('s08_sim', page, async (at) => {
  await scrollToEl(page, '#simulation', 40, 1100);
  await at(1.2);
  for (let i = 0; i < 6; i++) {
    const radio = (await page.$$('#simulation [role=radio]'))[0];
    if (!radio) { console.log('  sim: no choices at step', i, '| sim present:', !!(await page.$('#simulation'))); break; }
    await click(page, radio, i === 0 ? 700 : 420);
    await sleep(i === 0 ? 1300 : 750);
    const next = await page.evaluateHandle(() => [...document.querySelectorAll('#simulation button')].find((b) => /المرحلة التالية|عرض الخلاصة/.test(b.textContent)));
    if (!next.asElement()) break;
    const last = await next.evaluate((b) => b.textContent.includes('عرض الخلاصة'));
    await click(page, next.asElement(), 380);
    await sleep(220);
    if (last) break;
  }
  await sleep(300);
  await cam(page, '#simulation .bg-forest-900', 1.08, 1000);
  await sleep(1300);
  await camOff(page, 600);
}));

// 9. Copy + PDF download, then show the real generated PDF
let pdfFile = null;
results.push(await recordScene('s09_pdf', page, async (at) => {
  await scrollToEl(page, 'main section[aria-labelledby="exp"]', 100, 1000);
  const copy = await byText(page, 'button', 'نسخ الإجابة');
  await page.evaluate((e) => e.scrollIntoView({ block: 'center' }), copy);
  await cam(page, 'main section[aria-labelledby="exp"] .no-print', 1.7, 900);
  await at(1.0); await click(page, copy, 700);
  await at(2.0);
  const pdfBtn = await byText(page, 'button', 'تنزيل تقرير PDF');
  await click(page, pdfBtn, 600);
  for (let t = 0; t < 80 && !pdfFile; t++) { await sleep(150); pdfFile = fs.readdirSync(DL_DIR).find((f) => f.endsWith('.pdf')); }
  await sleep(600);
  await camOff(page, 500);
  // render first page of the actual downloaded PDF and show it
  if (pdfFile) {
    const png = path.join(BUILD, 'pdf-page1.png');
    execFileSync('python', ['-c', `import fitz,sys;d=fitz.open(sys.argv[1]);d[0].get_pixmap(dpi=150).save(sys.argv[2])`, path.join(DL_DIR, pdfFile), png]);
    const b64 = fs.readFileSync(png).toString('base64');
    await page.evaluate((b64) => {
      const v = document.createElement('div');
      v.id = 'demo-pdf';
      v.style.cssText = 'position:fixed;inset:0;z-index:2147483640;background:rgba(11,38,24,.78);display:flex;align-items:flex-start;justify-content:center;opacity:0;transition:opacity .5s';
      v.innerHTML = `<div style="position:absolute;top:22px;right:40px;font:600 18px 'IBM Plex Sans Arabic',sans-serif;color:#fdfbf6;background:rgba(0,0,0,.35);padding:8px 16px;border-radius:999px">معاينة ملف PDF الذي تم تنزيله</div>`
        + `<img src="data:image/png;base64,${b64}" style="width:820px;margin-top:40px;border-radius:6px;box-shadow:0 30px 80px rgba(0,0,0,.45);transform:translateY(0);transition:transform 4s ease-out">`;
      document.documentElement.appendChild(v);
      requestAnimationFrame(() => { v.style.opacity = '1'; setTimeout(() => { v.querySelector('img').style.transform = 'translateY(-260px)'; }, 400); });
    }, b64);
    await cursor(page, false);
    await sleep(3200);
  }
}));

// 10. Data status page
results.push(await recordScene('s10_data', page, async (at) => {
  await page.evaluate(() => { document.getElementById('demo-pdf')?.remove(); });
  await page.evaluate(() => { location.hash = '#/data'; });
  await page.waitForSelector('[data-stats]', { timeout: 10000 });
  await page.evaluate(() => window.scrollTo(0, 0));
  await cursor(page, true);
  await at(0.8); await cam(page, '[data-stats]', 1.12, 1100);
  await at(3.4); await camOff(page, 800);
  await at(4.0); await page.evaluate(() => window.__scrollTo(560, 1500));
}));

// 11. Outro: homepage + logo
results.push(await recordScene('s11_outro', page, async (at) => {
  await page.evaluate(() => { location.hash = '#/'; });
  await page.waitForSelector('main h1');
  await page.evaluate(() => window.scrollTo(0, 0));
  await cursor(page, false);
  await at(0.3); await cam(page, 'header a[aria-label]', 2.0, 1500);
  await at(2.6); await camOff(page, 1200);
}));

await browser.close();
fs.writeFileSync(path.join(BUILD, 'scenes.json'), JSON.stringify(results.filter(Boolean), null, 1));
console.log('pdf:', pdfFile, '| page errors:', errors.length ? errors.join(' | ') : 'none');
