const decisionStorageKey='pitch-atlas-researcher-decisions-v1';
let researcherDecisions={};
try{researcherDecisions=JSON.parse(localStorage.getItem(decisionStorageKey)||'{}')||{}}catch{}
let disagreementRows=[],selectedDisagreement=null,disagreementModalId=null;
const disagreementFilters={domain:'',dimension:'',status:'pending',search:''};
function disagreementSource(item){return JSON.stringify([item.video_id,item.dimension,item.start,item.end,item.before,item.after,item.quote,item.a_id,item.b_id])}
function itemDecision(item){if(item.saved_decision)return item.saved_decision;const d=researcherDecisions[item.id];return d?.source===disagreementSource(item)?d:null}
function withSavedDisagreementDecisions(rows){
 const result=[...rows];
 for(const [key,record] of Object.entries(researcherDecisions)){
  if(!record||!record.choice)continue;
  const current=rows.find(item=>item.id===key);
  if(current&&record.source===disagreementSource(current))continue;
  let source=[];try{const parsed=JSON.parse(record.source);if(Array.isArray(parsed))source=parsed}catch{}
  const original=record.original||{},video=record.video_id||source[0]||'',dimension=record.dimension||source[1]||'';
  result.push({id:'saved:'+key,saved_decision_key:key,saved_decision:record,saved_only:true,historical:true,video_id:video,title:txRow(video)?.['作品']||video,
   domain:key.startsWith('language:')?'language':key.startsWith('strategy:')?'strategies':'prosody',dimension,channel:dimension.startsWith('L')?'L':'P',
   start:original.start??source[2]??0,end:original.end??source[3]??0,before:original.before??source[4]??'',after:original.after??source[5]??'',quote:original.quote??source[6]??'',
   a_id:source[7],b_id:source[8],initial_status:'历史来源',a_reason:'',b_reason:'',reason:''});
 }
 return result.sort((a,b)=>a.video_id.localeCompare(b.video_id)||a.start-b.start||a.id.localeCompare(b.id));
}
function showDisagreementStatus(status,id=null){
 disagreementFilters.status=status;q('disagreementStatus').value=status;
 const rows=filteredDisagreements();selectedDisagreement=id&&rows.some(x=>x.id===id)?id:rows[0]?.id||null;
 renderDisagreementList();renderDisagreementDetail();
}
function showAllSavedDisagreements(){
 disagreementFilters.domain='';disagreementFilters.dimension='';disagreementFilters.search='';
 q('disagreementDomain').value='';q('disagreementDimension').value='';q('disagreementSearch').value='';showDisagreementStatus('decided');
}
function decisionReceipt(item,goNext=false){
 const root=q('disagreementSaveStatus');if(!root)return;
 root.replaceChildren();const label=document.createElement('span');label.textContent=(goNext?'上一项':'')+'已保存至“已裁决”。';root.append(label);
 const button=document.createElement('button');button.type='button';button.textContent='查看已裁决';button.dataset.showSavedDecision=item.id;button.onclick=()=>showDisagreementStatus('decided',item.id);root.append(button);
}
function decisionIsFinal(d){return !!d?.choice&&d.choice!=='uncertain'}
function buildDisagreementRows(){
 const result=[];
 for(const [id,v] of Object.entries(speechExpertReview.videos)){
  for(const c of v.changes||[])result.push({id:'language:'+id+':'+(c.annotation_id||c.id),video_id:id,domain:'language',dimension:'LMIT',start:c.start,end:c.end,
   before:c.before_label||'未标',after:c.after_label||c.other_function||'不纳入五阶段',quote:c.quote,before_quote:c.before_quote,
   reason:c.reason,initial_status:'语言复核分歧',channel:'L',annotation_id:c.annotation_id,diff_id:c.id});
 }
 if(typeof prosodyNegotiation!=='undefined')for(const [id,v] of Object.entries(prosodyNegotiation.videos)){
  for(const c of [...v.uncertain,...v.unresolved,...v.resolved])result.push({id:'prosody:'+c.dispute_id,dispute_id:c.dispute_id,video_id:id,domain:'prosody',dimension:c.dimension,
   start:c.start,end:c.end,before:c.a_label,after:c.b_label,a_id:c.a_id,b_id:c.b_id,quote:disagreementAudioQuote(id,c.start,c.end),
   reason:c.reason||c.question||'',a_reason:c.a_reason,b_reason:c.b_reason,initial_status:v.resolved.some(x=>x.dispute_id===c.dispute_id)?'专家已协商':'副语言待确认',channel:'P'});
 }
 for(const item of result){const row=txRow(item.video_id);item.title=row?.['作品']||item.video_id;item.source=disagreementSource(item)}
 return result.sort((a,b)=>a.video_id.localeCompare(b.video_id)||a.start-b.start||a.domain.localeCompare(b.domain));
}
function disagreementAudioQuote(id,start,end){
 const review=typeof paralanguageReview!=='undefined'?paralanguageReview.videos[id]:null;
 return (review?.source_segments||[]).filter(s=>s.start<end&&s.end>start).map(s=>s.text).join(' ');
}
function disagreementPending(item){return !item.historical&&!item.expert_agreed&&item.initial_status!=='专家已协商'&&!decisionIsFinal(itemDecision(item))}
function disagreementDisplayLabel(item,label){return item.dimension==='LMIT'?label:formatProsodyLabel({dimension:item.dimension,label})}
function disagreementStatus(item){const d=itemDecision(item);return item.saved_only?(decisionIsFinal(d)?'已裁决 · 历史来源':'暂缓 · 历史来源'):item.historical?(decisionIsFinal(d)?'已裁决 · 上轮记录':'上轮记录'):decisionIsFinal(d)?'已裁决':d?.choice==='uncertain'?'暂缓确认':item.expert_agreed?item.initial_status:item.initial_status==='专家已协商'?'专家已协商':'待裁决'}
function filteredDisagreements(){
 const f=disagreementFilters;return disagreementRows.filter(x=>(!f.domain||x.domain===f.domain)&&(!f.dimension||x.dimension===f.dimension)&&
  (f.status==='all'||f.status==='history'&&x.historical||f.status==='pending'&&disagreementPending(x)||f.status==='decided'&&decisionIsFinal(itemDecision(x))||f.status==='expert'&&(x.expert_agreed||x.initial_status==='专家已协商'))&&
  (!f.search||[x.video_id,x.title,x.quote,x.before,x.after].join(' ').toLowerCase().includes(f.search)));
}
function updateDisagreementEntry(){
 const count=disagreementRows.filter(disagreementPending).length,button=q('openDisagreements');
 if(button)button.innerHTML='分歧汇总 <strong>'+count+'</strong>';
}
function renderDisagreementList(){
 const rows=filteredDisagreements(),pending=disagreementRows.filter(disagreementPending).length;
 q('disagreementProgress').textContent=pending+' 项待裁决 · '+disagreementRows.filter(x=>decisionIsFinal(itemDecision(x))).length+' 项已裁决 · '+disagreementRows.filter(x=>!x.historical&&(x.expert_agreed||x.initial_status==='专家已协商')).length+' 项双方一致';
 q('disagreementListCount').textContent=rows.length+' 项';
 const done=disagreementRows.filter(x=>decisionIsFinal(itemDecision(x))).length;
 q('showPendingDecisions').textContent='待裁决 '+pending;q('showSavedDecisions').textContent='已裁决 '+done;
 q('showPendingDecisions').setAttribute('aria-pressed',String(disagreementFilters.status==='pending'));q('showSavedDecisions').setAttribute('aria-pressed',String(disagreementFilters.status==='decided'));

 q('disagreementRows').innerHTML=rows.length?rows.map(x=>`<tr class="${selectedDisagreement===x.id?'selected':''}"><td><button data-review-item="${esc(x.id)}"><strong>${esc(x.video_id)}</strong><span>${esc(x.title)}</span></button></td><td>${esc(x.domain==='language'?'语言':rubric.find(r=>r.id===x.dimension)?.name||x.dimension)}</td><td>${timeFmt(x.start)}</td><td>${decisionIsFinal(itemDecision(x))?`<b class="dr-saved-value">${esc(itemDecision(x).conclusion||itemDecision(x).choice)}</b>`:`${esc(x.before)} <span aria-hidden="true">→</span> ${esc(x.after)}`}</td><td><span class="dr-status ${decisionIsFinal(itemDecision(x))?'done':''}">${esc(disagreementStatus(x))}</span></td></tr>`).join(''):'<tr><td colspan="5" class="dr-empty">当前筛选下没有项目。</td></tr>';
 updateDisagreementEntry();
}
function renderDisagreementDetail(){
 const item=disagreementRows.find(x=>x.id===selectedDisagreement),root=q('disagreementDetail');
 if(!item){root.innerHTML='<p class="dr-empty">从左侧选择一项，查看原文、双方意见并记录结论。</p>';return}
 const current=itemDecision(item),choices=item.domain==='language'?[['expert','采纳专家建议'],['original','保留原标注'],['uncertain','暂缓，继续确认']]:[['a','采用 A'],['b','采用 B'],['both','分别保留 A / B'],['no_label','本处不标注'],['uncertain','暂缓，继续确认']];
 if(current?.choice==='custom')choices.push(['custom','已存结论：'+current.conclusion]);
 root.innerHTML=`<header class="dr-detail-head"><small>${esc(item.id)}</small><h3>${esc(item.video_id)} · ${esc(item.title)}</h3><p>${formatSpan(item.start,item.end)} · ${esc(item.initial_status)}</p></header>${current?`<div class="dr-saved-result"><b>${decisionIsFinal(current)?'你的裁决':'暂缓记录'}：${esc(current.conclusion||'待确认')}</b><small>${esc(current.updated_at?new Date(current.updated_at).toLocaleString('zh-CN'):'')}</small>${current.previous_versions?.length?`<details class="dr-decision-history"><summary>裁决历史 · ${current.previous_versions.length}</summary>${current.previous_versions.map(v=>`<p>${esc(v.conclusion||v.choice)} <small>${esc(v.updated_at||'')}</small></p>`).join('')}</details>`:''}</div>`:''}<div class="dr-comparison"><div><small>${item.domain==='language'?'原标注':'专家 A'}</small><b>${esc(disagreementDisplayLabel(item,item.before))}</b></div><span aria-hidden="true">→</span><div><small>${item.domain==='language'?'专家建议':'专家 B'}</small><b>${esc(disagreementDisplayLabel(item,item.after))}</b></div></div><blockquote>${esc(item.quote)}</blockquote><div class="dr-source-actions"><button data-review-source>打开原文</button><button data-review-listen>回听此处</button></div><audio id="disagreementAudio" controls preload="none" hidden></audio><div class="dr-opinions">${item.domain==='language'?`<p>${esc(item.reason)}</p>`:`<p><b>A：</b>${esc(item.a_reason||'')}</p><p><b>B：</b>${esc(item.b_reason||'')}</p>`}</div><form id="disagreementDecision"><label for="disagreementChoice">你的结论</label><select id="disagreementChoice"><option value="">选择处理方式</option>${choices.map(([value,name])=>`<option value="${value}">${name}</option>`).join('')}</select><div class="dr-decision-actions"><button type="submit" class="dr-primary">保存结论</button><button type="button" data-save-next>保存并下一项</button><button type="button" data-review-next>下一项</button></div><p role="status" id="disagreementSaveStatus"></p></form>`;
 if(item.saved_only||item.expert_agreed||item.initial_status==='专家已协商'){q('disagreementDecision').outerHTML='<p role="status" id="disagreementSaveStatus"></p>'}
 else{
  q('disagreementChoice').value=current?.choice||'';
  q('disagreementDecision').onsubmit=e=>{e.preventDefault();saveDisagreementDecision(false)};
  root.querySelector('[data-save-next]').onclick=()=>saveDisagreementDecision(true);root.querySelector('[data-review-next]').onclick=nextDisagreement;
 }
 root.querySelector('[data-review-source]').onclick=()=>openDisagreementSource(item);
 root.querySelector('[data-review-listen]').onclick=()=>{
  const audio=q('disagreementAudio'),review=typeof paralanguageReview!=='undefined'?paralanguageReview.videos[item.video_id]:null;
  if(!review?.audio_url){q('disagreementSaveStatus').textContent='本条没有本地音轨，可打开原文后访问原视频。';return}
  audio.hidden=false;if(audio.getAttribute('src')!==review.audio_url)audio.src=review.audio_url;
  audio.currentTime=Math.max(0,item.start-.3);audio.ontimeupdate=()=>{if(audio.currentTime>=item.end+.4){audio.pause();audio.ontimeupdate=null}};
  audio.play().catch(()=>q('disagreementSaveStatus').textContent='回听未载入，请保持 HTML 与配套音频文件夹在一起。');
 };
}
function selectDisagreement(id){q('disagreementAudio')?.pause();selectedDisagreement=id;renderDisagreementList();renderDisagreementDetail()}
function nextDisagreement(){const rows=filteredDisagreements(),index=rows.findIndex(x=>x.id===selectedDisagreement),next=rows[index+1]||rows[0];if(next)selectDisagreement(next.id);else{selectedDisagreement=null;renderDisagreementList();renderDisagreementDetail()}}
function saveDisagreementDecision(goNext){
 const item=disagreementRows.find(x=>x.id===selectedDisagreement);if(!item)return;
 const choice=q('disagreementChoice').value,previous=itemDecision(item),storedPrevious=researcherDecisions[item.id];
 if(!choice){q('disagreementSaveStatus').textContent='请选择结论。';return}
 const values={a:disagreementDisplayLabel(item,item.before),b:disagreementDisplayLabel(item,item.after),both:disagreementDisplayLabel(item,item.before)+'；'+disagreementDisplayLabel(item,item.after),original:item.before,expert:item.after,no_label:'本处不标注',uncertain:'暂缓确认'};
 const conclusion=choice==='custom'?previous?.conclusion:values[choice],reason=previous?.reason||'';
 if(conclusion==null){q('disagreementSaveStatus').textContent='请选择有效结论。';return}
 const visible=filteredDisagreements(),position=visible.findIndex(x=>x.id===item.id),next=visible[position+1]||visible[position-1];
 const record={id:item.id,video_id:item.video_id,dimension:item.dimension,source:disagreementSource(item),choice,conclusion,reason,updated_at:new Date().toISOString(),status:choice==='uncertain'?'暂缓':'已给结论',original:{before:item.before,after:item.after,quote:item.quote,start:item.start,end:item.end}};
 const versions=[...(storedPrevious?.previous_versions||[])];
 if(storedPrevious&&(storedPrevious.choice!==record.choice||storedPrevious.conclusion!==record.conclusion||storedPrevious.reason!==record.reason||storedPrevious.source!==record.source)){
  const {previous_versions,...snapshot}=storedPrevious;versions.push(snapshot);
 }
 if(versions.length)record.previous_versions=versions;
 const updated={...researcherDecisions,[item.id]:record};
 try{const serialized=JSON.stringify(updated);localStorage.setItem(decisionStorageKey,JSON.stringify(updated));if(localStorage.getItem(decisionStorageKey)!==serialized)throw Error('保存核对失败');researcherDecisions=updated}catch{q('disagreementSaveStatus').textContent='浏览器未能保存，请检查存储权限或空间。结论尚未保存。';return}
 disagreementRows=withSavedDisagreementDecisions(buildDisagreementRows());
 if(goNext&&next&&next.id!==item.id){selectDisagreement(next.id);if(choice==='uncertain')q('disagreementSaveStatus').textContent='上一项已暂缓，仍在待裁决中。';else decisionReceipt(item,true)}
 else{renderDisagreementList();renderDisagreementDetail();if(choice==='uncertain')q('disagreementSaveStatus').textContent='已暂缓，仍在待裁决中。';else decisionReceipt(item)}

}
function openDisagreementSource(item){
 if(item.saved_only){
  if(!txRow(item.video_id)){q('disagreementSaveStatus').textContent='原视频已不在当前列表中，历史裁决仍保留。';return}
  openTranscript(item.video_id);activeChannel=item.channel;resetChannelEditor();renderTxAnnotations();renderTxSegments();
  const segments=getNote(item.video_id).transcriptSegments||[],first=Math.max(0,segments.findIndex(s=>s.end>item.start&&s.start<item.end));q('txSegments')?.querySelector('[data-segment="'+first+'"]')?.scrollIntoView({block:'center'});return;
 }
 q('disagreementAudio')?.pause();disagreementModalId=item.id;openTranscript(item.video_id);activeChannel=item.channel;resetChannelEditor();renderTxAnnotations();renderTxSegments();
 const note=q('txAnnotationList'),review=item.domain==='language'?expertCase(item.video_id):audioReviewCase(item.video_id);
 const source=review?.source_segments||getNote(item.video_id).transcriptSegments||[];
 let first=item.domain==='language'?speechExpertReview.videos[item.video_id].changes.find(x=>x.id===item.diff_id)?.firstSegment:source.findIndex(s=>s.end>item.start&&s.start<item.end);
 if(first<0||first==null)first=0;
 const line=q('txSegments').querySelector('[data-segment="'+first+'"]');line?.classList.add('picked');line?.scrollIntoView({block:'center'});
 const negotiated=typeof prosodyNegotiation!=='undefined'?prosodyNegotiation.videos[item.video_id]:null;
 const linkedAnnotation=negotiated?[...negotiated.pending_markers,...negotiated.consensus_annotations].find(a=>a.negotiation_id===item.dispute_id):null;
 const card=item.domain==='language'?note.querySelector('[data-review-language-diff="'+CSS.escape(item.diff_id)+'"]'):
  linkedAnnotation?document.getElementById('audio-card-'+linkedAnnotation.id):note.querySelector('[data-review-prosody-diff="'+CSS.escape(item.dispute_id)+'"]');
 if(card){card.classList.add('is-selected');card.scrollIntoView({block:'center'})}
 const back=document.createElement('button');back.type='button';back.textContent='返回分歧汇总';back.dataset.returnDisagreements='';back.onclick=()=>{closeTx();q('disagreementPanel').hidden=false;q('disagreementDetail').scrollIntoView({block:'nearest'})};
 q('modalContent').querySelector('.tx-toolbar').prepend(back);
}
function exportDisagreementDecisions(){
 const header=['项目ID','视频ID','作品','维度','开始秒','结束秒','原意见A','原意见B或建议','当前状态','研究者处理方式','研究者结论','备注依据','保存时间','原文'];
 const rows=disagreementRows.map(item=>{const d=itemDecision(item);return [item.id,item.video_id,item.title,item.dimension,item.start,item.end,item.before,item.after,disagreementStatus(item),d?.choice||'',d?.conclusion||'',d?.reason||'',d?.updated_at||'',item.quote]});
 const csv='\ufeff'+[header,...rows].map(row=>row.map(x=>'"'+String(x??'').replace(/"/g,'""')+'"').join(',')).join('\r\n');
 downloadBlob('分歧裁决记录.csv',csv,'text/csv;charset=utf-8');
}
function initDisagreementReview(){
 disagreementRows=withSavedDisagreementDecisions(buildDisagreementRows());
 q('openDisagreements').onclick=()=>{
  const panel=q('disagreementPanel');panel.hidden=!panel.hidden;
  q('openDisagreements').setAttribute('aria-expanded',String(!panel.hidden));
  if(!panel.hidden){if(!selectedDisagreement)selectedDisagreement=filteredDisagreements()[0]?.id||null;renderDisagreementList();renderDisagreementDetail();panel.scrollIntoView({block:'start',behavior:'smooth'})}
  else q('disagreementAudio')?.pause();
 };
 q('disagreementRows').onclick=e=>{const button=e.target.closest('[data-review-item]');if(button)selectDisagreement(button.dataset.reviewItem)};
 for(const [id,key] of [['disagreementDomain','domain'],['disagreementDimension','dimension'],['disagreementStatus','status']])q(id).onchange=e=>{
  disagreementFilters[key]=e.target.value;selectedDisagreement=filteredDisagreements()[0]?.id||null;renderDisagreementList();renderDisagreementDetail();
 };
 q('disagreementSearch').oninput=e=>{disagreementFilters.search=e.target.value.toLowerCase().trim();selectedDisagreement=filteredDisagreements()[0]?.id||null;renderDisagreementList();renderDisagreementDetail()};
 q('showPendingDecisions').onclick=()=>showDisagreementStatus('pending');q('showSavedDecisions').onclick=showAllSavedDisagreements;
 q('exportDisagreementDecisions').onclick=exportDisagreementDecisions;
 document.querySelectorAll('.tab').forEach(button=>button.addEventListener('click',()=>q('disagreementAudio')?.pause()));
 updateDisagreementEntry();
}
