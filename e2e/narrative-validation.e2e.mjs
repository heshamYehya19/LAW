import {createRequire} from 'node:module';import path from 'node:path';import assert from 'node:assert/strict';
const require=createRequire(path.join(process.env.PLAYWRIGHT_DIR||path.resolve('node_modules'),'x.js'));const {chromium}=require('playwright');
const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||undefined});
try{const page=await browser.newPage();await page.goto(process.argv[2]||'http://127.0.0.1:5187/');
 const result=await page.evaluate(async()=>{
  const e=await import('/src/judicial/narrative/engine.ts');const {createCaseTemplate}=await import('/src/judicial/narrative/caseTemplate.ts');
  const make=()=>createCaseTemplate('test');const checks={};let t=make();checks.valid=e.validateStory(t);
  t=make();t.start='absent';checks.initial=e.validateStory(t);
  t=make();t.scenes.opening.speaker='missing';checks.character=e.validateStory(t);
  t=make();t.documents.sample.id='different';checks.documentId=e.validateStory(t);
  t=make();t.scenes.opening.documents=['missing'];checks.document=e.validateStory(t);
  t=make();t.scenes.opening.choices=[{id:'a',label:'a',next:'ending'},{id:'a',label:'b',next:'ending'}];checks.choice=e.validateStory(t);
  t=make();t.scenes.opening.choices=[];checks.dead=e.validateStory(t);
  t=make();t.scenes.ending.choices=[{id:'bad',label:'bad',next:'opening'}];checks.ending=e.validateStory(t);
  t=make();t.scenes.opening.choices[0].next='missing';checks.transition=e.validateStory(t);
  t=make();t.scenes.extra={...t.scenes.ending,id:'extra'};checks.unreachable=e.validateStory(t);
  t=make();t.scenes.opening.choices=[{id:'loop',label:'loop',next:'opening'},{id:'finish',label:'finish',next:'ending'}];checks.accidental=e.validateStory(t);
  t.allowCycles=true;t.maxVisitsPerScene=2;checks.intentional=e.validateStory(t);let s=e.start(t);s=e.choose(t,s,'loop');checks.loopBlocked=!e.canChoose(t,s,t.scenes.opening.choices[0]);s=e.choose(t,s,'finish');checks.finished=s.history.at(-1).node==='ending';
  checks.unopened=e.report(t,s).documents.length===0;checks.restored=e.restore(t,s).history.length===s.history.length;
  // At the visit limit, a detour that cannot return to an ending must be blocked.
  const q=make();q.allowCycles=true;q.maxVisitsPerScene=2;q.scenes.opening.choices=[{id:'detour',label:'detour',next:'middle'},{id:'finish',label:'finish',next:'ending'}];q.scenes.middle={...q.scenes.opening,id:'middle',choices:[{id:'back',label:'back',next:'opening'}]};
  let st=e.start(q);st=e.choose(q,st,'detour');st=e.choose(q,st,'back');checks.strandedBlocked=!e.canChoose(q,st,q.scenes.opening.choices[0]);checks.exitAvailable=e.canChoose(q,st,q.scenes.opening.choices[1]);
  return checks;
 });
 assert.deepEqual(result.valid,[]);assert.deepEqual(result.intentional,[]);for(const key of ['initial','character','documentId','document','choice','dead','ending','transition','unreachable','accidental'])assert.ok(result[key].length,key);
 assert.ok(result.loopBlocked&&result.finished&&result.unopened&&result.restored&&result.strandedBlocked&&result.exitAvailable);console.log('PASS graph validation: invalid references, IDs, dead ends, final scenes, reachability, accidental and bounded intentional cycles, unopened evidence');
}finally{await browser.close();}
