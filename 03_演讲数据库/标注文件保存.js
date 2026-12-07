// Three research stores only. Training sessions, recordings and unrelated browser storage are excluded.
const annotationProjectId='05c0d398-6acc-46e8-afa0-d31898494b41';
const annotationArchiveKey='pitch-atlas-annotation-conflicts-v1';
const annotationRevisionKey='pitch-atlas-annotation-revision-v1';
const annotationStores={notes:storageKey,review_decisions:decisionStorageKey,metadata_decisions:videoMetadataKey};
const annotationPersistence={stale:false,lastStored:{},handle:null,diskText:null,revision:0,syncedRevision:-1,busy:false,timer:null,stage:null,error:'',downloadRevision:-1,archive:[],fileLabel:'',restoring:false};
try{annotationPersistence.revision=Number(localStorage.getItem(annotationRevisionKey)||0);annotationPersistence.archive=JSON.parse(localStorage.getItem(annotationArchiveKey)||'[]');if(!Array.isArray(annotationPersistence.archive))annotationPersistence.archive=[]}catch{}
function annotationStable(value){if(Array.isArray(value))return value.map(annotationStable);if(value&&typeof value==='object')return Object.fromEntries(Object.keys(value).sort().map(k=>[k,annotationStable(value[k])]));return value}
function annotationSame(a,b){return JSON.stringify(annotationStable(a))===JSON.stringify(annotationStable(b))}
for(const record of repositoryAnnotationSeed.conflict_history||[])if(!annotationPersistence.archive.some(x=>annotationSame(x,record)))annotationPersistence.archive.push(record);
function annotationSnapshot(){return {schema:'pitch-atlas-annotations-v1',version:1,project_id:annotationProjectId,saved_at:new Date().toISOString(),records:{notes:JSON.parse(JSON.stringify(notes)),review_decisions:JSON.parse(JSON.stringify(researcherDecisions)),metadata_decisions:JSON.parse(JSON.stringify(videoMetadataDecisions))},conflict_history:JSON.parse(JSON.stringify(annotationPersistence.archive))}}
function annotationValidate(raw){
 if(!raw||raw.schema!=='pitch-atlas-annotations-v1'||raw.version!==1||raw.project_id!==annotationProjectId)throw Error('不是本项目支持的完整标注备份。');
 const plain=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
 if(!plain(raw.records)||!['notes','review_decisions','metadata_decisions'].every(k=>plain(raw.records[k]))||!Array.isArray(raw.conflict_history))throw Error('备份缺少完整的三类记录或冲突历史。');
 function scan(x,depth=0){if(depth>35)throw Error('备份嵌套过深。');if(x&&typeof x==='object')for(const k of Object.keys(x)){if(['__proto__','prototype','constructor'].includes(k))throw Error('备份包含无效字段。');scan(x[k],depth+1)}}scan(raw);
 for(const [id,n] of Object.entries(raw.records.notes)){if(!plain(n))throw Error('标注记录格式错误：'+id);if(n.segmentAnnotations!==undefined&&(!Array.isArray(n.segmentAnnotations)||n.segmentAnnotations.some(a=>!plain(a)||typeof a.id!=='string'||typeof a.dimension!=='string'||typeof a.label!=='string'||!Number.isFinite(a.start)||!Number.isFinite(a.end)||a.end<=a.start)))throw Error('片段标注格式错误：'+id);if(n.transcriptSegments!==undefined&&(!Array.isArray(n.transcriptSegments)||n.transcriptSegments.some(s=>!plain(s)||typeof s.text!=='string'||!Number.isFinite(s.start)||!Number.isFinite(s.end))))throw Error('字幕格式错误：'+id)}
 for(const bucket of ['review_decisions','metadata_decisions'])for(const [id,d] of Object.entries(raw.records[bucket]))if(!plain(d)||typeof d.source!=='string')throw Error('裁决记录格式错误：'+id);
 return raw;
}
function annotationSummary(packet){return Object.entries(packet.records).map(([key,values])=>({notes:'演讲标注',review_decisions:'分歧裁决',metadata_decisions:'元数据结论'}[key]+' '+Object.keys(values).length+' 条')).join(' · ')}
function annotationStatus(){
 const s=annotationPersistence,el=q('annotationSaveStatus');if(!el)return;
 if(s.error){el.textContent=s.error;el.dataset.state='error';return}
 if(s.busy){el.textContent='正在写入标注文件…';el.dataset.state='pending';return}
 if(s.handle&&s.syncedRevision===s.revision){el.textContent='已写入 '+s.fileLabel;el.dataset.state='saved';return}
 if(s.handle){el.textContent='浏览器已保存，文件待同步';el.dataset.state='pending';return}
 el.textContent=s.downloadRevision===s.revision?'完整备份已下载，可提交 Git':'浏览器已保存 · 尚未关联标注文件';el.dataset.state='pending';
}
function annotationChanged(){
 const s=annotationPersistence;for(const key of Object.values(annotationStores))s.lastStored[key]=localStorage.getItem(key);if(s.restoring)return;s.revision++;s.error='';
 try{localStorage.setItem(annotationRevisionKey,String(s.revision))}catch{s.error='浏览器未能记录保存状态，请立即下载完整备份。'}
 annotationStatus();clearTimeout(s.timer);if(s.handle)s.timer=setTimeout(()=>annotationWrite(false),650);
}
function annotationLocalFailure(){annotationPersistence.error=annotationPersistence.stale?'另一个页面已更新标注，本页未覆盖；请先下载本页备份，再刷新合并。':'浏览器保存失败，当前修改尚未持久保存；请下载完整备份。';annotationStatus()}
function annotationAssertCurrent(key){const s=annotationPersistence;if(s.stale||s.lastStored[key]!==localStorage.getItem(key)){s.stale=true;clearTimeout(s.timer);throw Error('其他页面已更新标注，请先下载本页备份，再刷新合并。')}}
function annotationDb(){return new Promise((resolve,reject)=>{const request=indexedDB.open('pitch-atlas-annotation-files-v1',1);request.onupgradeneeded=()=>request.result.createObjectStore('files');request.onerror=()=>reject(request.error||Error('无法打开备份存储'));request.onsuccess=()=>resolve(request.result)})}
async function annotationDbPut(key,value){const db=await annotationDb();try{await new Promise((resolve,reject)=>{const tx=db.transaction('files','readwrite');tx.objectStore('files').put(value,key);tx.oncomplete=resolve;tx.onerror=()=>reject(tx.error);tx.onabort=()=>reject(tx.error)})}finally{db.close()}}
async function annotationDbGet(key){const db=await annotationDb();try{return await new Promise((resolve,reject)=>{const tx=db.transaction('files','readonly'),req=tx.objectStore('files').get(key);req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error)})}finally{db.close()}}
function annotationDownload(){const s=annotationPersistence;downloadBlob('演讲标注.json',JSON.stringify(annotationStable(annotationSnapshot()),null,2)+'\n','application/json;charset=utf-8');s.downloadRevision=s.revision;s.error='';annotationStatus()}
async function annotationReadFile(file){if(file.size>30*1024*1024)throw Error('备份超过30MB，请核对是否选中了标注JSON。');const text=await file.text();if(!text.trim())return {text,packet:null};return {text,packet:annotationValidate(JSON.parse(text.replace(/^\uFEFF/,'')))}}
async function annotationConnect(){
 const s=annotationPersistence;
 if(!window.showSaveFilePicker){s.error='此浏览器不能直接关联文件，请用“下载完整备份”保存JSON。';annotationStatus();return}
 try{
  // Obtain the handle during the user's click; never request a folder or unrelated files.
  const handle=await window.showSaveFilePicker({suggestedName:'演讲标注.json',types:[{description:'本项目完整标注JSON',accept:{'application/json':['.json']}}]});
  const current=await annotationReadFile(await handle.getFile());
  if(current.packet){annotationStage(current.packet,{handle,text:current.text,label:handle.name});return}
  s.handle=handle;s.diskText=current.text;s.fileLabel=handle.name;s.syncedRevision=-1;s.error='';
  try{await annotationDbPut('handle',handle)}catch{}await annotationWrite(true);
 }catch(err){if(err.name!=='AbortError'){s.error='关联失败：'+err.message;annotationStatus()}}
}
async function annotationWrite(manual=false){
 const s=annotationPersistence;clearTimeout(s.timer);
 if(!s.handle){if(manual)await annotationConnect();return}if(s.busy||s.stage||s.stale)return;
 try{
  let permission=await s.handle.queryPermission({mode:'readwrite'});
  if(permission!=='granted'&&manual)permission=await s.handle.requestPermission({mode:'readwrite'});
  if(permission!=='granted'){s.error='文件写入权限待恢复，点击“同步标注文件”。';annotationStatus();return}
  const latest=await annotationReadFile(await s.handle.getFile());
  if(latest.text!==s.diskText){
   if(manual&&latest.packet){annotationStage(latest.packet,{handle:s.handle,text:latest.text,label:s.fileLabel});return}
   if(manual&&!latest.packet){s.diskText=latest.text;return await annotationWrite(true)}
   s.error='文件在别处已变更，自动写入已暂停；点击“同步标注文件”合并。';annotationStatus();return;
  }
  s.busy=true;s.error='';annotationStatus();const revision=s.revision,packet=annotationSnapshot(),text=JSON.stringify(annotationStable(packet),null,2)+'\n';
  let writer;try{writer=await s.handle.createWritable({mode:'exclusive'});const lockedText=await (await s.handle.getFile()).text();if(lockedText!==s.diskText)throw Error('文件已变更，未覆盖，请重新同步合并。');await writer.write(text);await writer.close()}catch(err){try{await writer?.abort()}catch{}throw err}
  const verified=await (await s.handle.getFile()).text();if(verified!==text)throw Error('文件写入后核对不一致，请下载备份。');
  s.diskText=text;s.syncedRevision=revision;
 }catch(err){s.error='文件尚未保存：'+err.message}
 finally{s.busy=false;annotationStatus();if(!s.error&&s.revision!==s.syncedRevision)s.timer=setTimeout(()=>annotationWrite(false),300)}
}
function annotationPlan(packet){const local=annotationSnapshot(),merged=JSON.parse(JSON.stringify(local)),conflicts=[];let added=0;
 for(const bucket of Object.keys(annotationStores))for(const [key,value] of Object.entries(packet.records[bucket])){
  const existing=local.records[bucket][key];if(existing===undefined){merged.records[bucket][key]=value;added++}
  else if(!annotationSame(existing,value))conflicts.push({bucket,key,current:existing,incoming:value});
 }
 for(const archived of packet.conflict_history)if(!merged.conflict_history.some(x=>annotationSame(x,archived)))merged.conflict_history.push(archived);
 return {merged,conflicts,added};
}
function annotationStage(packet,link=null){
 annotationValidate(packet);const plan=annotationPlan(packet),s=annotationPersistence;clearTimeout(s.timer);s.stage={packet,link,choices:{},revision:s.revision,plan};
 q('annotationRestoreSummary').textContent=annotationSummary(packet)+'；新增 '+plan.added+' 条，冲突 '+plan.conflicts.length+' 条。未冲突记录合并，未选用的冲突版本仍保留在备份历史中。';
 q('annotationRestoreConflicts').innerHTML=plan.conflicts.map((c,i)=>`<article><b>${esc(c.key)}</b> <small>${esc({notes:'演讲标注',review_decisions:'分歧裁决',metadata_decisions:'元数据结论'}[c.bucket])}</small><label>采用 <select data-annotation-choice="${i}"><option value="current">当前浏览器记录</option><option value="incoming">备份文件记录</option></select></label><details><summary>查看双方内容</summary><div class="annotation-conflict-values"><pre>${esc(JSON.stringify(c.current,null,2))}</pre><pre>${esc(JSON.stringify(c.incoming,null,2))}</pre></div></details></article>`).join('')||'<p>没有冲突记录。</p>';
 q('annotationRestoreMessage').textContent='';q('annotationRestoreApply').textContent=link?'合并并关联文件':'合并到当前浏览器';q('annotationRestore').showModal();
}
function annotationRefresh(){renderRubric();renderData();disagreementRows=withSavedDisagreementDecisions(buildDisagreementRows());renderDisagreementList();renderDisagreementDetail();renderVideoMetadata();if(txActiveId)openTranscript(txActiveId)}
async function annotationApply(){
 const s=annotationPersistence,stage=s.stage;if(!stage)return;
 const message=q('annotationRestoreMessage');
 if(s.stale||stage.revision!==s.revision){message.textContent='当前标注已变化，请取消并重新读取备份，避免覆盖新修改。';return}
 q('annotationRestoreApply').disabled=true;
 try{
  const {merged,conflicts}=stage.plan;
  for(let i=0;i<conflicts.length;i++){
   const c=conflicts[i],useIncoming=q('annotationRestoreConflicts').querySelector('[data-annotation-choice="'+i+'"]').value==='incoming';
   merged.records[c.bucket][c.key]=useIncoming?c.incoming:c.current;
   merged.conflict_history.push({at:new Date().toISOString(),bucket:c.bucket,key:c.key,chosen:useIncoming?'file':'browser',browser:c.current,file:c.incoming});
  }
  // Recovery checkpoint must finish before a restore changes any live record.
  await annotationDbPut('before-last-restore',annotationSnapshot());
  const updates={...Object.fromEntries(Object.entries(annotationStores).map(([bucket,key])=>[key,JSON.stringify(merged.records[bucket])])),[annotationArchiveKey]:JSON.stringify(merged.conflict_history)};
  const previous=Object.fromEntries(Object.keys(updates).map(key=>[key,localStorage.getItem(key)]));
  try{for(const [key,value] of Object.entries(updates))localStorage.setItem(key,value)}catch(err){for(const [key,value] of Object.entries(previous))try{value===null?localStorage.removeItem(key):localStorage.setItem(key,value)}catch{}throw Error('浏览器存储不足，未应用恢复。')}
  notes=merged.records.notes;researcherDecisions=merged.records.review_decisions;videoMetadataDecisions=merged.records.metadata_decisions;s.archive=merged.conflict_history;
  if(stage.link){s.handle=stage.link.handle;s.diskText=stage.link.text;s.fileLabel=stage.link.label;s.syncedRevision=-1;try{await annotationDbPut('handle',s.handle)}catch{}}
  s.stage=null;q('annotationRestore').close();annotationChanged();annotationRefresh();if(s.handle)await annotationWrite(true);
 }catch(err){message.textContent='恢复未完成：'+err.message}
 finally{q('annotationRestoreApply').disabled=false}
}
async function initializeAnnotationPersistence(){
 queueMicrotask(()=>{for(const key of Object.values(annotationStores))annotationPersistence.lastStored[key]=localStorage.getItem(key);window.pitchAnnotationPersistence={changed:annotationChanged,failed:annotationLocalFailure,assertCurrent:annotationAssertCurrent}});
 try{localStorage.setItem(decisionStorageKey,JSON.stringify(researcherDecisions));localStorage.setItem(videoMetadataKey,JSON.stringify(videoMetadataDecisions))}catch{annotationLocalFailure()}
 q('annotationDownload').onclick=annotationDownload;q('annotationConnect').onclick=annotationConnect;q('annotationSync').onclick=()=>annotationWrite(true);
 q('annotationRestoreOpen').onclick=()=>q('annotationRestoreInput').click();
 q('annotationRestoreInput').onchange=async e=>{const file=e.target.files?.[0];if(!file)return;try{const value=await annotationReadFile(file);if(!value.packet)throw Error('备份为空。');annotationStage(value.packet)}catch(err){annotationPersistence.error='备份未导入：'+err.message;annotationStatus()}finally{e.target.value=''}};
 q('annotationRestore').addEventListener('cancel',()=>{annotationPersistence.stage=null});
 q('annotationRestoreApply').onclick=annotationApply;q('annotationRestoreCancel').onclick=()=>{annotationPersistence.stage=null;q('annotationRestore').close()};
 q('annotationCheckpoint').onclick=async()=>{try{const packet=await annotationDbGet('before-last-restore');if(!packet)throw Error('尚无恢复前快照。');downloadBlob('演讲标注_恢复前快照.json',JSON.stringify(annotationStable(packet),null,2)+'\n','application/json;charset=utf-8')}catch(err){annotationPersistence.error=err.message;annotationStatus()}};
 q('annotationMergeProject').onclick=()=>annotationStage(repositoryAnnotationSeed);
 // The user must initiate permission restoration after opening the page again.
 try{const handle=await annotationDbGet('handle');if(handle){annotationPersistence.handle=handle;annotationPersistence.fileLabel=handle.name;annotationPersistence.error='已记住标注文件，点击“同步标注文件”核对并恢复写入。';annotationPersistence.diskText=null}}catch{}
 annotationStatus();
 window.addEventListener('beforeunload',e=>{const s=annotationPersistence;if(s.handle&&(s.busy||s.syncedRevision!==s.revision)){e.preventDefault();e.returnValue=''}});
 window.addEventListener('storage',e=>{if(Object.values(annotationStores).includes(e.key)){annotationPersistence.stale=true;annotationPersistence.error='另一个页面修改了浏览器标注；本页自动写入已暂停，请刷新后同步文件。';clearTimeout(annotationPersistence.timer);annotationPersistence.handle=null;annotationStatus()}});
 const seedHas=Object.values(repositoryAnnotationSeed.records).some(x=>Object.keys(x).length);q('annotationMergeProject').hidden=!seedHas;
}
