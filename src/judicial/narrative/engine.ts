export interface StoryDocument { id:string; title:string; from:string; date:string; body:string; caveat:string }
export interface StoryChoice { id:string; label:string; next:string }
export interface StoryScene { id:string; chapter:string; title:string; narrator:string; speaker:string; dialogue:string; facts:string[]; documents:string[]; choices:StoryChoice[]; ending?:boolean; takeaway?:string; uncertainties?:string[] }
export interface StoryDefinition { id:string; version:number; start:string; documents:Record<string,StoryDocument>; scenes:Record<string,StoryScene>; report?:{uncertainties:string[]; discuss:string[]; reference:{title:string; url:string; note:string}} }
export interface Visit { node:string; choice:string|null }
export interface StoryState { history:Visit[]; viewed:string[] }

/** Reject broken graphs before a scenario is made available to users. */
export function validateStory(story:StoryDefinition):string[] {
  const issues:string[]=[]; const seen=new Set<string>(); const active=new Set<string>();
  function visit(id:string) {
    if(!Object.hasOwn(story.scenes,id)){issues.push(`Missing scene: ${id}`);return;}
    if(active.has(id)){issues.push(`Cycle: ${id}`);return;}
    if(seen.has(id)) return;
    seen.add(id);active.add(id);const scene=story.scenes[id];
    if(scene.id!==id) issues.push(`Mismatched scene ID: ${id}`);
    if(!scene.ending && !scene.choices.length) issues.push(`Dead end: ${id}`);
    if(scene.ending && scene.choices.length) issues.push(`Ending has choices: ${id}`);
    if(new Set(scene.choices.map(c=>c.id)).size!==scene.choices.length) issues.push(`Duplicate choice: ${id}`);
    for(const doc of scene.documents) if(!Object.hasOwn(story.documents,doc)) issues.push(`Missing document: ${doc}`);
    for(const choice of scene.choices) visit(choice.next);
    active.delete(id);
  }
  visit(story.start);
  for(const id of Object.keys(story.scenes)) if(!seen.has(id)) issues.push(`Unreachable scene: ${id}`);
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
    documents:state.viewed.filter(id=>unlocked(story,state).includes(id)).map(id=>story.documents[id]).filter(Boolean)};
}
export function choose(story:StoryDefinition,state:StoryState,id:string):StoryState {
  const last=state.history.at(-1); const next=last && story.scenes[last.node]?.choices.find(c=>c.id===id);
  if (!last || !next || !story.scenes[next.next]) return state;
  return {...state,history:[...state.history.slice(0,-1),{node:last.node,choice:id},{node:next.next,choice:null}]};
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
    else if(!scene.choices.some(c=>c.id===visit.choice && c.next===value.history![i+1]?.node)) return start(story);
  }
  const state:StoryState={history:value.history,viewed:[]};const allowed=new Set(unlocked(story,state));
  state.viewed=[...new Set(value.viewed.filter(id=>typeof id==='string' && allowed.has(id)))];return state;
}
