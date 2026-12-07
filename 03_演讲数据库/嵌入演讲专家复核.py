#!/usr/bin/env python3
"""局部更新同一HTML：五阶段初标、独立AI专家diff、紫色未标作用说明。"""
import json,re
from pathlib import Path

BASE=Path(__file__).resolve().parent
ROOT=BASE/'全库逐字稿'
PAGE=BASE/'Pitch_Atlas_真实演讲视频库_v2.html'

def replace_function(text,name,next_name,new):
 pattern=r'function '+re.escape(name)+r'\([\s\S]*?(?=function '+re.escape(next_name)+r'\()'
 result,count=re.subn(pattern,lambda _:new+'\n',text,count=1)
 if count!=1:raise ValueError('无法定位函数 '+name)
 return result

def main():
 payload=json.loads((ROOT/'演讲专家复核.json').read_text(encoding='utf-8-sig'))
 code=(BASE/'专家复核展示.js').read_text(encoding='utf-8-sig')
 css=(BASE/'专家复核展示.css').read_text(encoding='utf-8-sig')
 block='/* speech-expert-review:start */\nconst speechExpertReview='+json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')+';\n'+code+'\n/* speech-expert-review:end */\n'
 text=PAGE.read_text(encoding='utf-8-sig')
 text=re.sub(r'/\* speech-expert-review:start \*/[\s\S]*?/\* speech-expert-review:end \*/\n?','',text)
 anchor="saveRubric();\nq('view-research').addEventListener"
 if text.count(anchor)!=1:raise ValueError('找不到专家复核数据插入位置')
 text=text.replace(anchor,block+'\nsaveRubric();\n'+"q('view-research').addEventListener",1)
 text=re.sub(r'<style id="speech-expert-review-styles">[\s\S]*?</style>','',text)
 text=text.replace('</head>','<style id="speech-expert-review-styles">'+css+'</style></head>',1)
 segments=r'''function renderTxSegments(){if(!txActiveId)return;const tr=getTranscript(txRow(txActiveId));if(!q('txSegments')||!tr?.segments.length)return;
 const selectedA=(getNote(txActiveId).segmentAnnotations||[]).filter(a=>a.dimension[0]===activeChannel);
 q('txSegments').innerHTML=tr.segments.map((seg,i)=>{
  const shot=activeChannel==='N'?(shotMap[txActiveId]||[]).filter(z=>z.end>seg.start&&z.start<seg.end):[];
  const overlapping=selectedA.filter(a=>a.startOffset!=null?i>=a.firstSegment&&i<=a.lastSegment:a.start<seg.end&&a.end>seg.start),colored=overlapping.length?' annotated':'';
  const content=activeChannel==='L'?renderLanguageText(seg,i):seg.words?.length?seg.words.map((w,j)=>`<span class="tx-word" data-word="${i}:${j}" title="${timeFmt(w.start)}–${timeFmt(w.end)}">${esc(w.word)}</span>`).join(''):esc(seg.text);
  return `<div class="tx-line${colored}" data-segment="${i}"><button class="tx-time" type="button" data-seek="${seg.start}" title="点击跳转到该时间点">${timeFmt(seg.start)}</button><div class="tx-text" data-contents="${i}">${content}${shot.length?`<small class="shot-tag" contenteditable="false">${[...new Set(shot.map(z=>esc(z.label)))].join(" → ")}</small>`:""}</div>${overlapping.length?`<span class="tx-mark" title="已有 ${overlapping.length} 条标注">${overlapping.length}</span>`:''}</div>`
 }).join('');
}'''
 annotations=r'''function renderTxAnnotations(){
 const list=q('txAnnotationList');if(!list)return;
 const all=getNote(txActiveId).segmentAnnotations||[];
 const tabs=q('evidenceTabs');tabs.innerHTML=[['L','语言'],['P','副语言'],['N','非语言']].map(([k,v])=>`<button role="tab" type="button" aria-selected="${k===activeChannel}" data-channel="${k}">${v} <small>${all.filter(a=>a.dimension[0]===k).length}</small></button>`).join('');
 const rows=all.filter(a=>a.dimension[0]===activeChannel).sort((a,b)=>a.start-b.start);
 const soundCheck=a=>(reviewMap[txActiveId]?.previous_checks||[]).find(c=>Math.abs(c.start-a.start)<0.02&&c.label===a.label)?.result||"";
 const status=a=>soundCheck(a).includes("存疑")?"复测存疑":a.label==='无法判定'?'观察受限':a.dimension[0]==='P'||(a.comment||'').includes('候选')?'待复听 / 复核':'片段观察';
 list.innerHTML=rows.map(a=>{const e=proofMap[a.id],d=rubric.find(r=>r.id===a.dimension);
 return `<article class="tx-ann" data-ann-id="${esc(a.id)}"><header><b>${esc(a.label)}</b><button data-focus-seg="${a.firstSegment}">定位字幕</button><button data-tx-seek="${a.start}" title="回看视频">${formatSpan(a.start,a.end)} ↗</button></header>${activeChannel==='L'?'':`<p class="caption">${esc(d?.name||a.dimension)} · ${status(a)}</p>`}${a.quote?`<blockquote>${esc(a.quote)}</blockquote>`:''}<p>${esc((a.comment||'').replace(/^语言试标 · /,''))}</p>${e?.frames?.length?`<div class="proof-frames">${pictures(e.frames)}</div>`:''}${activeChannel==='P'&&e?soundProof(e,a):''}${soundCheck(a)?`<p><strong>复测</strong>　${esc(soundCheck(a))}</p>`:''}<div class="tx-ann-actions"><button data-tx-delete="${esc(a.id)}">删除标注</button></div></article>`}).join('')||'<p class="caption">本类尚无片段标注。</p>';
 const shots=shotMap[txActiveId]||[];
 if(activeChannel==='N'&&shots.length)list.insertAdjacentHTML('beforeend',`<details class="shot-list"><summary>全片画面归属 · ${shots.length} 段</summary>${shots.map(z=>`<section><button data-tx-seek="${z.start}">${formatSpan(z.start,z.end)} ↗</button><b>${esc(z.label)}</b><p>${esc(z.note)}</p>${z.frame?pictures([z.frame]):''}</section>`).join('')}</details>`);
 if(activeChannel==='L'){const reviewHtml=expertReviewHtml();if(reviewHtml){if(reviewHtml.diff)list.insertAdjacentHTML('afterbegin',reviewHtml.diff);if(reviewHtml.other)list.insertAdjacentHTML('beforeend',reviewHtml.other)}}
}
'''
 text=text.replace("audioReview:reviewMap[txActiveId]||null","audioReview:reviewMap[txActiveId]||null,expertReview:expertCase(txActiveId)",1) if 'expertReview:expertCase(txActiveId)' not in text else text
 text=replace_function(text,'renderTxSegments','setTxSelection',segments)
 # Next item after renderTxAnnotations is the event handler, not a named function.
 start=text.index('function renderTxAnnotations(){')
 end=text.index("q('modalContent').addEventListener('click',e=>{",start)
 text=text[:start]+annotations+text[end:]
 # Clicking purple text focuses the matching explanation without replacing source text.
 needle="q('modalContent').addEventListener('click',e=>{\n"
 handler=" const explanation=e.target.closest('[data-expert-explanation]');if(explanation){const target=document.getElementById(explanation.dataset.expertExplanation);if(target){target.scrollIntoView({block:'center',behavior:'smooth'});target.animate([{background:'#e7d5f2'},{background:'#faf7fc'}],1200)}}\n"
 # Idempotent: do not accumulate click handlers if the page is rebuilt.
 if 'const explanation=e.target.closest' not in text:text=text.replace(needle,needle+handler,1)
 for forbidden in ['原文短语 · 句段时间','<summary>原句与判据</summary>','<summary>字幕核对记录</summary>']:
  if forbidden in text:raise ValueError('仍有待删除UI '+forbidden)
 PAGE.write_text(text,encoding='utf-8')
 if (ROOT/'副语言复核/双专家副语言复核.json').exists():
  from 嵌入副语言复核 import main as embed_audio_review
  embed_audio_review()
 print('已同步专家diff、紫色未标解释与三处UI清理，原标注和训练室不变。')

if __name__=='__main__':main()
