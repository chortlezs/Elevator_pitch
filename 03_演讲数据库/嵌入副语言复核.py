#!/usr/bin/env python3
"""在现有副语言栏中呈现双专家候选和diff，不改既有标注。"""
import json,re
from pathlib import Path
BASE=Path(__file__).resolve().parent;ROOT=BASE/'全库逐字稿/副语言复核';PAGE=BASE/'Pitch_Atlas_真实演讲视频库_v2.html'
def main():
 d=json.loads((ROOT/'双专家副语言复核.json').read_text())
 code=(BASE/'副语言复核展示.js').read_text();css=(BASE/'副语言复核展示.css').read_text();s=PAGE.read_text()
 block='/* paralanguage-review:start */\nconst paralanguageReview='+json.dumps(d,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')+';\n'+code+'\n/* paralanguage-review:end */\n'
 negotiation=ROOT/'双专家讨论/副语言协商结果.json'
 if negotiation.exists():
  discussion=json.loads(negotiation.read_text());discussion_code=(BASE/'副语言协商展示.js').read_text()
  # Full source evidence and both signed judgments stay in exports. Embed only
  # the display subset to avoid repeating each multi-setting trace many times.
  discussion={'schema':discussion['schema'],'source_sha256':discussion['source_sha256'],'method':discussion['method'],'statistics':discussion['statistics'],'videos':discussion['videos']}
  for item in discussion['videos'].values():
   for category in ['resolved','uncertain','unresolved']:
    item[category]=[{k:v for k,v in decision.items() if k not in ['a_final','b_final','evidence']} for decision in item[category]]
   for annotation in item['consensus_annotations']:
    annotation['evidence'].pop('discussion_evidence',None)
  block=block.replace('/* paralanguage-review:end */','const prosodyNegotiation='+json.dumps(discussion,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')+';\n'+discussion_code+'\n/* paralanguage-review:end */')
 s=re.sub(r'/\* paralanguage-review:start \*/[\s\S]*?/\* paralanguage-review:end \*/\n?','',s)
 anchor="saveRubric();\nq('view-research').addEventListener";assert s.count(anchor)==1
 s=s.replace(anchor,block+'\nsaveRubric();\n'+"q('view-research').addEventListener",1)
 s=re.sub(r'<style id="paralanguage-review-styles">[\s\S]*?</style>','',s)
 s=s.replace('</head>','<style id="paralanguage-review-styles">'+css+'</style></head>',1)
 old_content="activeChannel==='L'?renderLanguageText(seg,i):seg.words?.length?"
 new_content="activeChannel==='L'?renderLanguageText(seg,i):activeChannel==='P'?renderProsodyText(seg,i):seg.words?.length?"
 if old_content in s:s=s.replace(old_content,new_content,1)
 old_tail="${overlapping.length?`<span class=\"tx-mark\" title=\"已有 ${overlapping.length} 条标注\">${overlapping.length}</span>`:''}</div>`"
 new_tail="${overlapping.length?`<span class=\"tx-mark\" title=\"已有 ${overlapping.length} 条标注\">${overlapping.length}</span>`:''}${activeChannel==='P'?prosodyCueBadges(seg,i):''}</div>`"
 if old_tail in s:s=s.replace(old_tail,new_tail,1)
 s=s.replace("${esc(a.label)}${a.legacyLabel?","${esc(activeChannel==='P'?formatProsodyLabel(a):a.label)}${a.legacyLabel?",1)
 # Display compatible old stop/stress names as current labels without rewriting storage.
 rowold="const rows=all.filter(a=>a.dimension[0]===activeChannel).sort((a,b)=>a.start-b.start);"
 rownew="const rows=all.filter(a=>a.dimension[0]===activeChannel&&(activeChannel!=='P'||!isLegacyProsody(a))).map(a=>activeChannel==='P'?{...a,label:currentProsodyLabel(a)}:a).sort((a,b)=>a.start-b.start);"
 if rowold in s:s=s.replace(rowold,rownew,1)
 s=re.sub(r" const rows=all\.filter\(a=>a\.dimension\[0\]===activeChannel\)\.map\(a=>activeChannel==='P'\?\{\.\.\.a,label:currentProsodyLabel\(a\),legacyLabel:isLegacyProsody\(a\)\?a\.label:null\}:a\)\.sort\(\(a,b\)=>a\.start-b\.start\);",' '+rownew,s,count=1)
 s=s.replace('<header><b>${esc(a.label)}</b><button data-focus-seg=', '<header><b>${esc(a.label)}${a.legacyLabel?\'（旧口径）\':\'\'}</b><button data-focus-seg=',1)
 suffix="\n if(activeChannel==='P')list.insertAdjacentHTML('beforeend',audioReviewHtml());\n"
 marker=" if(activeChannel==='L'){const reviewHtml=expertReviewHtml();if(reviewHtml){if(reviewHtml.diff)list.insertAdjacentHTML('afterbegin',reviewHtml.diff);if(reviewHtml.other)list.insertAdjacentHTML('beforeend',reviewHtml.other)}}"
 if suffix not in s:assert marker in s;s=s.replace(marker,marker+suffix,1)
 badge="\n const audioCase=audioReviewCase(txActiveId);if(audioCase?.source_segments){const tab=q('evidenceTabs').querySelector('[data-channel=\"P\"] small');if(tab)tab.textContent=all.filter(a=>a.dimension[0]==='P').length+' 标注 · '+(audioCase.annotations_a.length+audioCase.annotations_b.length)+' 候选'}\n"
 if 'const audioCase=audioReviewCase(txActiveId)' not in s:s=s.replace(suffix,suffix+badge,1)
 handler=""" const play=e.target.closest('[data-audio-start]');if(play){playProsodyWindow(+play.dataset.audioStart,+play.dataset.audioEnd);return}\n const prosody=e.target.closest('[data-prosody-ids]');if(prosody){focusProsodyCandidates(JSON.parse(prosody.dataset.prosodyIds));return}\n const locate=e.target.closest('[data-locate-prosody]');if(locate){focusProsodyCandidates([locate.dataset.locateProsody],false);const item=linkedProsodyAnnotations().find(a=>a.id===locate.dataset.locateProsody);if(item){const line=q('txSegments').querySelector('[data-segment="'+item.firstSegment+'"]');line?.scrollIntoView({block:'center',behavior:'smooth'})}return}\n"""
 needle="q('modalContent').addEventListener('click',e=>{\n"
 s=re.sub(r" const play=e\.target\.closest\('\[data-audio-start\]'\);[^\n]*\n",'',s)
 s=re.sub(r" const prosody=e\.target\.closest\('\[data-prosody-ids\]'\);[^\n]*\n",'',s)
 s=re.sub(r" const locate=e\.target\.closest\('\[data-locate-prosody\]'\);[^\n]*\n",'',s)
 s=s.replace(needle,needle+handler,1)
 keyboard="\n/* prosody-keyboard:start */\nq('modalContent').addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&e.target.matches('.tx-pause-pin')){e.preventDefault();focusProsodyCandidates(JSON.parse(e.target.dataset.prosodyIds))}});\n/* prosody-keyboard:end */\n"
 s=re.sub(r'/\* prosody-keyboard:start \*/[\s\S]*?/\* prosody-keyboard:end \*/\n?','',s)
 insert="q('modalContent').addEventListener('mouseup'"
 if insert in s:s=s.replace(insert,keyboard+insert,1)
 PAGE.write_text(s,encoding='utf-8');print('副语言双专家候选、diff和回听已嵌入原页面。')
 if (BASE/'分歧裁决工作台.js').exists():
  from 嵌入分歧裁决工作台 import main as embed_decision_queue
  embed_decision_queue()
if __name__=='__main__':main()
