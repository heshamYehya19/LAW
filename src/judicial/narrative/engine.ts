export interface StoryDocument { id:string; title:string; from:string; date:string; body:string; caveat:string }
export interface StoryChoice { id:string; label:string; next:string }
export interface StoryCharacter { id:string; name:string; role:string; fictional:boolean }
export interface StoryScene { id:string; chapter:string; title:string; narrator:string; speaker:string; dialogue:string; facts:string[]; documents:string[]; choices:StoryChoice[]; ending?:boolean; takeaway?:string; uncertainties?:string[]; questions?:string[] }
export interface StoryDefinition { id:string; version:number; title:string; subtitle:string; start:string; characters:Record<string,StoryCharacter>; documents:Record<string,StoryDocument>; scenes:Record<string,StoryScene>; allowCycles?:boolean; maxVisitsPerScene?:number; report?:{uncertainties:string[]; discuss:string[]; reference?:{title:string; url:string; note:string}} }
export interface Visit { node:string; choice:string|null }
export interface StoryState { history:Visit[]; viewed:string[] }

/** Reject broken graphs before a scenario is made available to users. */
export function validateStory(story:StoryDefinition):string[] {
  const issues:string[]=[]; const seen=new Set<string>(); const active=new Set<string>();
  if(!story || typeof story!=='object' || !story.scenes || typeof story.scenes!=='object' || !story.characters || typeof story.characters!=='object' || !story.documents || typeof story.documents!=='object') return ['Invalid story structure'];
  for(const [id,s] of Object.entries(story.scenes)) if(!s || typeof s.id!=='string' || typeof s.speaker!=='string' || typeof s.title!=='string' || typeof s.narrator!=='string' || typeof s.dialogue!=='string' || !Array.isArray(s.choices) || !Array.isArray(s.documents) || !Array.isArray(s.facts)) issues.push(`Invalid scene: ${id}`);
  if(issues.length) return issues;
  for(const [id,s] of Object.entries(story.scenes)) if(s.choices.some(c=>!c || typeof c.id!=='string' || typeof c.label!=='string' || typeof c.next!=='string' || !c.id.trim() || !c.label.trim() || !c.next.trim())) issues.push(`Incomplete choice: ${id}`);
  if(issues.length) return issues;
  if(typeof story.id!=='string' || !story.id.trim() || typeof story.title!=='string' || !story.title.trim() || !Number.isInteger(story.version) || story.version<1) issues.push('Invalid case identity');
  if(story.allowCycles && (!Number.isInteger(story.maxVisitsPerScene) || story.maxVisitsPerScene!<2 || story.maxVisitsPerScene!>10)) issues.push('Intentional cycles require maxVisitsPerScene between 2 and 10');
  if(story.allowCycles && (story.maxVisitsPerScene ?? 0)*Object.keys(story.scenes).length>29) issues.push('Cycle bounds exceed the saved-history limit');
  if(story.report && (!Array.isArray(story.report.uncertainties) || !story.report.uncertainties.every(x=>typeof x==='string') || !Array.isArray(story.report.discuss) || !story.report.discuss.every(x=>typeof x==='string'))) issues.push('Invalid report content');
  if(story.report?.reference) {try {const u=new URL(story.report.reference.url);if(u.protocol!=='https:' || u.username || u.password || !story.report.reference.title.trim() || !story.report.reference.note.trim()) issues.push('Invalid report reference');} catch {issues.push('Invalid report reference');}}
  function visit(id:string) {
    if(!Object.hasOwn(story.scenes,id)){issues.push(`Missing scene: ${id}`);return;}
    if(active.has(id)){if(!story.allowCycles) issues.push(`Cycle: ${id}`);return;}
    if(seen.has(id)) return;
    seen.add(id);active.add(id);const scene=story.scenes[id];
    if(!scene || typeof scene.id!=='string' || typeof scene.speaker!=='string' || typeof scene.title!=='string' || typeof scene.narrator!=='string' || typeof scene.dialogue!=='string' || !Array.isArray(scene.choices) || !Array.isArray(scene.documents) || !Array.isArray(scene.facts)){issues.push(`Invalid scene: ${id}`);active.delete(id);return;}
    if(scene.id!==id) issues.push(`Mismatched scene ID: ${id}`);
    if(!scene.facts.every(x=>typeof x==='string') || !scene.documents.every(x=>typeof x==='string') || (scene.questions && (!Array.isArray(scene.questions) || !scene.questions.every(x=>typeof x==='string'))) || (scene.uncertainties && (!Array.isArray(scene.uncertainties) || !scene.uncertainties.every(x=>typeof x==='string')))) issues.push(`Invalid scene content: ${id}`);
    if(!scene.title.trim() || !scene.narrator.trim() || !scene.dialogue.trim()) issues.push(`Incomplete scene: ${id}`);
    if(!Object.hasOwn(story.characters,scene.speaker)) issues.push(`Missing character: ${scene.speaker}`);
    if(!scene.ending && !scene.choices.length) issues.push(`Dead end: ${id}`);
    if(scene.ending && scene.choices.length) issues.push(`Ending has choices: ${id}`);
    if(scene.choices.some(c=>!c || typeof c.id!=='string' || typeof c.label!=='string' || typeof c.next!=='string' || !c.id.trim() || !c.label.trim() || !c.next.trim())) {issues.push(`Incomplete choice: ${id}`);active.delete(id);return;}
    if(new Set(scene.choices.map(c=>c.id)).size!==scene.choices.length) issues.push(`Duplicate choice: ${id}`);
    if(new Set(scene.documents).size!==scene.documents.length) issues.push(`Duplicate document in scene: ${id}`);
    for(const doc of scene.documents) if(!Object.hasOwn(story.documents,doc)) issues.push(`Missing document: ${doc}`);
    for(const choice of scene.choices) visit(choice.next);
    active.delete(id);
  }
  visit(story.start);
  if(issues.some(x=>x.startsWith('Invalid scene:') || x.startsWith('Incomplete choice:'))) return issues;
  for(const id of Object.keys(story.scenes)) if(!seen.has(id)) issues.push(`Unreachable scene: ${id}`);
  for(const [id,doc] of Object.entries(story.documents)) {if(!doc || typeof doc.id!=='string' || typeof doc.title!=='string' || typeof doc.body!=='string' || typeof doc.caveat!=='string'){issues.push(`Incomplete document: ${id}`);continue;}if(id!==doc.id) issues.push(`Mismatched document ID: ${id}`);if(!doc.title.trim() || !doc.body.trim() || !doc.caveat.trim()) issues.push(`Incomplete document: ${id}`);}
  for(const [id,character] of Object.entries(story.characters)) {if(!character || typeof character.id!=='string' || typeof character.name!=='string' || typeof character.role!=='string' || typeof character.fictional!=='boolean'){issues.push(`Incomplete character: ${id}`);continue;}if(id!==character.id) issues.push(`Mismatched character ID: ${id}`);if(!character.name.trim() || !character.role.trim()) issues.push(`Incomplete character: ${id}`);}
  for(const id of Object.keys(story.documents)) if(!Object.values(story.scenes).some(s=>s.documents.includes(id))) issues.push(`Unreachable document: ${id}`);
  const canFinish=new Set(Object.values(story.scenes).filter(s=>s.ending).map(s=>s.id));
  for(let changed=true;changed;) {changed=false;for(const s of Object.values(story.scenes)) if(!canFinish.has(s.id)&&s.choices.some(c=>canFinish.has(c.next))){canFinish.add(s.id);changed=true;}}
  for(const id of seen) if(!canFinish.has(id)) issues.push(`No route to ending: ${id}`);
  return issues;
}

export function start(story:StoryDefinition):StoryState { return {history:[{node:story.start,choice:null}],viewed:[]}; }
export function unlocked(story:StoryDefinition,state:StoryState):string[] {
  return [...new Set(state.history.flatMap(v=>story.scenes[v.node]?.documents ?? []))];
}
export function report(story:StoryDefinition,state:StoryState) {
  const scenes=state.history.map(v=>story.scenes[v.node]).filter(Boolean);
  return {events:scenes.filter(s=>!s.ending).map(s=>s.title), facts:[...new Set(scenes.flatMap(s=>s.facts))],
    decisions:state.history.flatMap(v=>{const c=story.scenes[v.node]?.choices.find(x=>x.id===v.choice);return c?[c.label]:[];}),
    takeaways:scenes.flatMap(s=>s.takeaway?[s.takeaway]:[]),
    uncertainties:[...new Set([...(story.report?.uncertainties ?? []),...scenes.flatMap(s=>s.uncertainties ?? [])])],
    questions:[...new Set(scenes.flatMap(s=>s.questions ?? []))],
    characters:[...new Set(scenes.map(s=>s.speaker))].map(id=>story.characters[id]).filter(Boolean),
    perspectives:scenes.filter(s=>story.characters[s.speaker]?.fictional).map(s=>({name:story.characters[s.speaker].name,dialogue:s.dialogue})),
    revealed:unlocked(story,state).map(id=>story.documents[id]).filter(Boolean),
    documents:state.viewed.filter(id=>unlocked(story,state).includes(id)).map(id=>story.documents[id]).filter(Boolean)};
}
export function choose(story:StoryDefinition,state:StoryState,id:string):StoryState {
  const last=state.history.at(-1); const next=last && story.scenes[last.node]?.choices.find(c=>c.id===id);
  if (!last || !next || !Object.hasOwn(story.scenes,next.next) || !canChoose(story,state,next)) return state;
  return {...state,history:[...state.history.slice(0,-1),{node:last.node,choice:id},{node:next.next,choice:null}]};
}
export function canChoose(story:StoryDefinition,state:StoryState,choice:StoryChoice):boolean {
  if(state.history.length>=30) return false;
  if(!story.allowCycles) return true;
  const max=story.maxVisitsPerScene ?? 0;const counts=new Map<string,number>();
  for(const v of state.history) counts.set(v.node,(counts.get(v.node) ?? 0)+1);
  const memo=new Set<string>();
  function canFinish(id:string,depth:number):boolean {
    if(depth>=30 || !Object.hasOwn(story.scenes,id) || (counts.get(id) ?? 0)>=max) return false;
    counts.set(id,(counts.get(id) ?? 0)+1);
    const signature=id+'|'+[...counts].sort(([a],[b])=>a.localeCompare(b)).map(([k,v])=>`${k}:${v}`).join(',');
    let result=false;
    if(!memo.has(signature)){memo.add(signature);const node=story.scenes[id];result=!!node.ending || node.choices.some(c=>canFinish(c.next,depth+1));}
    counts.set(id,counts.get(id)!-1);return result;
  }
  return canFinish(choice.next,state.history.length);
}
export function back(story:StoryDefinition,state:StoryState):StoryState {
  if(state.history.length<2) return state;
  const history=state.history.slice(0,-1); history[history.length-1]={...history[history.length-1],choice:null};
  const next={...state,history}; const allowed=new Set(unlocked(story,next));
  return {...next,viewed:next.viewed.filter(id=>allowed.has(id))};
}
export function restore(story:StoryDefinition,raw:unknown):StoryState {
  if (!raw || typeof raw!=='object') return start(story);
  const value=raw as Partial<StoryState>;
  if (!Array.isArray(value.history) || !value.history.length || value.history.length>30 || value.history[0]?.node!==story.start || !Array.isArray(value.viewed)) return start(story);
  for(let i=0;i<value.history.length;i++) {
    const visit=value.history[i]; if(!visit || typeof visit.node!=='string' || !Object.hasOwn(story.scenes,visit.node)) return start(story); const scene=story.scenes[visit.node];
    if(i===value.history.length-1) { if(visit.choice!==null) return start(story); }
    else {
      const edge=scene.choices.find(c=>c.id===visit.choice && c.next===value.history![i+1]?.node);
      if(!edge) return start(story);
      if(story.allowCycles){const prefix=value.history.slice(0,i+1).map((v,j)=>j===i?{...v,choice:null}:v);if(!canChoose(story,{history:prefix,viewed:[]},edge)) return start(story);}
    }
  }
  if(story.allowCycles && value.history.some(v=>value.history!.filter(x=>x.node===v.node).length>(story.maxVisitsPerScene ?? 0))) return start(story);
  const state:StoryState={history:value.history,viewed:[]};const allowed=new Set(unlocked(story,state));
  state.viewed=[...new Set(value.viewed.filter(id=>typeof id==='string' && allowed.has(id)))];return state;
}
