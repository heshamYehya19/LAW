// Browser test for the redesigned frontend (Playwright). Needs the API (:8787) and `vite preview` (:4173) running.
//   PLAYWRIGHT_DIR=<node_modules containing playwright> CHROME_PATH=<chrome> node e2e/redesign.e2e.mjs [baseUrl]
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(path.join(process.env.PLAYWRIGHT_DIR || path.resolve('node_modules'), 'x.js'));
const { chromium } = require('playwright');
const B = process.argv[2] || 'http://localhost:4173/';
const OUT = path.resolve(process.env.E2E_OUT || 'e2e-out'); fs.mkdirSync(OUT, { recursive: true });
const results = []; const errs = [];
const check = (name, ok, detail = '') => { results.push({ name, ok, detail }); console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? ' — ' + detail : ''}`); };

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
async function page(ctx, hash, name) {
  const p = await ctx.newPage();
  p.on('pageerror', (e) => errs.push(`${name}: ${e.message}`));
  await p.goto(B + hash); await p.waitForLoadState('networkidle'); await p.waitForTimeout(400);
  return p;
}
async function done(p, name) {
  const over = await p.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
  check(`${name}: no horizontal overflow`, !over);
  check(`${name}: dir=rtl`, (await p.getAttribute('html', 'dir')) === 'rtl');
  await p.screenshot({ path: path.join(OUT, name + '.png') }); await p.close();
}

const d = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const ROUTES = ['', 'assistant', 'simulator', 'reports', 'data', 'how', 'about', 'faq', 'disclaimer', 'history'];
for (const r of ROUTES) {
  const p = await page(d, '#/' + r, r || 'home');
  check(`#/${r}: has h1`, (await p.locator('h1').count()) > 0);
  await done(p, r || 'home');
}

// Home → assistant submission (AI not configured → truthful retrieval fallback)
{
  const p = await page(d, '#/', 'home-submit');
  await p.fill('#q', 'صاحب العمل أنهى عقد العمل بدون إشعار'); await p.keyboard.press('Enter');
  await p.waitForURL(/assistant/); await p.waitForSelector('text=ملخص الإجابة', { timeout: 15000 });
  check('home search → assistant answer', true);
  check('assistant: original legal text cards', (await p.locator('[id^=src-]').count()) > 0);
  check('assistant: fallback states the reason', (await p.locator('text=نصوص مسترجعة فقط').count()) > 0);
  const n = await p.locator('section >> text=المصادر').count(); check('assistant: sources section', n > 0);
  check('assistant: sources link the stored official file', (await p.locator('a:has-text("النسخة المحفوظة")').first().getAttribute('href') || '').startsWith('/api/original/'));
  await p.close();
}

// AI path UI (test-only interception; real sources from /api/search, claims cite them)
{
  const p = await d.newPage();
  await p.route('**/api/v1/assistant/stream', async (route) => {
    const s = await (await fetch(B + 'api/search?q=' + encodeURIComponent('إنهاء عقد العمل إشعار') + '&limit=3')).json();
    const ans = { claims: [{ text: 'TEST-CLAIM', citations: [s.hits[0].id] }], questions: ['TEST-FOLLOWUP؟'], insufficient_evidence: false, sources: s.hits, retrieval: 'keyword_fts5' };
    await route.fulfill({ status: 200, headers: { 'content-type': 'text/event-stream; charset=utf-8' }, body: `event: answer\ndata: ${JSON.stringify(ans)}\n\nevent: done\ndata: {}\n\n` });
  });
  await p.goto(B + '#/assistant'); await p.fill('#aq', 'ما أحكام إنهاء عقد العمل؟'); await p.keyboard.press('Enter');
  await p.waitForSelector('text=TEST-CLAIM', { timeout: 15000 });
  check('assistant AI: claim rendered with AI badge', (await p.locator('text=شرح بالذكاء الاصطناعي مقيّد بالمصادر').count()) > 0);
  await p.locator('button[aria-label^="افتح المصدر"]').first().click(); check('assistant AI: citation button present', true);
  check('assistant AI: backend follow-up shown', (await p.locator('text=TEST-FOLLOWUP؟').count()) > 0);
  await p.screenshot({ path: path.join(OUT, 'assistant-ai-ui.png') }); await p.close();
}

// Simulator progression
{
  // The judicial simulator replaced the old topic selector; e2e/judicial.e2e.mjs covers it in depth.
  const p = await page(d, '#/simulator', 'sim');
  await p.getByRole('heading', { name: 'اختر قصة لتبدأ' }).waitFor({ timeout: 15000 });
  await p.getByRole('button', { name: /الإجازة المؤجلة/ }).click();
  await p.getByRole('heading', { name: 'الإجازة المؤجلة', exact: true }).waitFor({ timeout: 15000 });
  const choices = p.locator('main button');
  const n = await choices.count(); check('simulator: case opens with actions', n > 0, `${n} buttons`);
  await p.screenshot({ path: path.join(OUT, 'simulator-step.png') }); await p.close();
}

// Reports + PDF download
{
  const p = await page(d, '#/reports', 'reports-flow');
  await p.fill('#rq', 'إنهاء عقد العمل بدون إشعار'); await p.click('form button'); await p.waitForSelector('text=تنزيل PDF', { timeout: 15000 });
  const [dl] = await Promise.all([p.waitForEvent('download', { timeout: 60000 }), p.click('button:has-text("تنزيل PDF")')]);
  const f = path.join(OUT, 'report.pdf'); await dl.saveAs(f);
  check('reports: PDF downloaded', fs.statSync(f).size > 10000, `${fs.statSync(f).size} bytes`);
  await p.close();
}

// FAQ search
{
  const p = await page(d, '#/faq', 'faq-flow');
  const all = await p.locator('details').count(); await p.fill('input[type=search]', 'الخصوصية');
  check('faq: search filters', (await p.locator('details').count()) < all);
  await p.close();
}

// Mobile
const m = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
for (const r of ['', 'assistant', 'how']) await done(await page(m, '#/' + r, 'm-' + (r || 'home')), 'm-' + (r || 'home'));
{
  const p = await page(m, '#/', 'm-menu'); await p.click('button[aria-controls=mnav]');
  check('mobile menu lists all pages', (await p.locator('#mnav a').count()) === 7); await p.screenshot({ path: path.join(OUT, 'm-menu.png') }); await p.close();
}
const t = await browser.newContext({ viewport: { width: 820, height: 1180 } });
await done(await page(t, '#/assistant', 'tablet-assistant'), 'tablet-assistant');

check('no uncaught page errors', errs.length === 0, errs.join(' | '));
await browser.close();
const fail = results.filter((r) => !r.ok).length;
fs.writeFileSync(path.join(OUT, 'results.json'), JSON.stringify(results, null, 2));
console.log(`\n${results.length - fail}/${results.length} checks passed`);
process.exit(fail ? 1 : 0);
