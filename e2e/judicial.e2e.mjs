// Isolated browser checks. Start Vite first; PLAYWRIGHT_DIR points to a node_modules directory.
import { createRequire } from 'node:module';
import path from 'node:path';
import assert from 'node:assert/strict';
const require=createRequire(path.join(process.env.PLAYWRIGHT_DIR || path.resolve('node_modules'),'x.js'));
const { chromium }=require('playwright');
const base=process.argv[2] || 'http://127.0.0.1:5187/';
const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH || undefined});
const cases=['الإجازة المؤجلة','إشعار على الباب','مبلغ محل خلاف','واقعة متنازع عليها','مسألة نفقة','قرار من جهة عامة','فاتورة بين شركتين'];
try {
 for(const width of [1440,390]) {
  const ctx=await browser.newContext({viewport:{width,height:850}}); const p=await ctx.newPage();
  const errors=[]; p.on('pageerror',e=>errors.push(e.message));
  let searchCount=0;
  await p.route('**/api/search?*',route=>{searchCount++;return route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({hits: searchCount===1?[]:[{id:12,legislation:{title:'قانون تجريبي',status:'unknown'},article:{label:'مادة تجريبية',verification:'unverified',text:'نص تجريبي للاختبار'},document:{versionId:7}}]})});});
  const start=Date.now(); await p.goto(base+'#/simulator'); await p.getByRole('heading',{name:'سبع قصص، وطرق مختلفة للفهم'}).waitFor();
  assert.equal(await p.locator('main[dir=rtl]').count(),1); assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1),true);
  const firstCaseStart=Date.now(); await p.getByRole('button',{name:/الإجازة المؤجلة/}).click(); await p.getByRole('heading',{name:'الإجازة المؤجلة',exact:true}).waitFor();
  console.log(`MEASURE ${width}px first case click-to-visible ${Date.now()-firstCaseStart}ms (local Vite, single run)`);
  await p.getByRole('button',{name:'كل الملفات'}).click();
  for(const name of cases){await p.getByRole('button',{name:new RegExp(name)}).click();await p.getByRole('heading',{name,exact:true}).waitFor();await p.getByRole('button',{name:'كل الملفات'}).click();}
  await p.getByRole('button',{name:/الإجازة المؤجلة/}).click(); await p.getByRole('heading',{name:'الإجازة المؤجلة',exact:true}).waitFor();
  await p.getByRole('button',{name:'فتح المحاكاة السابقة واستكمال التقدم'}).click();
  await p.getByRole('button',{name:'المرحلة التالية'}).click(); await p.getByRole('button',{name:'عقد العمل',exact:true}).click();
  assert.match(await p.locator('article').innerText(),/مستند افتراضي/);
  await p.getByRole('button',{name:'المرحلة التالية'}).click(); assert.equal(await p.getByRole('button',{name:'المرحلة التالية'}).isDisabled(),true);
  await p.getByRole('radio',{name:/القضاء الشرعي/}).click(); assert.match(await p.locator('body').innerText(),/راجع طبيعة النزاع/);
  await p.getByRole('radio',{name:/القضاء النظامي الحقوقي/}).click(); assert.match(await p.locator('body').innerText(),/مسار محتمل للدراسة/);
  await p.getByRole('button',{name:'المرحلة التالية'}).click();
  await p.getByRole('radio',{name:/أحتفظ بالطلب/}).click(); await p.getByRole('button',{name:'المرحلة التالية'}).click();
  await p.reload(); await p.getByRole('button',{name:/الإجازة المؤجلة/}).click(); await p.getByRole('button',{name:'فتح المحاكاة السابقة واستكمال التقدم'}).click();
  await p.getByRole('heading',{name:'إذا استمر الخلاف، كيف أستعد؟'}).waitFor();
  await p.getByRole('radio',{name:/أجمع المستندات/}).click();await p.getByRole('button',{name:'عرض الخلاصة'}).click();
  assert.match(await p.locator('body').innerText(),/خلاصة ما تعلمته/);
  await p.getByRole('button',{name:'ابحث عن نصوص ذات صلة'}).click(); await p.getByText(/لم نجد نصوصاً لهذا البحث/).waitFor();
  await p.getByRole('button',{name:'ابحث عن نصوص ذات صلة'}).click(); await p.getByText('قانون تجريبي — مادة تجريبية').waitFor();
  assert.match(await p.locator('body').innerText(),/غير مراجع بشرياً/);
  assert.equal(await p.getByRole('link',{name:'فتح المستند المحفوظ، إن توفر'}).getAttribute('href'),'/api/original/7');
  assert.equal(errors.length,0,errors.join('\n'));
  console.log(`PASS ${width}px: seven cases, evidence, jurisdiction, choices, persistence, empty search, RTL, no overflow (${Date.now()-start}ms)`);
  await ctx.close();
 }
 const c=await browser.newContext();const p=await c.newPage();
 await p.route('**/api/search?*',route=>route.abort());await p.goto(base+'#/simulator');await p.getByRole('button',{name:/الإجازة المؤجلة/}).click();
 await p.getByRole('button',{name:'فتح المحاكاة السابقة واستكمال التقدم'}).click();
 for(let i=0;i<2;i++)await p.getByRole('button',{name:'المرحلة التالية'}).click();
 await p.getByRole('radio',{name:/القضاء النظامي الحقوقي/}).click();await p.getByRole('button',{name:'المرحلة التالية'}).click();
 await p.getByRole('radio',{name:/أحتفظ بالطلب/}).click();await p.getByRole('button',{name:'المرحلة التالية'}).click();
 await p.getByRole('radio',{name:/أجمع المستندات/}).click();await p.getByRole('button',{name:'عرض الخلاصة'}).click();
 await p.getByRole('button',{name:'ابحث عن نصوص ذات صلة'}).click();await p.getByText(/تعذر الاتصال بخدمة البحث/).waitFor();
 console.log('PASS search failure remains recoverable');await c.close();
 const branch=await browser.newContext();const bp=await branch.newPage();await bp.goto(base+'#/simulator');
 await bp.evaluate(()=>localStorage.setItem('law-simply-judicial-v1:labor',JSON.stringify({stage:5,court:'regular',picks:[1,1]})));
 await bp.getByRole('button',{name:/الإجازة المؤجلة/}).click();
 await bp.getByRole('button',{name:'فتح المحاكاة السابقة واستكمال التقدم'}).click();
 await bp.getByRole('heading',{name:'بعد هذا الاختيار، كيف تتعامل مع المعلومات الناقصة؟'}).waitFor();
 assert.equal(await bp.getByRole('progressbar').getAttribute('aria-valuenow'),'5');
 await bp.getByRole('radio',{name:/أعود إلى المستندات/}).click();await bp.getByRole('button',{name:'عرض الخلاصة'}).click();
 assert.match(await bp.locator('body').innerText(),/أعود إلى المستندات وأطلب مشورة/);
 await bp.getByRole('button',{name:/القرار الأول/}).click();await bp.getByRole('radio',{name:/أحتفظ بالطلب/}).click();await bp.getByRole('button',{name:'المرحلة التالية'}).click();
 await bp.getByRole('heading',{name:'إذا استمر الخلاف، كيف أستعد؟'}).waitFor();
 assert.equal(await bp.getByRole('button',{name:'عرض الخلاصة'}).isDisabled(),true);
 console.log('PASS alternate branch, legacy progress migration and invalidation of later decisions');await branch.close();
 const smoke=await browser.newContext({viewport:{width:1280,height:800}});const sp=await smoke.newPage();const smokeErrors=[];sp.on('pageerror',e=>smokeErrors.push(e.message));
 for(const route of ['','assistant','simulator','reports','data','how','about','faq','disclaimer','history']){
  await sp.goto(base+'#/'+route);await sp.locator('h1').first().waitFor({timeout:10000});
 }
 assert.equal(smokeErrors.length,0,smokeErrors.join('\n'));console.log('PASS ten existing routes render headings without browser exceptions');await smoke.close();
 if(process.env.JUDICIAL_REAL_API==='1'){
  const real=await browser.newContext();const page=await real.newPage();await page.goto(base+'#/simulator');
  await page.getByRole('button',{name:/الإجازة المؤجلة/}).click();
  await page.getByRole('button',{name:'فتح المحاكاة السابقة واستكمال التقدم'}).click();
  for(let i=0;i<2;i++)await page.getByRole('button',{name:'المرحلة التالية'}).click();
  await page.getByRole('radio',{name:/القضاء النظامي الحقوقي/}).click();await page.getByRole('button',{name:'المرحلة التالية'}).click();
  await page.getByRole('radio',{name:/أحتفظ بالطلب/}).click();await page.getByRole('button',{name:'المرحلة التالية'}).click();
  await page.getByRole('radio',{name:/أجمع المستندات/}).click();await page.getByRole('button',{name:'عرض الخلاصة'}).click();
  const [response]=await Promise.all([page.waitForResponse(r=>r.url().includes('/api/search?')),page.getByRole('button',{name:'ابحث عن نصوص ذات صلة'}).click()]);
  assert.equal(response.status(),200);const body=await response.json();assert.ok(Array.isArray(body.hits));
  if(body.hits.length) await page.getByText(body.hits[0].legislation.title,{exact:false}).first().waitFor();
  else await page.getByText(/لم نجد نصوصاً لهذا البحث/).waitFor();
  console.log(`PASS live search API HTTP ${response.status()}, ${body.hits.length} returned candidates (relevance not verified)`);await real.close();
 }
} finally {await browser.close();}
