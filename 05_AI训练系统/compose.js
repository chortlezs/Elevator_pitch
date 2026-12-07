(()=>{
"use strict";
const esc=t=>String(t??"").replace(/[&<>"']/g,k=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[k]));
const sound=[
 ["停顿","意群结束后停半拍，再接下一句。","//"],
 ["重音","把这个词读得稍长，前后的词读轻。","•"],
 ["语速","放慢这一小段，给听众消化信息的时间。","···"],
 ["语调","句末略降，让这一层意思收住。","↘"],
 ["音量","稳定送气，让句尾仍然清晰。","◖"]
];
const body=[
 ["目光","视线从纸面移向正前方。","◎"],
 ["手势","手掌向外轻摆一次，随即收回。","↔"],
 ["姿态","把重心移回中央，肩膀朝向听众。","↶"],
 ["表情","眉毛略抬，随即放松。","⌁"],
 ["目光","先望向侧方，再看回听众。","↗"]
];
function avatar(dim,k){
 const neutral={brow:0,gazeX:0,gazeY:0,head:0,lean:0,elbowX:60,elbowY:58,wristX:63,wristY:66,mouth:1.6};
 const poses=[{gazeY:-2,head:-4},{elbowX:68,elbowY:45,wristX:73,wristY:28},{lean:-9,head:6,elbowX:66,wristX:69},{brow:-5,head:-3},{gazeX:3,head:10}];
 const a=dim===1?poses[k]:[{mouth:0.6},{mouth:4,brow:-1},{mouth:2,head:3},{head:4,mouth:2.5},{mouth:5}][k];
 const from=dim===1&&(k===2||k===4)?{...neutral,...a}:neutral,to=from===neutral?{...neutral,...a}:neutral;
 const vars=o=>`--ey:${o.brow}px;--px:${o.gazeX}px;--py:${o.gazeY}px;--head:${o.head}deg;--lean:${o.lean}deg;`;
 const path=o=>`M51 47 Q${o.elbowX} ${o.elbowY} ${o.wristX} ${o.wristY}`;
 return `<svg viewBox="0 0 84 78" class="cp-avatar" aria-hidden="true" style="${vars(to)}--ey0:${from.brow}px;--px0:${from.gazeX}px;--py0:${from.gazeY}px;--head0:${from.head}deg;--lean0:${from.lean}deg"><g stroke-linecap="round" stroke-linejoin="round"><path d="M34 67l-5 7m16-7 5 7" stroke="#56493b" stroke-width="5"/><g class="cp-torso"><path d="M32 42Q40 38 48 42l9 25q-16 9-33 0z" fill="${dim?'#b9a3c8':'#93c2ad'}"/><path d="M30 47l-7 14-4 1" fill="none" stroke="#c19572" stroke-width="5"/><path d="${path(to)}" stroke="#c19572" fill="none" stroke-width="5"><animate attributeName="d" values="${path(from)};${path(to)};${path(from)}" dur="1.3s" begin="indefinite" fill="freeze"/></path><g class="cp-head"><path d="M27 27l-9-7 4 13 7 2m24-8 10-7-5 13-6 2" fill="#d1a47d"/><ellipse cx="40" cy="28" rx="15" ry="16" fill="#efd0aa"/><path d="M23 22Q28 9 46 4l10 12 1 7q-19-5-34-1" fill="${dim?'#867293':'#608b6b'}"/><g class="cp-brows" stroke="#765841" stroke-width="1.5"><path d="M30 26l6-1m8 0 6 1"/></g><g class="cp-pupils" fill="#393930"><circle cx="33" cy="30" r="1.7"/><circle cx="47" cy="30" r="1.7"/></g><ellipse cx="40" cy="36" rx="3" ry="${to.mouth}" fill="#92664e"/></g></g></g></svg>`;
}
const style=document.createElement("style");style.textContent=`
#cabin .cp-paper{max-width:1250px;margin:auto;background:#fff8e8;color:#352f27;border-radius:15px;padding:clamp(16px,3vw,42px);box-shadow:0 5px #b39c79}
.cp-paper header h1{font:600 30px/1.25 Georgia,serif;margin:0 0 10px}.cp-toolbar{display:flex;gap:8px;margin:16px 0}.cp-toolbar button,.cp-note{font:inherit;color:inherit;cursor:pointer}.cp-toolbar button{border-radius:25px;border:1px solid #cabb9b;padding:8px 13px;background:#faf4e4;display:flex;align-items:center;gap:6px}.cp-toolbar svg{width:19px;height:25px}.cp-toolbar [aria-pressed=true]{background:#dbece0}.cp-toolbar button:last-child[aria-pressed=true]{background:#eadcec}
.cp-row{display:grid;grid-template-columns:minmax(115px,1fr) minmax(290px,3fr) minmax(115px,1fr);align-items:center;gap:14px;margin:8px 0}.cp-line{grid-column:2;grid-row:1;font:clamp(18px,1.6vw,23px)/1.7 Georgia,"STKaiti",serif;margin:0;border-bottom:1px solid #d9cbb344;padding:10px 0;overflow-wrap:anywhere}.cp-note{grid-row:1;display:grid;grid-template-columns:50px 1fr;align-items:center;gap:4px;text-align:left;background:#e8efe2;border:1px solid transparent;border-radius:12px;padding:7px;font-size:12px;line-height:1.5}.cp-note[data-d="0"]{grid-column:1}.cp-note[data-d="1"]{grid-column:3;background:#efe6ee}.cp-avatar{width:50px}.cp-note b{display:block}.cp-ink{background:transparent;color:#386c57;border:0;border-bottom:2px wavy #76a88d;padding:0;cursor:pointer;font:inherit}.cp-ink[data-d="1"]{color:#77577b;border-bottom:1px dashed #946896}.cp-ink sup{font:600 10px sans-serif}.cp-note:focus,.cp-ink:focus{outline:2px solid #9f8357;outline-offset:2px}.cp-src{font-size:13px;color:#665a47}.cp-src a{text-decoration:underline}.cp-src p{margin:4px 0}
.cp-brows{transform:translateY(var(--ey))}.cp-pupils{transform:translate(var(--px),var(--py))}.cp-head{transform-origin:40px 40px;transform:rotate(var(--head))}.cp-torso{transform-origin:40px 66px;transform:rotate(var(--lean))}
@media(prefers-reduced-motion:no-preference){.cp-play .cp-brows{animation:cbrow 1.3s}.cp-play .cp-pupils{animation:ceye 1.3s}.cp-play .cp-head{animation:chead 1.3s}.cp-play .cp-torso{animation:clean 1.3s}@keyframes cbrow{from{transform:translateY(var(--ey0))}}@keyframes ceye{from{transform:translate(var(--px0),var(--py0))}}@keyframes chead{from{transform:rotate(var(--head0))}}@keyframes clean{from{transform:rotate(var(--lean0))}}}
@media(max-width:760px){.cp-row{grid-template-columns:1fr 1fr;gap:5px}.cp-line{grid-column:1/-1}.cp-note{grid-row:2}.cp-note[data-d="1"]{grid-column:2}.cp-note{grid-template-columns:36px 1fr}.cp-avatar{width:36px}}
`;document.head.append(style);
function script(c){
 if(c.preset==="paper"){
  const rows=window.cabinAcademic?.rows;if(!rows?.length)throw Error("演讲逐字稿未载入。");
  const result=[];let group="";
  for(const r of rows){group+=(group?" ":"")+r.text.trim();if(group.length>90&&(/[.!?]$/.test(group)||group.length>250)){result.push(group);group=""}}
  if(group)result.push(group);return result;
 }
 if(c.preset==="resume")return ["您好，我叫林乔，想应聘产品设计师。","在校园设备借用项目里，我们三个人分工。我负责访谈、梳理预约路径和制作交互原型。","我观察了 6 位第一次借设备的同学。他们常常点到最后一步，才知道设备借不到。于是我把可借时段放进了列表。","后来另外 8 位同学试了原型，7 位独立完成预约。还有一位把归还时间看成了取件时间，我把这两个字段拆开了。","这是原型测试，还没有上线。我带了前后两版确认页，想给您看一次用户反馈怎样改变了设计。"];
 return PitchEngine.generate(c.source,c.kind==="resume"?"career":"academic",c.audience).map(r=>r.text);
}
const anchors=[
 [
 [/160 million tons/i,0,"报完总量，停半拍再解释它指什么。"],
 [/75%/i,1,"让 75% 比周围的词更突出，与前面的 12% 形成对比。"],
 [/12%/,1,"重读回收比例，和随后进入填埋场的比例作对比。"],
 [/microplastics/i,2,"略放慢这个术语，让听众听清词尾。"],
 [/How many of us use smartphones/i,0,"问题说完停一下，给听众回应的时间。"],
 [/depend on graphite/i,1,"把声音落在 graphite 上，点明电池所依赖的材料。"],
 [/no active domestic graphite mines/i,2,"放慢 no active，让听众听清资源缺口。"],
 [/Now this is where/i,0,"开始介绍自己的研究前，先留一拍。"],
 [/graphene additives/i,2,"把材料名称完整读清，再讲它的作用。"],
 [/flat sheets/i,1,"突出 flat，让听众记住材料的形状。"],
 [/no expensive downstream/i,1,"强调 no，交代工艺省去了什么。"],
 [/\$700 per metric ton/i,2,"价格和计量单位连在一起慢读。"],
 [/Plastic costs nothing/i,3,"在 nothing 上收低句尾，与前面的价格形成对比。"],
 [/waiting to be built/i,4,"让最后一个 built 仍然清晰，再结束演讲。"],
 [/我叫林乔/,0,"姓名说完稍停，再报岗位。"],
 [/我负责访谈/,1,"重读“我负责”，区分个人贡献与团队工作。"],
 [/6 位第一次借设备的同学/,2,"放慢样本人数和身份，再说观察结果。"],
 [/7 位独立完成预约/,1,"把重点放在“独立完成”，说明任务的完成条件。"],
 [/还没有上线/,3,"收低句尾，交代这只是原型测试。"]
 ],[
 [/single use plastics/i,2,"说到废弃物时站稳，让开场数字先被听清。"],
 [/landfills/i,1,"手掌向一侧摆出，标示垃圾的去向，再收回。"],
 [/What if|How many of us/i,3,"引出问题时略抬眉，问完放松。"],
 [/electric vehicles/i,4,"从手机转到电动车时，头和视线稍转向另一侧，再回到听众。"],
 [/my research/i,0,"从背景转入自己的工作，抬眼看向听众。"],
 [/into graphite/i,1,"在成品 graphite 处摊开一只手，示意转化完成。"],
 [/stacked on top of one another/i,1,"抬手标出一层的位置，再落回身侧。"],
 [/final product/i,1,"介绍成品时，向外展掌一次。"],
 [/On the other hand/i,2,"转换比较对象时，转正肩膀再开口。"],
 [/Thank you/i,0,"致谢时看向听众，讲完再低头。"],
 [/产品设计师/,0,"说岗位时抬眼看向面试官。"],
 [/三个人分工/,1,"手掌轻摆一次，引出团队分工。"],
 [/最后一步/,3,"轻抬眉，突出用户到最后才遇见的问题。"],
 [/两个字段/,1,"手向一侧摆开，示意两个时间已分开显示。"],
 [/前后两版确认页/,4,"看向作品页，再把视线移回听众。"]
 ]];
function cues(t){
 const picked=[];
 for(let d=0;d<2;d++){
  const generic=d===0?[[/\b\d+(?:[.,]\d+)?%?/,1,"数字稍重读，再接后面的解释。"],[/[\p{Script=Han}]{2,12}(?=[，；])/u,0,"在这个意群之后稍停。"]]:[[/(?:\b(?:how|what|why|where|who)\b[^.!?]*\?|[\p{Script=Han}]{2,16}？)/iu,3,"发问时抬眉，句末恢复自然。"],[/对比|分别|两种|compare|whereas/i,1,"轻摆手掌，区分两个比较对象。"]];
  for(const [pattern,k,note] of [...anchors[d],...generic]){
   const m=t.match(pattern);if(!m)continue;const start=m.index,end=start+m[0].length;
   if(picked.some(p=>start<p.span[1]&&end>p.span[0]))continue;
   picked.push({d,k,note,span:[start,end]});break;
  }
 }
 return picked;
}
function link(url,name){return /^https?:\/\//.test(url||"")?`<a href="${esc(url)}" target="_blank" rel="noopener">${name} ↗</a>`:""}
window.cabinPaper=(root,c)=>{
 const lines=Array.isArray(c.revisedLines)&&c.revisedLines.every(t=>typeof t==="string")?[...c.revisedLines]:script(c);if(!lines.length)throw Error("没有可用正文。");
 let overrides=c.cueOverrides||{};
 const shown=[false,false],academic=c.preset==="paper"?window.cabinAcademic:null;
 function rowCues(t,i){
  const marks=cues(t);
  for(const [d,change] of Object.entries(overrides[i]||{})){
   const start=t.indexOf(change.quote);if(start<0)continue;
   for(let j=marks.length-1;j>=0;j--)if(marks[j].d===Number(d))marks.splice(j,1);
   marks.push({d:Number(d),k:change.k,note:change.note,span:[start,start+change.quote.length]});
  }
  return marks.filter((m,i,a)=>!a.slice(0,i).some(p=>m.span[0]<p.span[1]&&m.span[1]>p.span[0]));
 }
 function render(){
 root.innerHTML=`<div class="cp-paper"><header><h1>${c.kind==="resume"?"求职演讲稿":"学术演讲稿"}</h1>${academic?`<details class="cp-src"><summary>论文与原演讲</summary><p>${esc(academic.title)} · ${esc(academic.author)}、${esc(academic.coauthor)}</p>${link(academic.url||academic.doi,"论文")}　${link(academic.talkUrl,"原演讲")}<p>${esc(academic.captionSource)} 纸面批注是排练建议。</p></details>`:""}</header><div class="cp-toolbar">${["副语言","非语言"].map((n,j)=>`<button data-potion="${j}" aria-pressed="${shown[j]}"><svg viewBox="0 0 24 28" aria-hidden="true"><path d="M9 2h6v7l6 10q2 6-4 6H7q-6 0-4-6l6-10z" fill="#faf5e4" stroke="#685a46"/><path d="M6 16q4-2 9 0l3 0q6 9-2 8H8q-8 0-2-8" fill="${j?'#bb91c5':'#80b59f'}"/></svg>${n}</button>`).join("")}</div>${lines.map((t,i)=>{
 const marks=rowCues(t,i).filter(m=>shown[m.d]).sort((a,b)=>a.span[0]-b.span[0]);let pos=0,html="",notes="";
 for(const m of marks){const [l,r]=m.span,skill=(m.d?body:sound)[m.k],id=(m.d?"B":"A")+(i+1);
 html+=esc(t.slice(pos,l))+`<button class="cp-ink" data-d="${m.d}" data-target="note-${id}" aria-controls="note-${id}">${esc(t.slice(l,r))}<sup>${skill[2]}${i+1}</sup></button>`;pos=r;
 notes+=`<button id="note-${id}" class="cp-note" data-d="${m.d}" title="播放示范">${avatar(m.d,m.k)}<span><b>${skill[2]}${i+1} · ${skill[0]}</b>${esc(m.note)}</span></button>`;
 }
 return `<div class="cp-row"><p class="cp-line">${html+esc(t.slice(pos))}</p>${notes}</div>`;
 }).join("")}</div>`;
 root.querySelectorAll("[data-potion]").forEach(el=>el.onclick=()=>{const n=Number(el.dataset.potion);shown[n]=!shown[n];render();root.querySelector('[data-potion="'+n+'"]').focus({preventScroll:true})});
 function play(note){note.classList.remove("cp-play");void note.offsetWidth;note.classList.add("cp-play");if(!matchMedia("(prefers-reduced-motion:reduce)").matches)note.querySelector("animate")?.beginElement?.()}
 root.querySelectorAll(".cp-note").forEach(el=>el.onclick=()=>play(el));root.querySelectorAll("[data-target]").forEach(el=>el.onclick=()=>{const n=document.getElementById(el.dataset.target);n.focus();play(n)});
 }
 render();return {getScript:()=>lines.join("\n"),getLines:()=>[...lines],getCues:(i)=>rowCues(lines[i],i),render,
 applyRevision(plan){lines.splice(0,lines.length,...plan.lines);overrides=plan.overrides;c.revisedLines=[...lines];c.cueOverrides=overrides;c.demoRevision=1;shown[0]=shown[1]=true;render()}};
};
})();
