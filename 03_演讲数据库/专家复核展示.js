// AI expert interpretation is read-only and separate from the five-stage annotations.
function expertCase(id){
 const item=speechExpertReview.videos[id];
 if(!item||!speechExpertReview.reviewed_ids.includes(id))return null;
 const segs=getNote(id).transcriptSegments||[],source=item.source_segments;
 if(segs.length!==source.length||!source.every((s,i)=>s.text===segs[i].text&&Math.abs(s.start-segs[i].start)<.0001&&Math.abs(s.end-segs[i].end)<.0001))return null;
 return item;
}
function languageCoveredRanges(id,i,textLength){
 return (getNote(id).segmentAnnotations||[]).filter(a=>a.dimension==='LMIT').flatMap(a=>{
  if(a.firstSegment!=null&&a.lastSegment!=null){
   if(i<a.firstSegment||i>a.lastSegment)return [];
   return [[i===a.firstSegment?(a.startOffset??0):0,i===a.lastSegment?(a.endOffset??textLength):textLength]];
  }
  const seg=getNote(id).transcriptSegments?.[i];
  return seg&&a.start<seg.end&&a.end>seg.start?[[0,textLength]]:[];
 }).map(([a,b])=>[Math.max(0,a),Math.min(textLength,b)]).filter(([a,b])=>b>a);
}
function renderLanguageText(seg,i){
 const ranges=languageCoveredRanges(txActiveId,i,seg.text.length),review=expertCase(txActiveId);
 const explanations=(review?.explanations||[]).filter(n=>n.source!=='proposed-removal'&&i>=n.firstSegment&&i<=n.lastSegment).map(n=>({
  start:i===n.firstSegment?n.startOffset:0,end:i===n.lastSegment?n.endOffset:seg.text.length,item:n
 }));
 const bounds=[...new Set([0,seg.text.length,...ranges.flat(),...explanations.flatMap(n=>[n.start,n.end])])].sort((a,b)=>a-b);
 return bounds.slice(1).map((end,k)=>{
  const start=bounds[k],text=esc(seg.text.slice(start,end));
  if(ranges.some(([a,b])=>a<=start&&b>=end))return `<mark class="tx-language-mark">${text}</mark>`;
  const note=explanations.find(n=>n.start<=start&&n.end>=end)?.item;
  return note?`<mark class="tx-other-mark" data-expert-explanation="${esc(note.id)}" title="${esc(note.function+'：'+note.reason)}">${text}</mark>`:text;
 }).join('');
}
function expertReviewHtml(){
 const review=expertCase(txActiveId);if(!review)return '';
 const notes=getNote(txActiveId).segmentAnnotations||[];
 const changes=review.changes.filter(c=>{
  if(c.action==='add')return true;
  const current=notes.find(a=>a.id===c.annotation_id);
  return current&&current.label===c.before_label&&current.quote===c.before_quote;
 });
 const diff=changes.length?`<section class="tx-expert-diffs" aria-label="专家复核分歧"><h3>专家复核 · ${changes.length} 处分歧 <small>AI意见，初标保留</small></h3>${changes.map(c=>`<article class="tx-expert-change" data-review-language-diff="${esc(c.id)}"><header><b>${esc(c.action==='add'?'未标注':c.before_label)} <span aria-hidden="true">→</span> ${esc(c.after_label||c.other_function||'不纳入五阶段')}${c.action==='revise'?' · 范围/说明调整':''}</b><button data-focus-seg="${c.firstSegment}">定位字幕</button></header>${c.action==='revise'&&c.before_quote!==c.quote?`<blockquote class="tx-diff-before"><small>初标范围</small>${esc(c.before_quote)}</blockquote><blockquote class="tx-diff-after"><small>专家建议范围</small>${esc(c.quote)}</blockquote>`:`<blockquote>${esc(c.quote)}</blockquote>`}<p>${esc(c.reason)}</p></article>`).join('')}</section>`:'';
 const explanations=review.explanations.filter(n=>n.source!=='proposed-removal').filter(n=>{
  for(let i=n.firstSegment;i<=n.lastSegment;i++){
   const t=review.source_segments[i].text,l=i===n.firstSegment?n.startOffset:0,r=i===n.lastSegment?n.endOffset:t.length;
   const covered=languageCoveredRanges(txActiveId,i,t.length);
   let cursor=l;
   for(const [a,b] of covered.sort((x,y)=>x[0]-y[0])){if(a>cursor&&a<r)return true;cursor=Math.max(cursor,b)}
   if(cursor<r)return true;
  }
  return false;
 });
 const other=explanations.length?`<section class="tx-other-notes" aria-label="未标文字的作用说明"><h3><i></i> 未标部分的作用 <small>解释，不是新增量规标签</small></h3>${explanations.map(n=>`<article class="tx-other-note" id="${esc(n.id)}"><header><b>${esc(n.function)}</b><button data-focus-seg="${n.firstSegment}">定位字幕</button></header><blockquote>${esc(n.quote)}</blockquote><p>${esc(n.reason)}</p>${n.uncertain?'<small>需结合原声或画面确认</small>':''}</article>`).join('')}</section>`:'';
 // Put disagreements first so they are visible without scrolling through every initial label.
 return {diff,other};
}
