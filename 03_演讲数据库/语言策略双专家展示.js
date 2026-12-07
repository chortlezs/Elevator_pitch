// Two independent AI text readings; source annotations and researcher decisions stay separate.
const languageStrategyState={dimension:'',expert:'both',onlyDiff:false,focus:[]};
function languageStrategyCase(id){
 const item=languageStrategies.videos[id];if(!item)return null;
 const segs=getNote(id).transcriptSegments||[];
 return segs.length===item.source_segments.length&&item.source_segments.every((s,i)=>s.text===segs[i].text&&Math.abs(s.start-segs[i].start)<.0001&&Math.abs(s.end-segs[i].end)<.0001)?item:null;
}
function strategyAnnotations(id=txActiveId){
 const item=languageStrategyCase(id);if(!item)return [];
 const state=languageStrategyState,allowed=new Set(item.groups.filter(g=>!state.onlyDiff||g.pending).flatMap(g=>[g.a_id,g.b_id]).filter(Boolean));
 return [...(state.expert!=='b'?item.annotations_a:[]),...(state.expert!=='a'?item.annotations_b:[])].filter(a=>(!state.dimension||state.dimension===a.dimension)&&allowed.has(a.id));
}
function strategySummary(item,dimension,expert){
 return languageStrategies.dimensions.find(d=>d.id===dimension).labels;
}
function strategySummaryText(item,dimension,expert){
 const names=Object.keys(strategySummary(item,dimension,expert)),rows=item['annotations_'+expert];
 return names.map(label=>{const count=rows.filter(a=>a.dimension===dimension&&a.label===label).length;return count?label+' ×'+count:''}).filter(Boolean).join(' · ')||'未发现明确命中';
}
function languageStrategyHtml(){
 const item=languageStrategyCase(txActiveId);if(!item)return languageStrategies.videos[txActiveId]?'<p class="caption">当前字幕已变更，策略标注暂不显示，需重新对应原文。</p>':'';
 const state=languageStrategyState,selected=new Set(strategyAnnotations().map(a=>a.id));
 const groups=item.groups.filter(g=>(!state.dimension||state.dimension===g.dimension)&&(!state.onlyDiff||g.pending)&&[g.a_id,g.b_id].some(id=>selected.has(id)));
 const annotations=[...item.annotations_a,...item.annotations_b];
 return `<section class="ls-review" aria-label="理解与参与策略双专家标注"><header class="ls-head"><h3>理解与参与策略 <small>${languageStrategies.version>=2?'逐篇自查与交叉复核':'两位 AI 独立判读'}</small></h3><span>${item.groups.filter(g=>g.pending).length} 组分歧</span></header>${item.self_review_a?`<p class="caption">已逐篇自查并交叉复核。A：${esc(item.self_review_a.review_note||'全文已复查')} B：${esc(item.self_review_b?.review_note||'全文已复查')}</p><details class="ls-history"><summary>本轮修改与上轮记录</summary><p>A：${esc((item.self_review_a.changes||[]).join('；')||'保留原判断')}</p><p>B：${esc((item.self_review_b?.changes||[]).join('；')||'保留原判断')}</p><p>上轮 A ${languageStrategies.history_videos?.[txActiveId]?.annotations_a?.length??0} 处，B ${languageStrategies.history_videos?.[txActiveId]?.annotations_b?.length??0} 处；原始证据与既有裁决保留。</p><p>交叉复核 A：${esc(item.cross_review_a?.note||'见本轮逐项依据')}<br>交叉复核 B：${esc(item.cross_review_b?.note||'见本轮逐项依据')}</p>${['a','b'].map(e=>`<details><summary>上轮专家 ${e.toUpperCase()} 原始意见</summary>${(languageStrategies.history_videos?.[txActiveId]?.['annotations_'+e]||[]).map(a=>`<p><b>${esc(a.label)}</b> ${esc(a.quote)}<br><small>${esc(a.reason)}${a.uncertain?' · 待确认':''}</small></p>`).join('')||'<p>上轮无明确命中。</p>'}</details>`).join('')}</details>`:''}<div class="ls-summary">${['LCOMP','LENG'].map(d=>`<div><b>${d==='LCOMP'?'理解策略':'参与策略'}</b><p><strong>A</strong> ${esc(strategySummaryText(item,d,'a'))}</p><p><strong>B</strong> ${esc(strategySummaryText(item,d,'b'))}</p></div>`).join('')}</div><div class="ls-controls"><label>维度 <select data-ls-dimension><option value="">两组策略</option><option value="LCOMP" ${state.dimension==='LCOMP'?'selected':''}>理解策略</option><option value="LENG" ${state.dimension==='LENG'?'selected':''}>参与策略</option></select></label><label>专家 <select data-ls-expert><option value="both">A / B 对照</option><option value="a" ${state.expert==='a'?'selected':''}>专家 A</option><option value="b" ${state.expert==='b'?'selected':''}>专家 B</option></select></label><label><input type="checkbox" data-ls-diff ${state.onlyDiff?'checked':''}> 仅看分歧</label></div><p class="caption">下方原文可定位；时间沿用字幕句段。双方一致仍待研究者复核。</p>${groups.map(g=>`<article class="ls-card ${g.pending?'ls-pending':''}" id="ls-card-${esc(g.id)}" data-review-strategy-diff="${esc(g.id)}"><header><b>${g.dimension==='LCOMP'?'理解':'参与'} · ${esc(g.a_label===g.b_label?g.a_label:g.a_label+' / '+g.b_label)}</b><small>${esc(g.expert_agreed&&g.needs_verification?'双方一致 · 待核实':g.status)}</small><button data-ls-focus="${esc(g.id)}">定位原文</button><button data-tx-seek="${g.start}">${timeFmt(g.start)} ↗</button></header>${[['A',g.a_id],['B',g.b_id]].filter(([expert])=>state.expert==='both'||expert.toLowerCase()===state.expert).map(([expert,id])=>{const a=annotations.find(a=>a.id===id);return `<div class="ls-opinion"><strong>专家 ${expert}${a?' · '+esc(a.label):' · 未标注'}</strong>${a?`<blockquote>${esc(a.quote)}</blockquote><p>${esc(a.reason)}${a.uncertain?' <em>待确认</em>':''}</p>`:'<p>该专家未在此处标注。</p>'}</div>`}).join('')}</article>`).join('')||'<p class="caption">当前筛选下无明确命中。</p>'}${item.notes_a||item.notes_b?`<p class="caption">${item.notes_a?'A：'+esc(item.notes_a):''}${item.notes_b?'<br>B：'+esc(item.notes_b):''}</p>`:''}</section>`;
}
function renderStrategyLanguageText(seg,i){
 const annotations=strategyAnnotations(),ranges=languageCoveredRanges(txActiveId,i,seg.text.length),review=expertCase(txActiveId);
 const manual=(getNote(txActiveId).segmentAnnotations||[]).filter(a=>['LCOMP','LENG'].includes(a.dimension)&&i>=a.firstSegment&&i<=a.lastSegment).map(a=>({a,start:i===a.firstSegment?(a.startOffset??0):0,end:i===a.lastSegment?(a.endOffset??seg.text.length):seg.text.length}));
 const hits=annotations.filter(a=>i>=a.firstSegment&&i<=a.lastSegment).map(a=>({a,start:i===a.firstSegment?a.startOffset:0,end:i===a.lastSegment?a.endOffset:seg.text.length}));
 const other=(review?.explanations||[]).filter(n=>n.source!=='proposed-removal'&&i>=n.firstSegment&&i<=n.lastSegment).map(n=>({start:i===n.firstSegment?n.startOffset:0,end:i===n.lastSegment?n.endOffset:seg.text.length,n}));
 const bounds=[...new Set([0,seg.text.length,...ranges.flat(),...manual.flatMap(h=>[h.start,h.end]),...hits.flatMap(h=>[h.start,h.end]),...other.flatMap(h=>[h.start,h.end])])].sort((a,b)=>a-b);
 return bounds.slice(1).map((end,k)=>{
  const start=bounds[k],chunk=esc(seg.text.slice(start,end)),current=hits.filter(h=>h.start<=start&&h.end>=end),ids=current.map(h=>h.a.id);
  let content=chunk;
  if(ranges.some(([a,b])=>a<=start&&b>=end))content=`<mark class="tx-language-mark">${content}</mark>`;
  else{const note=other.find(h=>h.start<=start&&h.end>=end)?.n;if(note)content=`<mark class="tx-other-mark" data-expert-explanation="${esc(note.id)}" title="${esc(note.function+'：'+note.reason)}">${content}</mark>`}
  for(const h of manual.filter(h=>h.start<=start&&h.end>=end))content=`<span class="ls-text ${h.a.dimension==='LCOMP'?'ls-comp':'ls-eng'}" title="${esc('手工标注 · '+h.a.label)}">${content}</span>`;
  if(current.length){const dim=[...new Set(current.map(h=>h.a.dimension))],title=current.map(h=>h.a.expert+' · '+h.a.label+'：'+h.a.reason).join('\n');content=`<span class="ls-text ${dim.length>1?'ls-mixed':dim[0]==='LCOMP'?'ls-comp':'ls-eng'} ${ids.some(id=>languageStrategyState.focus.includes(id))?'ls-focus':''}" data-ls-ids="${esc(JSON.stringify(ids))}" role="button" tabindex="0" title="${esc(title)}">${content}</span>`}
  return content;
 }).join('');
}
function strategyCueBadges(seg,i){
 const rows=strategyAnnotations().filter(a=>a.firstSegment===i),groups=new Map();
 for(const a of rows){const key=a.dimension+'|'+a.label;if(!groups.has(key))groups.set(key,[]);groups.get(key).push(a)}
 return rows.length?`<div class="ls-badges" contenteditable="false" data-source-decoration>${[...groups.values()].map(as=>`<button class="${as[0].dimension==='LCOMP'?'ls-comp':'ls-eng'}" data-ls-ids="${esc(JSON.stringify(as.map(a=>a.id)))}" title="${esc(as.map(a=>a.expert+'：'+a.reason).join('\n'))}">${as[0].dimension==='LCOMP'?'理解':'参与'}：${esc(as[0].label)} <small>${[...new Set(as.map(a=>a.expert))].join('/')}</small></button>`).join('')}</div>`:'';
}
function focusLanguageStrategy(ids,scrollCard=true){
 languageStrategyState.focus=ids;renderTxSegments();const item=languageStrategyCase(txActiveId);if(!item)return;
 const a=[...item.annotations_a,...item.annotations_b].find(a=>ids.includes(a.id));if(a)q('txSegments').querySelector('[data-segment="'+a.firstSegment+'"]')?.scrollIntoView({block:'center',behavior:'smooth'});
 q('txAnnotationList').querySelectorAll('.ls-card').forEach(el=>el.classList.remove('is-selected'));
 for(const g of item.groups.filter(g=>[g.a_id,g.b_id].some(id=>ids.includes(id)))){const card=document.getElementById('ls-card-'+g.id);card?.classList.add('is-selected');if(scrollCard)card?.scrollIntoView({block:'center',behavior:'smooth'})}
}
function initializeLanguageStrategies(){
 renderLanguageText=renderStrategyLanguageText;
 const originalSegments=renderTxSegments;renderTxSegments=function(){originalSegments();if(activeChannel!=='L')return;const tr=getTranscript(txRow(txActiveId));if(!tr)return;for(const line of q('txSegments')?.querySelectorAll('.tx-line')||[]){const i=+line.dataset.segment;line.querySelectorAll('.ls-badges').forEach(el=>el.remove());line.insertAdjacentHTML('beforeend',strategyCueBadges(tr.segments[i],i))}};
 const originalAnnotations=renderTxAnnotations;renderTxAnnotations=function(){originalAnnotations();if(activeChannel==='L'){q('txAnnotationList')?.insertAdjacentHTML('afterbegin',languageStrategyHtml());const item=languageStrategyCase(txActiveId),count=q('evidenceTabs')?.querySelector('[data-channel="L"] small');if(item&&count)count.textContent=(getNote(txActiveId).segmentAnnotations||[]).filter(a=>a.dimension[0]==='L').length+' 原标注 · '+(item.annotations_a.length+item.annotations_b.length)+' 策略标注'}};
 const originalBuild=buildDisagreementRows;buildDisagreementRows=function(){const rows=originalBuild();
  for(const [id,v] of Object.entries(languageStrategies.videos))for(const g of v.groups.filter(g=>g.pending||g.expert_agreed&&g.needs_verification)){const item={...g,id:'strategy:'+g.id,diff_id:g.id,video_id:id,title:v.title,domain:'strategies',dimension:g.dimension,before:g.a_label,after:g.b_label,a_reason:g.a_reason,b_reason:g.b_reason,initial_status:g.expert_agreed?'双方一致 · 待核实':g.status,channel:'L'};item.source=disagreementSource(item);rows.push(item)}
  const current=new Set(rows.map(x=>x.id));
  for(const [id,v] of Object.entries(languageStrategies.history_videos||{}))for(const g of v.groups.filter(g=>g.pending)){if(current.has('strategy:'+g.id))continue;const item={...g,id:'strategy:'+g.id,diff_id:g.id,video_id:id,title:v.title,domain:'strategies',dimension:g.dimension,before:g.a_label,after:g.b_label,a_reason:g.a_reason,b_reason:g.b_reason,initial_status:'上轮记录',historical:true,channel:'L'};item.source=disagreementSource(item);rows.push(item)}
  return rows.sort((a,b)=>a.video_id.localeCompare(b.video_id)||a.start-b.start||a.domain.localeCompare(b.domain))};
 const originalOpen=openDisagreementSource;openDisagreementSource=function(item){if(item.saved_only||item.domain!=='strategies')return originalOpen(item);q('disagreementAudio')?.pause();disagreementModalId=item.id;languageStrategyState.dimension='';languageStrategyState.expert='both';languageStrategyState.onlyDiff=false;openTranscript(item.video_id);activeChannel='L';resetChannelEditor();renderTxAnnotations();renderTxSegments();const g=languageStrategies.videos[item.video_id].groups.find(g=>g.id===item.diff_id);if(g)focusLanguageStrategy([g.a_id,g.b_id].filter(Boolean));else if(item.historical){const line=q('txSegments').querySelector('[data-segment="'+item.firstSegment+'"]');line?.scrollIntoView({block:'center'});q('txAnnotationList').insertAdjacentHTML('afterbegin','<p class="caption">此项为上轮策略记录，当前结果已复查；原意见与裁决继续保留。</p>')}const back=document.createElement('button');back.type='button';back.textContent='返回分歧汇总';back.onclick=()=>{closeTx();q('disagreementPanel').hidden=false;q('disagreementDetail').scrollIntoView({block:'nearest'})};q('modalContent').querySelector('.tx-toolbar').prepend(back)};
 q('rubricGroups').addEventListener('click',e=>{const button=e.target.closest('[data-strategy-open]');if(button)openTranscript(button.dataset.strategyOpen)});
 q('modalContent').addEventListener('click',e=>{const hit=e.target.closest('[data-ls-ids]');if(hit){if(window.getSelection()?.toString().trim())return;focusLanguageStrategy(JSON.parse(hit.dataset.lsIds));return}const locate=e.target.closest('[data-ls-focus]');if(locate){const g=languageStrategyCase(txActiveId)?.groups.find(g=>g.id===locate.dataset.lsFocus);if(g)focusLanguageStrategy([g.a_id,g.b_id].filter(Boolean),false)}});
 q('modalContent').addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&e.target.matches('.ls-text[data-ls-ids]')){e.preventDefault();focusLanguageStrategy(JSON.parse(e.target.dataset.lsIds))}});
 q('modalContent').addEventListener('change',e=>{if(e.target.matches('[data-ls-dimension]'))languageStrategyState.dimension=e.target.value;else if(e.target.matches('[data-ls-expert]'))languageStrategyState.expert=e.target.value;else if(e.target.matches('[data-ls-diff]'))languageStrategyState.onlyDiff=e.target.checked;else return;renderTxAnnotations();renderTxSegments()});
 // Strategy badges are siblings of .tx-text, so source selection remains literal.
}
