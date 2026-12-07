(()=>{
"use strict";
const esc=t=>String(t??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const sprite='<span class="hut-sprite" aria-hidden="true"><i></i><b></b><em></em></span>';
function textDiff(before,after){
 let left=0;while(left<before.length&&left<after.length&&before[left]===after[left])left++;
 let right=0;while(right<before.length-left&&right<after.length-left&&before[before.length-1-right]===after[after.length-1-right])right++;
 if(/[A-Za-z]/.test(before[left]||''))while(left>0&&/[A-Za-z]/.test(before[left-1]))left--;
 const endA=before.length-right,endB=after.length-right;
 const head=esc(before.slice(0,left)),tail=esc(right?before.slice(-right):'');
 return head+(endA>left?'<del>'+esc(before.slice(left,endA))+'</del>':'')+(endB>left?'<ins>'+esc(after.slice(left,endB))+'</ins>':'')+tail;
}
function planFor(paper,session){
 const lines=paper.getLines(),next=[...lines],overrides=JSON.parse(JSON.stringify(session.cueOverrides||{}));
 let content;
 const edits=session.preset==='paper'?[
  ['be used to form another critical to solve another critical mineral challenge?','be used to solve another critical mineral challenge?','删掉这一处重复的转折，保留原意。']
 ]:session.preset==='resume'?[
  ['我负责访谈、梳理预约路径和制作交互原型。','我负责用户访谈、预约流程梳理和交互原型。','把个人贡献的三个动作说得更紧凑。']
 ]:[];
 for(const [from,to,reason] of edits){const row=lines.findIndex(t=>t.includes(from));if(row>=0){next[row]=lines[row].replace(from,to);content={dimension:'语言',row,from,to,reason};break}}
 if(!content){
  let row=lines.findIndex(t=>/[，；;]/.test(t));if(row<0)row=0;
  const original=lines[row],match=original.match(/[，；;]/);
  const from=match?original:original.slice(-Math.min(original.length,85));
  const to=match?original.replace(match[0],match[0]===','?', ':match[0]==='，'?'。':'. '):from.replace(/[。.!?！？]?$/u,/[\p{Script=Han}]/u.test(from)?'。':'.');
  if(from!==to){next[row]=original.replace(from,to);content={dimension:'语言',row,from,to,reason:'只调整这一处断句，让前后两个信息更容易听清。'}}
  else{
   content={dimension:'语言',row,from:'原有句子与顺序',to:'保留原有句子与顺序',reason:'这轮先保留文字，把练习重点放在声音和目光。',unchanged:true};
  }
 }
 const changes=[content];
 for(const d of [0,1]){
  let row=lines.findIndex((_,i)=>paper.getCues(i).some(m=>m.d===d));if(row<0)row=0;
  const old=paper.getCues(row).find(m=>m.d===d),t=next[row];
  const quote=old?lines[row].slice(...old.span):t.slice(0,Math.min(t.length,35));
  const target=t.includes(quote)?quote:t.slice(0,Math.min(t.length,35));
  const note=d===0?'这个意群结束后停约一拍，再接解释；这一遍先只练这一处。':'说出这个要点时抬眼看向正前方，讲完再回看提词器。';
  overrides[row]||={};overrides[row][d]={quote:target,k:0,note};
  changes.push({dimension:d===0?'副语言':'非语言',row,quote:target,from:old?.note||(d===0?'按原节奏讲述。':'随讲述自然看向听众。'),to:note,reason:d===0?'只收紧一处停顿目标。':'只明确一处目光时机。'});
 }
 return {lines:next,overrides,changes};
}
window.cabinRevision=(root,island,paper,session,onApplied)=>{
 let dead=false,shown=false,plan=null,count=0,lastFocus=null,busy=false;
 const bubble=document.createElement('section');bubble.className='cr-bubble';bubble.hidden=true;
 bubble.setAttribute('aria-label','第二轮建议');bubble.setAttribute('aria-live','polite');
 bubble.innerHTML=sprite+'<div><small>第二轮 · 演示建议</small><p>只微调三处，看看哪里变了？</p><button type="button" data-review>查看调整</button><button type="button" data-later>稍后</button></div>';
 island.append(bubble);
 const beacon=document.createElement('button');beacon.type='button';beacon.className='cr-beacon';beacon.hidden=true;beacon.setAttribute('aria-label','查看第二轮建议');beacon.innerHTML='✦';
 island.querySelector('.ci-bar').append(beacon);
 function announce(){if(dead||session.demoRevision||count<2||busy)return;island.classList.add('cr-ready');beacon.hidden=false;if(!shown){bubble.hidden=false;shown=true}}
 function review(){
  if(dead||busy)return;plan=planFor(paper,session);bubble.hidden=true;lastFocus=document.activeElement;
  root.innerHTML='<article class="cp-paper cr-review" aria-label="三处调整"><header><h1>这一轮，微调三处</h1><small>第二轮 · 演示建议</small></header>'+plan.changes.map(x=>'<section class="cr-change"><h2>'+x.dimension+'</h2>'+(x.quote?'<blockquote>'+esc(x.quote)+'</blockquote>':'')+'<p class="cr-diff">'+(x.unchanged?esc(x.to):textDiff(x.from,x.to))+'</p><p class="cr-reason">'+esc(x.reason)+'</p></section>').join('')+'<footer><button type="button" data-keep>保留原稿</button><button type="button" class="hut-primary" data-apply>采用这三处调整</button></footer></article>';
  root.querySelector('[data-keep]').onclick=()=>{paper.render();lastFocus?.focus?.()};
  root.querySelector('[data-apply]').onclick=()=>{paper.applyRevision(plan);island.classList.remove('cr-ready');beacon.hidden=true;onApplied?.();root.querySelector('.cp-paper').classList.add('cr-applied')};
  root.querySelector('[data-keep]').focus({preventScroll:true});window.scrollTo({top:0,behavior:'smooth'});
 }
 beacon.onclick=()=>{bubble.hidden=!bubble.hidden};bubble.querySelector('[data-review]').onclick=review;
 bubble.querySelector('[data-later]').onclick=()=>{bubble.hidden=true;beacon.focus()};
 return {setBusy(value){busy=value;beacon.disabled=value;if(value)bubble.hidden=true;else announce()},update(takes){count=takes.filter(t=>t.kind!=='performance').length;announce()},destroy(){dead=true;bubble.remove();beacon.remove();island.classList.remove('cr-ready')}};
};
})();
