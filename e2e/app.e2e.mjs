// End-to-end browser test (puppeteer-core + installed Chrome). Needs API (:8787) and Vite running.
//   node e2e/app.e2e.mjs [baseUrl]
// puppeteer-core is resolved from E2E_NODE_MODULES or ./node_modules.
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(process.env.E2E_NODE_MODULES ? path.join(process.env.E2E_NODE_MODULES, 'x.js') : import.meta.url);
const puppeteer = require('puppeteer-core');

const BASE = process.argv[2] || 'http://localhost:5179/';
const CHROME = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const DEMO_Q = process.env.DEMO_Q || 'صاحب العمل أنهى عقد العمل بدون إشعار';
const NOMATCH_Q = 'كيف أعلّم قطتي العزف على البيانو؟';
const OUT = path.resolve(process.env.E2E_OUT || 'e2e-out');
fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(OUT, { recursive: true });

const results = [];
const ok = (name, cond, extra = '') => results.push(`${cond ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const text = (page) => page.evaluate(() => document.body.innerText);

const browser = await puppeteer.launch({ executablePath: CHROME, headless: true, args: ['--lang=ar'] });
const page = await browser.newPage();
if (process.env.E2E_NO_SHOTS) page.screenshot = async () => null; // low-disk mode
const errors = [];
page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));
page.on('console', (m) => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
await page.setViewport({ width: 1366, height: 900 });
const cdp = await page.createCDPSession();
await cdp.send('Browser.setDownloadBehavior', { behavior: 'allow', downloadPath: OUT });
const apiStats = await (await fetch(new URL('/api/stats', BASE))).json();

// 1. Home
await page.goto(BASE, { waitUntil: 'networkidle0' });
ok('home loads', (await page.$eval('h1', (e) => e.textContent)).includes('افهم حقك'));
await page.waitForFunction(() => /مادة من/.test(document.querySelector('[data-home-stats]')?.textContent ?? ''), { timeout: 8000 }).catch(() => {});
const homeStats = await page.$eval('[data-home-stats]', (e) => e.textContent);
ok('home shows live DB counts', homeStats.includes(apiStats.articlesLive.toLocaleString('ar-JO')), homeStats);
ok('home prototype notice', (await text(page)).includes('نموذج تعليمي أولي'));
await page.click('button[type=submit]');
await sleep(150);
ok('empty submit validation', !!(await page.$('[role=alert]')));

// 2. Ask demo question
await page.type('#q', DEMO_Q);
await page.click('button[type=submit]');
await page.waitForFunction(() => document.querySelector('[data-evidence]') || document.querySelector('[data-no-source]'), { timeout: 15000 });
const ev = await page.$$('[data-evidence]');
ok('demo question returns evidence from DB', ev.length > 0, `${ev.length} evidence cards`);
const body = await text(page);
ok('exact extracted text section', body.includes('النص كما استُخرج من الوثيقة الرسمية'));
ok('verification status shown', body.includes('لم يتحقق منه إنسان') || body.includes('موثّق بمراجعة بشرية'));
ok('unverified badge shown', body.includes('يحتاج التحقق'));
ok('page number + version shown', /صفحة \d+|الصفحات \d+/.test(body) && body.includes('النسخة'));
ok('extraction method shown', body.includes('طريقة الاستخراج'));
ok('legislation status not claimed', body.includes('حالة السريان غير مؤكدة'));
ok('disclaimer shown', body.includes('تنبيه تعليمي'));
ok('no AI claim', body.includes('بدون ذكاء اصطناعي'));
const links = await page.$$eval('[data-evidence] a', (as) => as.map((a) => a.href));
ok('official source link is gov.jo', links.some((h) => /\.gov\.jo\//.test(h)));
const orig = links.find((h) => h.includes('/api/original/'));
const origRes = orig ? await page.evaluate(async (u) => { const r = await fetch(u); return [r.status, r.headers.get('content-type'), (await r.arrayBuffer()).byteLength]; }, orig) : null;
ok('preserved original PDF served', !!origRes && origRes[0] === 200 && origRes[1] === 'application/pdf', JSON.stringify(origRes));
await page.screenshot({ path: `${OUT}/answer.png`, fullPage: true });

// 3. Copy
await browser.defaultBrowserContext().overridePermissions(new URL(BASE).origin, ['clipboard-read', 'clipboard-write', 'clipboard-sanitized-write']);
const [copyBtn] = await page.$$('xpath/.//button[contains(., "نسخ الإجابة")]');
await copyBtn.click();
await sleep(300);
const clip = await page.evaluate(() => navigator.clipboard.readText().catch(() => ''));
ok('copy includes source + status', clip.includes('سؤالي:') && clip.includes('gov.jo') && /يحتاج التحقق|غير متحقق|موثّق/.test(clip));

// 4. TTS
const [playBtn] = await page.$$('xpath/.//button[contains(., "استمع للشرح")]');
await playBtn.click();
await sleep(500);
ok('TTS play', (await text(page)).includes('إيقاف مؤقت'));
const [pauseBtn] = await page.$$('xpath/.//button[contains(., "إيقاف مؤقت")]');
await pauseBtn.click(); await sleep(200);
ok('TTS pause', (await text(page)).includes('متابعة'));
const [stopBtn] = await page.$$('xpath/.//button[normalize-space(.)="إيقاف"]');
await stopBtn.click(); await sleep(200);
ok('TTS stop', (await text(page)).includes('استمع للشرح'));

// 5. Simulation uses retrieved evidence
if (await page.$('#simulation')) {
  ok('simulation shows retrieved evidence', !!(await page.$('#simulation [data-sim-evidence]')));
  ok('simulation guidance disclaimer', (await page.$eval('#simulation', (e) => e.innerText)).includes('ليست مستخرجة من النص'));
  const steps = await page.$$eval('#simulation ol[aria-label] li', (l) => l.length);
  for (let i = 0; i < steps; i++) {
    const before = await page.$eval('#simulation [data-bubble]', (e) => e.textContent).catch(() => '');
    await (await page.$$('#simulation [role=radio]'))[0].click();
    await sleep(250);
    const after = await page.$eval('#simulation [data-bubble]', (e) => e.textContent).catch(() => '');
    ok(`sim step ${i + 1} updates scene`, before !== after);
    const [next] = await page.$$('xpath/.//section[@id="simulation"]//button[contains(., "المرحلة التالية") or contains(., "عرض الخلاصة")]');
    await next.click();
    await sleep(250);
  }
  ok('sim summary', (await page.$eval('#simulation', (e) => e.innerText)).includes('خلاصة المحاكاة'));
} else {
  ok('simulation present for topic question', false);
}

// 6. PDF
const [pdfBtn] = await page.$$('xpath/.//button[contains(., "تنزيل تقرير PDF")]');
await pdfBtn.click();
let pdfFile = null;
for (let t = 0; t < 80 && !pdfFile; t++) { await sleep(500); pdfFile = fs.readdirSync(OUT).find((f) => f.endsWith('.pdf')); }
ok('PDF downloaded', !!pdfFile, pdfFile ? `${fs.statSync(path.join(OUT, pdfFile)).size} bytes` : '');

// 7. Honest no-source
await page.goto(BASE + '#/answer?q=' + encodeURIComponent(NOMATCH_Q), { waitUntil: 'networkidle0' });
await page.waitForFunction(() => document.querySelector('[data-evidence]') || document.querySelector('[data-no-source]'), { timeout: 15000 });
ok('no-source response for unrelated question', !!(await page.$('[data-no-source]')) && !(await page.$('[data-evidence]')));

// 8. Article-number search
await page.goto(BASE + '#/answer?q=' + encodeURIComponent('المادة 12 قانون الجمارك'), { waitUntil: 'networkidle0' });
await page.waitForFunction(() => document.querySelector('[data-evidence]') || document.querySelector('[data-no-source]'), { timeout: 15000 });
ok('article-number search', (await text(page)).includes('المادة (12)'));

// 9. Legislation browser + data status
await page.goto(BASE + '#/sources', { waitUntil: 'networkidle0' });
await page.waitForSelector('[data-legislation-list] li', { timeout: 10000 });
const nLeg = (await page.$$('[data-legislation-list] > li')).length;
ok('legislation list = DB count', nLeg === apiStats.legislation, `${nLeg} vs ${apiStats.legislation}`);
(await page.$$('[data-legislation-list] > li button'))[0].click();
await page.waitForSelector('[data-legislation-list] [data-evidence]', { timeout: 10000 }).then(() => ok('legislation expands to articles', true)).catch(() => ok('legislation expands to articles', false));
await page.goto(BASE + '#/data', { waitUntil: 'networkidle0' });
await page.waitForSelector('[data-stats]', { timeout: 10000 });
const dataTxt = await text(page);
ok('data page shows DB counts', dataTxt.includes(String(apiStats.documentsDiscovered)) && dataTxt.includes(String(apiStats.articlesLive)));
ok('data page shows lob blocked', dataTxt.includes('محجوب بحماية'));
await page.screenshot({ path: `${OUT}/data.png`, fullPage: true });

// 10. History, about, mobile
await page.goto(BASE + '#/history', { waitUntil: 'networkidle0' });
ok('history lists questions', (await page.$$('main ul li')).length >= 2);
await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true, deviceScaleFactor: 2 });
for (const [name, url] of [['home', BASE + '#/'], ['answer', BASE + '#/answer?q=' + encodeURIComponent(DEMO_Q)], ['data', BASE + '#/data']]) {
  await page.goto('about:blank');
  await page.goto(url, { waitUntil: 'networkidle0' });
  await sleep(1200);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  ok(`mobile ${name}: no horizontal overflow`, overflow <= 0, `overflow=${overflow}`);
  await page.screenshot({ path: `${OUT}/mobile-${name}.png`, fullPage: true });
}

ok('no runtime errors', errors.filter((e) => !/favicon|fonts\.g/i.test(e)).length === 0, errors.join(' | ').slice(0, 400));
await browser.close();
console.log(results.join('\n'));
console.log(`\n${results.filter((r) => r.startsWith('PASS')).length}/${results.length} passed`);
process.exit(results.some((r) => r.startsWith('FAIL')) ? 1 : 0);
