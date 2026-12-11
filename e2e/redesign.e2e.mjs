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
const ROUTES = ['', 'assistant', 'explorer', 'simulator', 'graph', 'compare', 'reports', 'data', 'how', 'about', 'faq', 'disclaimer', 'history'];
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
  await p.locator('a:has-text("افتح السجل")').first().click(); await p.waitForURL(/explorer\?id=/);
  await p.waitForSelector('text=سجل نسخ الوثيقة', { timeout: 15000 }); check('source link opens real legislation record', true);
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

// Explorer filters + article-number search
{
  const p = await page(d, '#/explorer', 'explorer-flow');
  const before = await p.locator('ul.card li').count();
  await p.selectOption('select[aria-label="نوع التشريع"]', 'law'); const after = await p.locator('ul.card li').count();
  check('explorer: type filter narrows list', after > 0 && after < before, `${before} → ${after}`);
  await p.fill('input[type=search] >> nth=0', 'قانون العمل'); await p.waitForTimeout(200);
  await p.locator('ul.card li button').first().click(); await p.waitForSelector('[data-evidence]', { timeout: 20000 });
  const all = await p.locator('[data-evidence]').count();
  await p.fill('input[type=search] >> nth=1', '3'); await p.waitForTimeout(300);
  const one = await p.locator('[data-evidence]').count();
  check('explorer: article-number search narrows to that article', one < all && one <= 2, `${all} → ${one}`);
  await p.close();
}

// Simulator progression
{
  const p = await page(d, '#/simulator', 'sim');
  await p.click('[role=radio] >> nth=0'); await p.waitForTimeout(1500);
  const choices = p.locator('#sim-title').locator('xpath=ancestor::section[1]').locator('button');
  const n = await choices.count(); check('simulator: steps render choices', n > 0, `${n} buttons`);
  if (n) await choices.first().click();
  await p.screenshot({ path: path.join(OUT, 'simulator-step.png') }); await p.close();
}

// Graph: amendment edges + selection
{
  const p = await page(d, '#/graph', 'graph-flow');
  await p.waitForTimeout(600);
  check('graph: amendment edges drawn from /api/v1/amendments', (await p.locator('line[stroke-dasharray]').count()) > 0);
  await p.getByRole('tab', { name: 'التعديلات' }).click();
  check('graph: relation filter hides type edges', (await p.locator('line:not([stroke-dasharray])').count()) === 0);
  await p.locator('g[role=button]').last().click(); check('graph: node details', (await p.locator('text=اقرأ النصوص').count()) > 0);
  await p.close();
}

// Compare: backend version diff
{
  const p = await page(d, '#/compare', 'compare-flow');
  await p.selectOption('select[aria-label="التشريع"]', { label: (await p.locator('select[aria-label="التشريع"] option').nth(26).textContent()) });
  await p.waitForSelector('select[aria-label="المادة"]', { timeout: 20000 });
  const opts = await p.locator('select[aria-label="المادة"] option').count();
  if (opts > 1) {
    await p.selectOption('select[aria-label="المادة"]', { index: 1 }); await p.waitForSelector('text=موضع تغيير', { timeout: 15000 });
    check('compare: /api/v1/compare result rendered', true);
  } else check('compare: legislation has versioned articles', false, 'none found');
  await p.screenshot({ path: path.join(OUT, 'compare-versions.png'), fullPage: false });
  await p.getByRole('tab', { name: 'القانون وتعديله' }).click(); await p.waitForTimeout(500);
  check('compare: amendment links listed', (await p.locator('text=التشريع المعدِّل').count()) > 0);
  await p.close();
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
for (const r of ['', 'assistant', 'explorer', 'graph', 'compare', 'how']) await done(await page(m, '#/' + r, 'm-' + (r || 'home')), 'm-' + (r || 'home'));
{
  const p = await page(m, '#/', 'm-menu'); await p.click('button[aria-controls=mnav]');
  check('mobile menu lists all pages', (await p.locator('#mnav a').count()) === 12); await p.screenshot({ path: path.join(OUT, 'm-menu.png') }); await p.close();
}
const t = await browser.newContext({ viewport: { width: 820, height: 1180 } });
await done(await page(t, '#/explorer', 'tablet-explorer'), 'tablet-explorer');

check('no uncaught page errors', errs.length === 0, errs.join(' | '));
await browser.close();
const fail = results.filter((r) => !r.ok).length;
fs.writeFileSync(path.join(OUT, 'results.json'), JSON.stringify(results, null, 2));
console.log(`\n${results.length - fail}/${results.length} checks passed`);
process.exit(fail ? 1 : 0);
