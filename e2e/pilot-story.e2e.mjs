import {createRequire} from 'node:module';import path from 'node:path';import assert from 'node:assert/strict';
const require=createRequire(path.join(process.env.PLAYWRIGHT_DIR||path.resolve('node_modules'),'x.js'));const {chromium}=require('playwright');
const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||undefined});const base=process.argv[2]||'http://127.0.0.1:5187/';
const paths=[
 {first:'أرسل للمتجر رسالة مكتوبة',scene:'المتجر يطلب تفاصيل',next:'أفحص وصف صور العبوة',target:'صورة تحتاج سياقاً',doc:'وصف صور العبوة',other:'رسالة مندوب التوصيل'},
 {first:'أرسل للمتجر رسالة مكتوبة',scene:'المتجر يطلب تفاصيل',next:'أقارن تفاصيل الطلب',target:'وصف قابل للمقارنة',doc:'تفاصيل الطلب',other:'مقارنة الملاحظات'},
 {first:'أتصل بالمتجر وأدوّن الحديث',scene:'حديث دون اتفاق',next:'أسأل مندوب التوصيل عما شاهده',target:'شهادة محدودة',doc:'رسالة مندوب التوصيل',other:'وصف صور العبوة'},
 {first:'أتصل بالمتجر وأدوّن الحديث',scene:'حديث دون اتفاق',next:'أرتب الاختلافات في قائمة',target:'أسئلة محددة',doc:'مقارنة الملاحظات',other:'تفاصيل الطلب'},
];
try{
 for(const width of [1440,390]) for(const branch of paths){
  const ctx=await browser.newContext({viewport:{width,height:820},reducedMotion:'reduce'});const p=await ctx.newPage();const errors=[];p.on('pageerror',e=>errors.push(e.message));
  await p.goto(base+'#/simulator');await p.getByRole('button',{name:/الطلبية التي لم تكتمل/}).click();await p.getByRole('heading',{name:'محتويات مختلفة'}).waitFor();
  await p.getByRole('button',{name:branch.first,exact:true}).focus();await p.keyboard.press('Enter');await p.getByRole('heading',{name:branch.scene}).waitFor();
  await p.reload();await p.getByRole('button',{name:/الطلبية التي لم تكتمل/}).click();await p.getByRole('heading',{name:branch.scene}).waitFor();
  await p.getByRole('button',{name:branch.next,exact:true}).click();await p.getByRole('heading',{name:branch.target}).waitFor();
  assert.equal(await p.getByRole('button',{name:new RegExp(branch.doc)}).count(),1);assert.equal(await p.getByRole('button',{name:new RegExp(branch.other)}).count(),0);
  await p.getByRole('button',{name:new RegExp(branch.doc)}).click();assert.match(await p.getByRole('article',{name:'عارض المستند'}).innerText(),/مستند خيالي/);
  await p.getByRole('button',{name:'عرض تقرير التعلم'}).click();await p.getByRole('heading',{name:'تقرير التعلم'}).waitFor();
  const report=p.getByRole('heading',{name:'تقرير التعلم'}).locator('xpath=ancestor::section[1]');assert.match(await report.innerText(),new RegExp(`${branch.doc} — مستند خيالي`));assert.doesNotMatch(await report.innerText(),new RegExp(`${branch.other} — مستند خيالي`));
  assert.doesNotMatch(await report.innerText(),/ملخص الطلب — مستند خيالي/);
  const perspectives=p.getByRole('heading',{name:'منظورات وأدلة مسارك'}).locator('xpath=ancestor::section[1]');
  assert.match(await perspectives.innerText(),/هالة/);
  if(branch.scene==='المتجر يطلب تفاصيل'){assert.match(await perspectives.innerText(),/رامي/);assert.doesNotMatch(await perspectives.innerText(),/سليم/);}
  else if(branch.target==='شهادة محدودة'){assert.match(await perspectives.innerText(),/سليم/);assert.doesNotMatch(await perspectives.innerText(),/رامي/);}
  else {assert.doesNotMatch(await perspectives.innerText(),/رامي|سليم/);}
  await p.getByText(/الأدلة التي كُشفت/).waitFor();await p.getByText(/الشخصيات التي ظهرت/).waitFor();await p.getByText(/لا يوجد نص قانوني معتمد/).waitFor();
  assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true);assert.deepEqual(errors,[]);await ctx.close();console.log(`PASS ${width}px pilot: ${branch.target}`);
 }
 const c=await browser.newContext();const p=await c.newPage();await p.goto(base+'#/simulator');await p.getByRole('button',{name:/الطلبية التي لم تكتمل/}).click();
 await p.getByRole('button',{name:'أرسل للمتجر رسالة مكتوبة'}).click();await p.getByRole('button',{name:'أفحص وصف صور العبوة'}).click();await p.getByRole('button',{name:/وصف صور العبوة/}).click();
 await p.getByRole('button',{name:'المشهد السابق'}).click();assert.equal(await p.getByRole('complementary',{name:'ملف الأدلة'}).getByRole('button',{name:/وصف صور العبوة/}).count(),0);
 await p.getByRole('button',{name:'أقارن تفاصيل الطلب'}).click();await p.getByRole('button',{name:'عرض تقرير التعلم'}).click();
 const text=await p.locator('body').innerText();assert.ok(!text.includes('وصف صور العبوة'));assert.ok(text.includes('تفاصيل الطلب'));console.log('PASS pilot backtracking removes abandoned evidence');
 await c.close();
}finally{await browser.close();}
