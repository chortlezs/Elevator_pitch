(()=>{
'use strict';
const stage=document.getElementById('hut-stage'),container=document.getElementById('cabin');
const sel=id=>stage.querySelector('#'+id);
const safe=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const faces='<span class="hut-sprite" aria-hidden="true"><i></i><b></b><em></em></span>';
const windowShape='<div class="hut-window" aria-hidden="true"><i></i><b></b></div>';
const presets={paper:'论文',resume:'简历'};
const key='pitch-cabin.document.v2';
let session=null,run=0,closeIsland,closeDialog,step='shelf',closeExperience;
try{const stored=JSON.parse(localStorage.getItem(key));if(stored?.source&&stored.docKey&&stored.title)session=stored}catch{}
function put(){try{localStorage.setItem(key,JSON.stringify(session))}catch{}}
function stop(){closeExperience?.();closeExperience=null;if(closeDialog){closeDialog();closeDialog=null}if(typeof closeIsland==='function')closeIsland();closeIsland=null}
const book=(k,title)=>'<button class="hut-book '+k+'" data-preset="'+k+'"><span class="hut-cover" aria-hidden="true"><i></i><b></b></span><strong>'+title+'</strong><em aria-hidden="true">↗</em></button>';
function shelf(){
 run++;stop();step='shelf';container.dataset.mode=step;
 stage.innerHTML='<div class="hut-arrival">'+windowShape+'<div class="hut-sources">'+book('paper','论文')+book('resume','简历')+'</div><div class="hut-import"><label class="hut-primary" for="hut-file">↑　上传 PDF</label><input id="hut-file" class="hut-file" type="file" accept=".pdf,application/pdf"><span role="status" id="hut-status"></span>'+(session?.audience?'<button id="hut-resume">继续上次练习</button>':'')+'</div></div>';
 stage.querySelectorAll('[data-preset]').forEach(btn=>btn.onclick=()=>read(btn.dataset.preset));
 sel('hut-file').onchange=e=>{const f=e.target.files[0];if(f)read('upload',f)};
 if(sel('hut-resume'))sel('hut-resume').onclick=desk;
}
async function read(kind,file){
 const token=++run;const state=sel('hut-status');state.textContent='正在读取…';
 try{
 if(kind==='paper'&&!file){
  const a=window.cabinAcademic;
  session={source:a.title,kind:'paper',preset:'paper',title:'论文',docKey:a.doi,occasion:'',audience:''};
  chat();return;
 }
 if(!file){const binary=atob(window.cabinPresets[kind]);file=new File([Uint8Array.from(binary,c=>c.charCodeAt(0))],kind==='paper'?'论文.pdf':'简历.pdf',{type:'application/pdf'})}
 if(!/\.pdf$/i.test(file.name))throw Error('请放入 PDF 文件。');
 const source=await PitchEngine.readFile(file);if(token!==run)return;
 const type=kind==='upload'?(/简历|教育背景|工作经历|履历|résumé|curriculum vitae/i.test(file.name+' '+source.slice(0,500))?'resume':'paper'):kind;
 const bytes=await file.arrayBuffer();if(token!==run)return;
 const hash=await crypto.subtle.digest('SHA-256',bytes);if(token!==run)return;
 session={source,preset:kind==="upload"?null:kind,kind:type,title:presets[kind]||file.name.replace(/\.pdf$/i,''),docKey:[...new Uint8Array(hash)].map(x=>x.toString(16).padStart(2,'0')).join(''),occasion:'',audience:''};
 chat();
 }catch(e){if(token===run){state.textContent=e.message;sel('hut-file').value=''}}
}
function chat(){
 stop();const token=++run;step='chat';container.dataset.mode=step;
 stage.innerHTML='<div class="hut-chat">'+windowShape+'<div id="hut-dialogue"></div></div>';
 const resume=session.kind==='resume';
 session.occasion=resume?'求职面试':'学术分享';session.audience=resume?'产品设计面试官':'跨专业听众';put();
 closeDialog=window.cabinDialogue(sel('hut-dialogue'),session.kind,()=>{
   if(token===run)desk();
 },!!session.preset);
}
function desk(){
 run++;stop();step='paper';container.dataset.mode=step;
 stage.innerHTML='<div id="hut-paper"></div><div class="hut-end"><button id="hut-context">重听对话</button><button id="hut-switch">更换材料</button></div>';
 let paper;try{paper=window.cabinPaper(sel('hut-paper'),session)}catch(err){stage.innerHTML='<div class="hut-magic"><p role="status">'+safe(err.message)+'</p><button id="hut-retry" class="hut-primary">更换材料</button></div>';sel('hut-retry').onclick=shelf;return}
 const performance=window.cabinPerformance(container,paper,session);let revision;
 closeIsland=window.cabinIsland(document.getElementById('hut-island'),session,{
  onState:(state,formal)=>{performance.onState(state,formal);revision?.setBusy(state!=='idle')},onStart:e=>performance.onStart(e),onEnd:e=>performance.onEnd(e),onError:message=>performance.onError(message),onTakes:takes=>revision?.update(takes)
 });
 performance.connect(closeIsland);
 revision=window.cabinRevision(sel('hut-paper'),document.querySelector('#hut-island .cabin-island'),paper,session,put);
 closeExperience=()=>{revision.destroy();performance.destroy()};
 sel('hut-context').onclick=()=>{stop();chat()};sel('hut-switch').onclick=shelf;
 window.scrollTo({top:0,behavior:'instant'});
}
document.getElementById('hut-home').onclick=shelf;
document.getElementById('hut-library').onclick=()=>document.querySelector('[data-tab="data"]').click();
document.querySelectorAll('.tab').forEach(btn=>btn.addEventListener('click',()=>{
 if(btn.dataset.tab!=='studio'){run++;stop()}else if(step==='paper')desk();else if(step==='chat')chat();
}));
shelf();
function route(){const initial=location.hash.slice(1);if(initial==='studio')document.querySelector('[data-tab="studio"]').click();else if(!initial||initial==='data')document.querySelector('[data-tab="data"]').click()}
route();window.addEventListener('hashchange',route);
})();
