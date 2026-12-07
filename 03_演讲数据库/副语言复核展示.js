function audioReviewCase(id){
 const review=paralanguageReview.videos[id];if(!review)return null;
 if(!review.source_segments)return review;
 const segs=getNote(id).transcriptSegments||[];
 if(segs.length!==review.source_segments.length||!review.source_segments.every((s,i)=>s.text===segs[i].text&&Math.abs(s.start-segs[i].start)<.0001&&Math.abs(s.end-segs[i].end)<.0001))return null;
 return review;
}
function currentProsodyLabel(a){
 // Existing researcher records are never rewritten. Only compatible old labels
 // get a display alias; old categories with different meanings stay historical.
 if(a.dimension==='P02'&&['句间停顿','重点停顿','填充停顿','异常停顿'].includes(a.label))return '停顿';
 if(a.dimension==='P03'&&['关键词重读','对比重读','重读错位'].includes(a.label))return '重音';
 return a.label;
}
function formatProsodyLabel(a){
 const label=currentProsodyLabel(a);
 if(a.dimension==='P01')return '语速：'+label;
 if(a.dimension==='P04')return '语调：'+label.replace(/^语调/,'');
 if(a.dimension==='P05')return '音量：'+({'正常音量':'正常','音量大':'大','音量小':'小'}[label]||label);
 return label;
}
function isLegacyProsody(a){
 if(a.dimension?.[0]!=='P')return false;
 if(!(rubric.find(r=>r.id===a.dimension)?.labels||[]).includes(currentProsodyLabel(a)))return true;
 if(a.dimension==='P01'&&a.label==='快慢变化'&&!a.sentence_id){
  const review=audioReviewCase(txActiveId),units=review?.sentence_units||[];
  if(units.length&&!units.some(s=>a.start>=s.start-.2&&a.end<=s.end+.2))return true;
 }
 return false;
}
function linkedProsodyAnnotations(){
 const review=audioReviewCase(txActiveId);
 const automatic=review?.source_segments?(typeof displayedAudioAnnotations==='function'?displayedAudioAnnotations(review):[...review.annotations_a.map(a=>({...a,expert:'A'})),...review.annotations_b.map(a=>({...a,expert:'B'}))]):[];
 const existing=(getNote(txActiveId).segmentAnnotations||[]).filter(a=>a.dimension?.[0]==='P'&&!isLegacyProsody(a)).map(a=>({...a,label:currentProsodyLabel(a),expert:'已有'}));
 return [...existing,...automatic];
}
function prosodyRangesForCue(a,i,seg){
 if(a.text_ranges)return a.text_ranges.filter(r=>r.segmentIndex===i).map(r=>[r.startOffset,r.endOffset]);
 if(a.firstSegment!=null&&i>=a.firstSegment&&i<=a.lastSegment)return [[i===a.firstSegment?(a.startOffset??0):0,i===a.lastSegment?(a.endOffset??seg.text.length):seg.text.length]];
 return a.start<seg.end&&a.end>seg.start?[[0,seg.text.length]]:[];
}
function renderProsodyText(seg,i){
 const anns=linkedProsodyAnnotations();
 const spans=anns.flatMap(a=>prosodyRangesForCue(a,i,seg).map(([l,r])=>({l:Math.max(0,l),r:Math.min(seg.text.length,r),annotation:a}))).filter(x=>x.r>x.l);
 const nonPause=spans.filter(x=>x.annotation.dimension!=='P02');
 const pauses=anns.filter(a=>a.dimension==='P02'&&(a.pause_anchor?a.pause_anchor.segmentIndex===i:prosodyRangesForCue(a,i,seg).length)).map(a=>({annotation:a,l:a.pause_anchor?.offset??prosodyRangesForCue(a,i,seg)[0][0]}));
 const bounds=[...new Set([0,seg.text.length,...nonPause.flatMap(x=>[x.l,x.r]),...pauses.map(x=>x.l)])].filter(x=>x>=0&&x<=seg.text.length).sort((a,b)=>a-b);
 const pausePin=items=>{const ids=[...new Set(items.map(x=>x.annotation.id))];return `<span class="tx-pause-pin" role="button" tabindex="0" data-prosody-ids="${esc(JSON.stringify(ids))}" title="${esc(items.map(x=>x.annotation.expert+' · 停顿 '+formatSpan(x.annotation.start,x.annotation.end)).join('\n'))}" aria-label="停顿位置，点击定位与回听"></span>`};
 let rendered='';
 for(let j=0;j<bounds.length-1;j++){
  const l=bounds[j],r=bounds[j+1],hit=nonPause.filter(x=>x.l<=l&&x.r>=r),pause=pauses.filter(x=>x.l===l);
  if(pause.length)rendered+=pausePin(pause);
  const words=esc(seg.text.slice(l,r));
  if(!hit.length){rendered+=words;continue}
  const labels=[...new Set(hit.map(x=>formatProsodyLabel(x.annotation)))],ids=[...new Set(hit.map(x=>x.annotation.id))];
  const dims=[...new Set(hit.map(x=>x.annotation.dimension))].join(' ');
  rendered+=`<mark class="tx-prosody-mark" data-prosody-dimensions="${dims}" data-prosody-ids="${esc(JSON.stringify(ids))}" title="${esc(labels.join(' / '))}">${words}</mark>`;
 }
 const tail=pauses.filter(x=>x.l===seg.text.length);if(tail.length)rendered+=pausePin(tail);
 return rendered;
}
function prosodyCueBadges(seg,i){
 const annotations=linkedProsodyAnnotations().filter(a=>prosodyRangesForCue(a,i,seg).length);
 const groups=new Map();
 for(const a of annotations){const key=a.dimension+'|'+currentProsodyLabel(a);if(!groups.has(key))groups.set(key,[]);groups.get(key).push(a)}
 return groups.size?`<div class="tx-prosody-labels" aria-label="本段副语言标记">${[...groups.values()].map(items=>{const first=items[0],experts=[...new Set(items.map(x=>x.expert))];return `<button type="button" data-prosody-ids="${esc(JSON.stringify(items.map(x=>x.id)))}" data-label-dimension="${first.dimension}" title="${esc(experts.join(' / '))} · ${items.length} 处对应记录">${esc(formatProsodyLabel(first))}${first.legacy?'（旧）':''}<small>${esc(experts.join('/'))}</small></button>`}).join('')}</div>`:'';
}
function focusProsodyCandidates(ids,play=true){
 const review=audioReviewCase(txActiveId),all=linkedProsodyAnnotations(),selected=all.filter(a=>ids.includes(a.id));if(!selected.length)return;
 const first=selected.find(a=>a.expert==='A')||selected[0];
 document.querySelectorAll('.tx-audio-candidate.is-selected').forEach(el=>el.classList.remove('is-selected'));
 for(const id of ids){const card=document.getElementById('audio-card-'+id);if(card)card.classList.add('is-selected')}
 const card=ids.map(id=>document.getElementById('audio-card-'+id)).find(Boolean);
 card?.scrollIntoView({block:'center',behavior:'smooth'});
 q('txSegments')?.querySelectorAll('.tx-line').forEach(el=>{const i=+el.dataset.segment,s=getNote(txActiveId).transcriptSegments[i];el.classList.toggle('picked',selected.some(a=>prosodyRangesForCue(a,i,s).length))});
 if(play)playProsodyWindow(first.start,first.end);
}
function playProsodyWindow(start,end){
 const audio=q('txReviewAudio');if(!audio)return;
 audio.currentTime=Math.max(0,start-.25);audio.ontimeupdate=()=>{if(audio.currentTime>=end+.3){audio.pause();audio.ontimeupdate=null}};
 audio.play().catch(()=>{q('txReviewAudioStatus').textContent='回听文件未载入，请使用带音频的数据集ZIP或点击原片时间。'});
}
function audioEvidenceText(a){
 const e=a?.evidence||{},parts=[];
 if(e.gap_seconds!=null)parts.push('间隔 '+e.gap_seconds.toFixed(2)+' s');
 if(e.interval_seconds!=null)parts.push('间隔 '+e.interval_seconds.toFixed(2)+' s');
 if(e.delta_semitones!=null)parts.push('首尾 '+Number(e.delta_semitones).toFixed(2)+' 半音');
 if(e.start_hz!=null&&e.end_hz!=null)parts.push(Number(e.start_hz).toFixed(0)+' → '+Number(e.end_hz).toFixed(0)+' Hz');
 if(e.early_f0_hz!=null&&e.late_f0_hz!=null)parts.push(Number(e.early_f0_hz).toFixed(0)+' → '+Number(e.late_f0_hz).toFixed(0)+' Hz');
 if(e.rate!=null)parts.push('语段 '+Number(e.rate).toFixed(0)+' /活动分钟');
 if(e.baseline_rate!=null)parts.push('基线 '+Number(e.baseline_rate).toFixed(0));
 if(e.rate_per_activity_minute!=null)parts.push('语段 '+Number(e.rate_per_activity_minute).toFixed(0)+' /活动分钟');
 if(e.ratio_to_baseline!=null)parts.push('相对基线 '+Number(e.ratio_to_baseline).toFixed(2)+'倍');
 if(e.rates)parts.push('相邻窗 '+e.rates.map(x=>Number(x).toFixed(0)).join(' → '));
 if(e.direction)parts.push(e.direction);
 if(e.range_db!=null)parts.push('变化范围 '+Number(e.range_db).toFixed(2)+' dB');
 if(e.difference_db!=null)parts.push('局部差 '+Number(e.difference_db).toFixed(2)+' dB');
 if(e.contrast_db!=null)parts.push('与邻近窗差 '+Number(e.contrast_db).toFixed(2)+' dB');
 if(e.voiced_fraction!=null)parts.push('有声 '+Math.round(e.voiced_fraction*100)+'%');
 if(e.voiced_coverage!=null)parts.push('有声 '+Math.round(e.voiced_coverage*100)+'%');
 if(e.token_probability!=null)parts.push('机器词概率 '+e.token_probability);
 if(e.median_dbfs!=null)parts.push('本段 '+e.median_dbfs+' dBFS');
 if(e.baseline_rate_dbfs!=null)parts.push('本视频基线 '+e.baseline_rate_dbfs+' dBFS');
 if(e.word_probability!=null)parts.push('原文对应词概率 '+e.word_probability);
 if(e.baseline_scope&&a?.dimension==='P01')parts.push(e.baseline_scope);
 return parts.join(' · ')||'测量窗及完整声学证据随本条导出';
}
function audioReviewHtml(){
 const review=audioReviewCase(txActiveId);if(!review)return '<p class="caption">字幕已修改，自动声学复核的文本关联暂不显示。</p>';
 if(!review.source_segments)return `<p class="caption">${esc(review.reason||'音频未取得，未分析。')}</p>`;
 const negotiation=typeof prosodyNegotiationCase==='function'?prosodyNegotiationCase(txActiveId):null;
 const anns=(typeof displayedAudioAnnotations==='function'?displayedAudioAnnotations(review):[...review.annotations_a.map(a=>({...a,expert:'A'})),...review.annotations_b.map(a=>({...a,expert:'B'}))]).sort((a,b)=>a.start-b.start||a.expert.localeCompare(b.expert));
 const all=[...review.annotations_a,...review.annotations_b],byId=new Map(all.map(a=>[a.id,a]));
 const button=(start,end)=>`<button class="tx-audio-play" data-audio-start="${start}" data-audio-end="${end}">听 ${seconds(start)}–${seconds(end)}</button>`;
 const annotation=a=>`<article class="tx-audio-candidate${a.review_only?' tx-review-pending':''}" id="audio-card-${esc(a.id)}" data-annotation-id="${esc(a.id)}"><header><b>${esc(a.expert)} · ${esc(formatProsodyLabel(a))}</b>${button(a.start,a.end)}</header>${a.quote?`<blockquote>${esc(a.quote)}</blockquote>`:''}<button class="tx-link-transcript" data-locate-prosody="${esc(a.id)}">定位逐字稿</button><p>${esc(audioEvidenceText(a))}</p><small>${esc(a.comment||a.status)}</small></article>`;
 const diffs=review.differences.filter(x=>x.comparison==='同区域标签分歧');
 const diffHtml=negotiation?prosodyNegotiationHtml():diffs.length?`<section class="tx-audio-diffs"><h3>双专家 diff · ${diffs.length} 处标签分歧</h3>${diffs.map(d=>`<article class="tx-audio-candidate"><header><b>A：${esc(formatProsodyLabel({dimension:d.dimension,label:d.a_label}))} → B：${esc(formatProsodyLabel({dimension:d.dimension,label:d.b_label}))}</b>${button(d.start,d.end)}</header><p>A：${esc(audioEvidenceText(byId.get(d.a_id)))}</p><p>B：${esc(audioEvidenceText(byId.get(d.b_id)))}</p></article>`).join('')}</section>`:'';
 const dimensions=['P01','P02','P03','P04','P05'].map(dim=>{
  const label=rubric.find(r=>r.id===dim)?.name||dim,rows=anns.filter(a=>a.dimension===dim),observations=review.observations.filter(a=>a.dimension===dim);
  const textHints=dim==='P02'&&(review.text_only_filler_cues||[]).length?`<details class="tx-acoustic-observations"><summary>${review.text_only_filler_cues.length} 段字幕含填充词 · 需回听定位</summary>${review.text_only_filler_cues.map(h=>`<article class="tx-audio-candidate"><header><b>${esc(h.tokens.join(' / '))}</b>${button(h.start,h.end)}</header><p>${esc(h.quote)}</p><small>${esc(h.status)}</small></article>`).join('')}</details>`:'';
  const categoryCounts=negotiation?`${rows.filter(x=>!x.review_only).length} 个候选${rows.some(x=>x.review_only)?' · '+rows.filter(x=>x.review_only).length+' 处待确认':''}`:`A ${rows.filter(x=>x.expert==='A').length} / B ${rows.filter(x=>x.expert==='B').length} 个候选`;
  return `<section class="tx-audio-dimension"><h3>${esc(label)} <small>${categoryCounts}</small></h3>${rows.map(annotation).join('')}${textHints}${observations.length?`<details class="tx-acoustic-observations"><summary>${observations.length} 处声学观察 · 尚不能定标签</summary>${observations.map(a=>`<article class="tx-audio-candidate"><header><b>${esc(a.expert)} · ${esc(a.finding||'声学观察')}</b>${button(a.start,a.end)}</header><p>${esc(audioEvidenceText(a))}</p>${a.word_estimate?`<small>机器估计词：${esc(a.word_estimate.word)}，未经听辨/强制对齐</small>`:''}<small>${esc(a.comment||a.status||'需听辨确认')}</small></article>`).join('')}</details>`:''}${!rows.length?`<p class="caption">A：${esc(review.dimensions_a[dim]?.status||'未定')}<br>B：${esc(review.dimensions_b[dim]?.status||'未定')}</p>`:''}</section>`;
 }).join('');
 const legacy=(getNote(txActiveId).segmentAnnotations||[]).filter(isLegacyProsody);
 const legacyHtml=legacy.length?`<details class="tx-acoustic-observations"><summary>${legacy.length} 条旧口径记录 · 原样保留，不套用新标签</summary>${legacy.map(a=>`<article class="tx-audio-candidate"><header><b>${esc(formatProsodyLabel(a))}（旧口径）</b>${button(a.start,a.end)}</header><p>${esc(a.quote||'')}</p><small>${esc(a.comment||'')}</small></article>`).join('')}</details>`:'';
 const countCopy=negotiation?`协商后保留 ${anns.filter(a=>!a.review_only).length} 个候选 · ${anns.filter(a=>a.review_only).length} 处待确认。原始A/B及逐项讨论均保留，未把共同不确定写成确认。`:`同标签匹配 ${review.matches.length} 处 · 标签分歧 ${diffs.length} 处 · 单方定位 ${review.differences.length-diffs.length} 处。单方定位不能当作另一方否认。`;
 return `<section class="tx-audio-review"><header><h3>副语言逐字稿标注</h3><small>按修订量规重算的A/B声学候选，待回听确认</small></header><audio id="txReviewAudio" controls preload="none" src="${esc(review.audio_url)}"></audio><span role="status" id="txReviewAudioStatus"></span><p class="caption">${countCopy}</p>${diffHtml}${dimensions}${legacyHtml}</section>`;
}
