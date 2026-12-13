import { createRequire } from 'node:module';
import path from 'node:path';
import assert from 'node:assert/strict';
const require=createRequire(path.join(process.env.PLAYWRIGHT_DIR || path.resolve('node_modules'),'x.js'));
const { chromium }=require('playwright');
const base=process.argv[2] || 'http://127.0.0.1:5187/';
const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH || undefined});
const paths=[
 {first:'أطلب رداً مكتوباً من سامر',scene:'يصل رد من المدير',second:'أسأل الموارد البشرية عن الرصيد والتأجيل',end:'سجل يحتاج إلى تحديث',doc:'رد الموارد البشرية',absent:'رسالة زميلة',takeaway:'كشفت مراجعة الموارد البشرية'},
 {first:'أطلب رداً مكتوباً من سامر',scene:'يصل رد من المدير',second:'أراجع جدول الفريق قبل اقتراح موعد',end:'التغطية جزء من الصورة',doc:'جدول الفريق',absent:'مقترح موعد بديل',takeaway:'أظهر الجدول احتياجات الفريق'},
 {first:'أتحدث مع سامر أولاً وأدوّن ما أتذكره',scene:'حديث في المكتب',second:'أسأل زميلة عمّا شاهدته',end:'شهادة بحدودها',doc:'رسالة زميلة',absent:'رد الموارد البشرية',takeaway:'أضافت الزميلة منظوراً محدوداً'},
 {first:'أتحدث مع سامر أولاً وأدوّن ما أتذكره',scene:'حديث في المكتب',second:'أطلب توضيحاً مكتوباً للموعد البديل',end:'اقتراح لم يصبح اتفاقاً',doc:'مقترح موعد بديل',absent:'جدول الفريق',takeaway:'ظهر مقترح لموعد بديل'},
];
try{
 for(const width of [1440,390]) for(const branch of paths){
  const ctx=await browser.newContext({viewport:{width,height:820},reducedMotion:'reduce'});
  await ctx.addInitScript(()=>{Object.defineProperty(window,'speechSynthesis',{configurable:true,value:{getVoices:()=>[],addEventListener:()=>{},removeEventListener:()=>{},cancel:()=>{},speak:()=>{window.__spoken=true;}}});window.SpeechSynthesisUtterance=class{constructor(text){this.text=text;}};});
  const page=await ctx.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto(base+'#/simulator');await page.getByRole('button',{name:/الإجازة المؤجلة/}).click();
  await page.getByRole('heading',{name:'طلب لم يتضح مصيره'}).waitFor();
  await page.getByRole('button',{name:'تكبير النص'}).click();assert.equal(await page.getByRole('button',{name:'حجم النص المعتاد'}).getAttribute('aria-pressed'),'true');
  await page.getByRole('button',{name:'استمع إلى المشهد'}).click();assert.equal(await page.evaluate(()=>window.__spoken),true);
  await page.getByRole('button',{name:/طلب الإجازة/}).click();assert.match(await page.getByRole('article',{name:'عارض المستند'}).innerText(),/مستند خيالي/);
  await page.getByRole('button',{name:branch.first,exact:true}).focus();await page.keyboard.press('Enter');
  await page.getByRole('heading',{name:branch.scene}).waitFor();assert.equal(await page.evaluate(()=>document.activeElement?.tagName),'H3');
  await page.reload();await page.getByRole('button',{name:/الإجازة المؤجلة/}).click();await page.getByRole('heading',{name:branch.scene}).waitFor();
  await page.getByRole('button',{name:branch.second,exact:true}).click();await page.getByRole('heading',{name:branch.end}).waitFor();
  assert.equal(await page.getByRole('button',{name:new RegExp(branch.doc)}).count(),1);assert.equal(await page.getByRole('button',{name:new RegExp(branch.absent)}).count(),0);
  await page.getByRole('button',{name:new RegExp(branch.doc)}).click();assert.match(await page.getByRole('article',{name:'عارض المستند'}).innerText(),/مستند خيالي/);
  await page.getByRole('button',{name:'انتقل إلى تقرير التعلم'}).click();await page.getByRole('heading',{name:'تقرير التعلم'}).waitFor();
  const report=page.getByRole('heading',{name:'تقرير التعلم'}).locator('xpath=ancestor::section[1]');
  assert.match(await report.innerText(),new RegExp(branch.takeaway));assert.match(await report.innerText(),new RegExp(branch.doc));
  assert.doesNotMatch(await report.innerText(),new RegExp(branch.absent));
  assert.match(await page.locator('body').innerText(),/لم يراجع مختص صلة هذه المادة/);
  assert.match(await page.getByRole('link',{name:/وزارة العمل: قانون العمل/}).getAttribute('href'),/^https:\/\/www\.mol\.gov\.jo\//);
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true);assert.deepEqual(errors,[]);
  await ctx.close();console.log(`PASS ${width}px ${branch.end}: unique evidence, restored path, report, RTL, keyboard, speech and reduced motion`);
 }
 const ctx=await browser.newContext();const page=await ctx.newPage();await page.goto(base+'#/simulator');
 await page.evaluate(()=>localStorage.setItem('law-simply-story:annual-leave:v1',JSON.stringify({history:[{node:'opening',choice:'bogus'},{node:'ending',choice:null}],viewed:['hr']})));
 await page.getByRole('button',{name:/الإجازة المؤجلة/}).click();await page.getByRole('heading',{name:'طلب لم يتضح مصيره'}).waitFor();
 assert.equal(await page.getByRole('button',{name:/رد الموارد البشرية/}).count(),0);
 await page.getByRole('button',{name:'أطلب رداً مكتوباً من سامر'}).click();await page.getByRole('button',{name:'أسأل الموارد البشرية عن الرصيد والتأجيل'}).click();
 await page.getByRole('button',{name:/رد الموارد البشرية/}).click();await page.getByRole('button',{name:'المشهد السابق'}).click();
 assert.equal(await page.getByRole('button',{name:/رد الموارد البشرية/}).count(),0);
 const engine=await page.evaluate(async()=>{
   const m=await import('/src/judicial/narrative/engine.ts');const t=await import('/src/judicial/narrative/caseTemplate.ts');const l=await import('/src/judicial/narrative/laborStory.ts');
   const template=t.createCaseTemplate('test');const valid=m.validateStory(template);const existing=m.validateStory(l.laborStory);
   template.scenes.opening.choices[0].next='missing';const missing=m.validateStory(template);
   template.scenes.opening.choices[0].next='opening';const cycle=m.validateStory(template);
   template.scenes.opening.choices=[];template.scenes.opening.documents=['missing-doc'];const dead=m.validateStory(template);
   const tampered=m.restore(l.laborStory,{history:[{node:'__proto__',choice:null}],viewed:[]});
   return {valid,existing,missing,cycle,dead,tampered};
 });
 assert.deepEqual(engine.valid,[]);assert.deepEqual(engine.existing,[]);
 assert.ok(engine.missing.some(x=>x.includes('Missing scene')));assert.ok(engine.cycle.some(x=>x.includes('Cycle')));
 assert.ok(engine.dead.some(x=>x.includes('Dead end')));assert.ok(engine.dead.some(x=>x.includes('Missing document')));
 assert.equal(engine.tampered.history[0].node,'opening');
 console.log('PASS malformed progress rejected and backtracking removes inaccessible evidence');await ctx.close();
 const legacy=await browser.newContext();const lp=await legacy.newPage();await lp.goto(base+'#/simulator');
 await lp.evaluate(()=>localStorage.setItem('law-simply-story:annual-leave:v1',JSON.stringify({history:[{node:'opening',choice:'write'},{node:'written',choice:null}],viewed:['request']})));
 await lp.getByRole('button',{name:/الإجازة المؤجلة/}).click();await lp.getByRole('heading',{name:'يصل رد من المدير'}).waitFor();
 assert.match(await lp.getByRole('button',{name:/طلب الإجازة/}).innerText(),/تم الاطلاع/);
 console.log('PASS pre-adapter saved progress and reviewed-document state restored');await legacy.close();
}finally{await browser.close();}
