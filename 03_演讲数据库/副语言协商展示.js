function prosodyNegotiationCase(id){
 if(typeof prosodyNegotiation==='undefined')return null;
 const item=prosodyNegotiation.videos[id],review=audioReviewCase(id);
 return item&&review?.audio_sha256===item.audio_sha256?item:null;
}
function displayedAudioAnnotations(review){
 const negotiation=prosodyNegotiationCase(txActiveId);
 if(!negotiation)return [...review.annotations_a.map(a=>({...a,expert:'A'})),...review.annotations_b.map(a=>({...a,expert:'B'}))];
 const affected=new Set(negotiation.affected_annotation_ids);
 return [...review.annotations_a.filter(a=>!affected.has(a.id)).map(a=>({...a,expert:'A'})),
         ...review.annotations_b.filter(a=>!affected.has(a.id)).map(a=>({...a,expert:'B'})),
         ...negotiation.consensus_annotations.map(a=>({...a,expert:'A/B协商'})),
         ...negotiation.pending_markers.map(a=>({...a,expert:'待确认',review_only:true}))];
}
function prosodyNegotiationHtml(){
 const discussion=prosodyNegotiationCase(txActiveId);if(!discussion)return '';
 const play=(a,b)=>`<button class="tx-audio-play" data-audio-start="${a}" data-audio-end="${b}">听 ${seconds(a)}–${seconds(b)}</button>`;
 const unresolved=discussion.unresolved.length?`<section class="tx-audio-diffs tx-final-disputes"><h3>仍需你裁决 · ${discussion.unresolved.length} 处</h3>${discussion.unresolved.map(d=>`<article class="tx-audio-candidate"><header><b>${esc(formatProsodyLabel({dimension:d.dimension,label:d.a_label}))} / ${esc(formatProsodyLabel({dimension:d.dimension,label:d.b_label}))}</b>${play(d.start,d.end)}</header><p>A：${esc(d.a_reason)}</p><p>B：${esc(d.b_reason)}</p><p>${esc(d.question||'两位复核后仍未达成一致，请结合原声裁决。')}</p></article>`).join('')}</section>`:'';
 const uncertain=discussion.uncertain.length?`<section class="tx-review-uncertain"><h3>仍需回听确认 · ${discussion.uncertain.length} 处</h3><p class="caption">双方同意证据不足，未强改成一致标签；原测量和逐项讨论保留。</p><details><summary>查看具体位置与理由</summary>${discussion.uncertain.map(d=>`<article class="tx-audio-candidate" data-review-prosody-diff="${esc(d.dispute_id)}"><header><b>${esc(rubric.find(r=>r.id===d.dimension)?.name||d.dimension)} · 待确认</b>${play(d.start,d.end)}</header><p>${esc(d.reason)}</p></article>`).join('')}</details></section>`:'';
 return `<section class="tx-negotiation-summary"><p class="caption">已逐处复查并交换意见：${discussion.original_disputes} 处原分歧，${discussion.resolved.length} 处达成具体结论，${discussion.uncertain.length} 处双方同意暂不定标签，${discussion.unresolved.length} 处仍不同意。</p>${unresolved}${uncertain}</section>`;
}
