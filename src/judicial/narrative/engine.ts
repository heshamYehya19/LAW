export interface StoryDocument { id:string; title:string; from:string; date:string; body:string; caveat:string }
export interface StoryChoice { id:string; label:string; next:string }
export interface StoryScene { id:string; chapter:string; title:string; narrator:string; speaker:string; dialogue:string; facts:string[]; documents:string[]; choices:StoryChoice[]; ending?:boolean }
export interface StoryDefinition { id:string; version:number; start:string; documents:Record<string,StoryDocument>; scenes:Record<string,StoryScene> }
export interface Visit { node:string; choice:string|null }
export interface StoryState { history:Visit[]; viewed:string[] }

export function start(story:StoryDefinition):StoryState { return {history:[{node:story.start,choice:null}],viewed:[]}; }
export function unlocked(story:StoryDefinition,state:StoryState):string[] {
  return [...new Set(state.history.flatMap(v=>story.scenes[v.node]?.documents ?? []))];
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
    const visit=value.history[i]; const scene=story.scenes[visit?.node]; if(!scene) return start(story);
    if(i===value.history.length-1) { if(visit.choice!==null) return start(story); }
    else if(!scene.choices.some(c=>c.id===visit.choice && c.next===value.history![i+1]?.node)) return start(story);
  }
  const state:StoryState={history:value.history,viewed:[]};const allowed=new Set(unlocked(story,state));
  state.viewed=[...new Set(value.viewed.filter(id=>typeof id==='string' && allowed.has(id)))];return state;
}
