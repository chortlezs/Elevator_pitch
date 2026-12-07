const videoMetadataKey='pitch-atlas-video-metadata-decisions-v1';
let videoMetadataDecisions={};try{videoMetadataDecisions=JSON.parse(localStorage.getItem(videoMetadataKey)||'{}')||{}}catch{}
const metadataState={pending:false,id:null};
function metadataDecision(id,key){const value=videoMetadataDecisions[id+':'+key],source=videoMetadata.videos[id]?.fields[key];return value?.source===source?.signature?value:null}
function metadataDisplay(value,key){return value==null?'待确认':key==='duration'?String(Number(Number(value).toFixed(3)))+' 秒':String(value)}
function metadataCurrent(id,key){const f=videoMetadata.videos[id].fields[key],d=metadataDecision(id,key);return {value:d?.status==='decided'?d.value:d?.status==='deferred'?null:f.value,status:d?.status==='decided'?'研究者已确认':d?.status==='deferred'?'暂缓确认':f.status,pending:d?.status==='decided'?false:d?.status==='deferred'?true:f.pending}}
function videoContentSummary(id){return videoMetadata.videos[id]?.fields?.purpose?String(metadataCurrent(id,'purpose').value||''):''}
function metadataListCell(id,keys){
 const v=videoMetadata.videos[id];if(!v)return '<span class="minitext">待确认</span>';
 return `<dl class="video-metadata-summary">${keys.map(key=>{const f=videoMetadata.fields.find(f=>f.id===key),current=metadataCurrent(id,key),status=current.status==='一致推断'?'推断':current.status==='研究者已确认'?'已确认':current.status==='暂缓确认'?'待确认':'';
 const value=f.type==='enum'?`<select data-inline-metadata="${esc(key)}" data-video-id="${esc(id)}" aria-label="${esc(id+' '+f.name)}"><option value="" ${current.value==null?'selected':''}>待确认</option>${f.values.map(z=>`<option value="${esc(z)}" ${current.value===z?'selected':''}>${esc(z)}</option>`).join('')}</select>`:esc(metadataDisplay(current.value,key));
 return `<div data-metadata-summary="${esc(key)}"><dt>${esc(f.name)}</dt><dd>${value}${status?` <small>${esc(status)}</small>`:''}<span class="metadata-inline-message" role="status"></span></dd></div>`}).join('')}</dl>`;
}
function persistMetadataDecision(id,key,value,reason,defer=false){
 const f=videoMetadata.fields.find(x=>x.id===key),source=videoMetadata.videos[id]?.fields[key];
 if(!f||!source)throw Error('元数据字段不存在。');
 if(!defer){if(value==null||value==='')throw Error('先填写或选择取值。');if(f.type==='duration'&&(!Number.isFinite(value)||value<=0||value>180))throw Error('时长需为0至180秒之间的数值。');if(f.type==='enum'&&!f.values.includes(value))throw Error('请选择已列出的取值。')}
 const record={video_id:id,field:key,value:defer?null:value,reason,status:defer?'deferred':'decided',source:source.signature,updated_at:new Date().toISOString()};
 const updated={...videoMetadataDecisions,[id+':'+key]:record};try{localStorage.setItem(videoMetadataKey,JSON.stringify(updated));videoMetadataDecisions=updated}catch(err){throw Error('保存失败：'+(err.message||'请检查浏览器存储。'))}
 return record;
}
function saveInlineMetadata(select){
 const id=select.dataset.videoId,key=select.dataset.inlineMetadata,value=select.value,reason=metadataDecision(id,key)?.reason||'';let error='';
 try{persistMetadataDecision(id,key,value,reason,value==='')}catch(err){error=err.message}
 renderData();if(txActiveId===id)renderVideoMetadata();
 const field=[...q('videoBody').querySelectorAll('[data-inline-metadata]')].find(el=>el.dataset.videoId===id&&el.dataset.inlineMetadata===key);
 if(field){field.focus({preventScroll:true});const message=field.parentElement.querySelector('[role="status"]');message.textContent=error||'已保存';message.dataset.state=error?'error':'saved'}
}
function metadataPendingCount(id){return videoMetadata.videos[id]?videoMetadata.fields.filter(f=>metadataCurrent(id,f.id).pending).length:0}
function renderVideoMetadata(){
 if(activeChannel!=='M'||!txActiveId||!q('metadataDetail'))return;
 metadataState.id=txActiveId;renderVideoMetadataDetail();
 const count=q('evidenceTabs')?.querySelector('[data-channel="M"] small');if(count)count.textContent=metadataPendingCount(txActiveId)+' 待确认';
}
function renderVideoMetadataDetail(focusField){
 const id=metadataState.id,v=videoMetadata.videos[id],root=q('metadataDetail');if(!root)return;
 if(!v){root.innerHTML='<p class="vm-empty">当前视频暂无元数据记录。</p>';return}
 root.innerHTML=`<p class="caption">按原交流情境判断；推断与不确定项均保留待确认。时长暂用视频片长，净演讲时长待划定。</p><table class="vm-detail-table"><thead><tr><th>一级维度</th><th>二级维度</th><th>当前取值</th><th>依据与讨论</th></tr></thead><tbody>${videoMetadata.fields.filter(f=>!metadataState.pending||metadataCurrent(id,f.id).pending).map(f=>{const x=v.fields[f.id],current=metadataCurrent(id,f.id),d=metadataDecision(id,f.id);return `<tr id="metadata-field-${esc(f.id)}"><td>${esc(f.group)}</td><td>${esc(f.name)}</td><td><b>${esc(metadataDisplay(current.value,f.id))}</b><small class="${current.pending?'vm-pending':''}">${esc(current.status)}</small><form data-metadata-form="${esc(f.id)}">${f.type==='enum'?`<select name="value" aria-label="${esc(f.name)}取值"><option value="">选择取值</option>${f.values.map(z=>`<option value="${esc(z)}" ${current.value===z?'selected':''}>${esc(z)}</option>`).join('')}</select>`:`<input name="value" ${f.type==='duration'?'type="number" min="0.001" max="180" step="0.001"':'type="text" maxlength="1000"'} aria-label="${esc(f.name)}取值" value="${esc(current.value??'')}">`}<input name="reason" type="text" maxlength="4000" placeholder="你的依据或备注" aria-label="${esc(f.name)}备注" value="${esc(d?.reason||'')}"><div class="vm-form-actions"><button type="submit">保存结论</button><button type="button" data-metadata-defer="${esc(f.id)}">暂缓</button></div><p role="status" data-metadata-message="${esc(f.id)}"></p></form></td><td><div class="vm-opinion"><strong>A：${esc(metadataDisplay(x.a.value,f.id))}</strong><small>${esc({supported:'依据支持',inferred:'推断',uncertain:'不确定'}[x.a.status])}</small><p>${esc(x.a.evidence)}</p><p class="caption">来源：${esc(Array.isArray(x.a.source)?x.a.source.join('；'):x.a.source)}</p></div><div class="vm-opinion"><strong>B：${esc(metadataDisplay(x.b.value,f.id))}</strong><small>${esc({supported:'依据支持',inferred:'推断',uncertain:'不确定'}[x.b.status])}</small><p>${esc(x.b.evidence)}</p><p class="caption">来源：${esc(Array.isArray(x.b.source)?x.b.source.join('；'):x.b.source)}</p></div><p class="vm-discussion"><b>交叉检查与讨论</b> ${esc(x.discussion)}</p>${x.alternatives.length&&x.pending?`<p class="caption">候选：${esc(x.alternatives.map(z=>metadataDisplay(z,f.id)).join(' / '))}</p>`:''}</td></tr>`}).join('')}</tbody></table><p class="caption">结论独立保存，沿用网页的完整备份和文件同步。</p>`;
 if(focusField)document.getElementById('metadata-field-'+focusField)?.scrollIntoView({block:'center',behavior:'smooth'});
}
function saveMetadataDecision(form,defer=false){
 const id=metadataState.id,key=form.dataset.metadataForm,f=videoMetadata.fields.find(x=>x.id===key),raw=form.elements.value.value.trim(),reason=form.elements.reason.value.trim(),message=form.querySelector('[role="status"]');
 const value=f?.type==='duration'?Number(raw):raw;
 try{persistMetadataDecision(id,key,value,reason,defer)}catch(err){message.textContent=err.message;return}
 renderVideoMetadata();renderData();const target=q('metadataDetail')?.querySelector('[data-metadata-message="'+key+'"]');if(target)target.textContent=defer?'已暂缓，仍保留待确认。':'结论已保存。';
}
function openVideoMetadata(id,field){
 if(txActiveId!==id||!q('overlay').classList.contains('open'))openTranscript(id);
 metadataState.id=id;metadataState.pending=false;activeChannel='M';resetChannelEditor();renderTxAnnotations();renderTxSegments();
 if(field)renderVideoMetadataDetail(field);q('evidenceTabs')?.querySelector('[data-channel="M"]')?.focus();
}
function exportVideoMetadata(){const heads=['视频ID','作品','一级维度','二级维度','当前取值','当前状态','A取值','A依据','B取值','B依据','讨论结论','研究者备注'];const rows=[];for(const v of [videoMetadata.videos[txActiveId]].filter(Boolean))for(const f of videoMetadata.fields){const x=v.fields[f.id],c=metadataCurrent(v.id,f.id),d=metadataDecision(v.id,f.id);rows.push([v.id,v.title,f.group,f.name,c.value??'',c.status,x.a.value??'',x.a.evidence,x.b.value??'',x.b.evidence,x.discussion,d?.reason||''])}const csv='\ufeff'+[heads,...rows].map(row=>row.map(x=>'"'+String(x).replace(/"/g,'""')+'"').join(',')).join('\r\n');downloadBlob(txActiveId+'_视频级元数据.csv',csv,'text/csv;charset=utf-8')}
function initializeVideoMetadata(){
 q('videoBody').addEventListener('change',e=>{const select=e.target.closest('[data-inline-metadata]');if(select)saveInlineMetadata(select)});
 const originalRender=renderTxAnnotations;renderTxAnnotations=function(){
  originalRender();const tabs=q('evidenceTabs');if(!tabs)return;
  tabs.insertAdjacentHTML('beforeend',`<button role="tab" type="button" aria-selected="${activeChannel==='M'}" data-channel="M">视频级元数据 <small>${metadataPendingCount(txActiveId)} 待确认</small></button>`);
  q('txEditorHeading').closest('.edit-panel').hidden=activeChannel==='M';
  if(activeChannel!=='M')return;
  metadataState.id=txActiveId;
  q('txAnnotationList').innerHTML=`<section class="vm-case" aria-label="当前视频的元数据"><div class="vm-case-tools"><label><input type="checkbox" data-metadata-pending ${metadataState.pending?'checked':''}> 仅看待确认</label><button type="button" data-metadata-export>导出本条元数据</button></div><div id="metadataDetail"></div></section>`;
  renderVideoMetadata();
 };
 const originalSelection=setTxSelection;setTxSelection=function(a){if(activeChannel!=='M')return originalSelection(a)};
 q('modalContent').addEventListener('submit',e=>{const form=e.target.closest('[data-metadata-form]');if(form){e.preventDefault();saveMetadataDecision(form)}});
 q('modalContent').addEventListener('click',e=>{const defer=e.target.closest('[data-metadata-defer]');if(defer)saveMetadataDecision(defer.closest('form'),true);if(e.target.closest('[data-metadata-export]'))exportVideoMetadata()});
 q('modalContent').addEventListener('change',e=>{if(e.target.matches('[data-metadata-pending]')){metadataState.pending=e.target.checked;renderVideoMetadata()}});
 const originalOpen=openTranscript;openTranscript=function(id){if(id!==metadataState.id)metadataState.pending=false;originalOpen(id)};
}
