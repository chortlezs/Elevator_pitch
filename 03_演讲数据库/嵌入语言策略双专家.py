#!/usr/bin/env python3
"""在现有单HTML中加入两组描述性语言策略及独立双AI证据，不覆盖旧标注。"""
import json,re
from pathlib import Path
BASE=Path(__file__).resolve().parent
ROOT=BASE/'全库逐字稿/语言策略双专家'
PAGE=BASE/'Pitch_Atlas_真实演讲视频库_v2.html'
def compact(obj):return json.dumps(obj,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
RENDER=r'''function renderRubric(){
 const groups=['语言表达','副语言','非语言表达'];
 q('rubricGroups').innerHTML=groups.map(group=>{
  const rows=rubric.filter(r=>(r.id.startsWith('P')?'副语言':r.group)===group);let current='';
  const contents=rows.map(r=>{
   let divider='';if(r.subGroup&&r.subGroup!==current){current=r.subGroup;divider=`<div class="rubric-subhead">${esc(current)}</div>`;}
   const n=notes[rubricSelected]||{},scores=n.rubricScores||{},selected=(n.rubricTags||{})[r.id]||[],proof=(n.rubricEvidence||{})[r.id]||'';
   const evidence=`<label class="tag-label evidence-label" for="evidence-${r.id}">视频时间戳 / 观察证据</label><input id="evidence-${r.id}" class="rubric-proof" type="text" placeholder="例：00:35　举例解释研究意义" value="${esc(proof)}" data-proof="${r.id}" ${!rubricSelected?'disabled':''}>`;
   const evaluation=r.descriptiveOnly?`<div class="rubric-right"><p class="rubric-observe">描述性标注，不设分数。</p>${evidence}</div>`:`<div class="rubric-right"><div class="tag-label">评价这一维度</div><div class="rating-row">${[0,1,2,3,'NA'].map(k=>`<button type="button" class="rating-btn ${String(scores[r.id])===String(k)?'selected':''}" data-score-dim="${r.id}" data-score="${k}" ${!rubricSelected?'disabled':''}>${k==='NA'?'—':k}</button>`).join('')}</div><details class="rubric-anchor"><summary>各分值判断依据</summary><div>${r.criteria.map((c,i)=>`<p><b>${i}分</b> ${esc(c)}</p>`).join('')}<p><b>—</b> 不适用或视频证据不足</p></div></details>${evidence}</div>`;
   const expert= r.descriptiveOnly&&rubricSelected&&languageStrategyCase(rubricSelected)?`<div class="ls-rubric-summary"><p><b>专家 A</b> ${esc(strategySummaryText(languageStrategyCase(rubricSelected),r.id,'a'))}</p><p><b>专家 B</b> ${esc(strategySummaryText(languageStrategyCase(rubricSelected),r.id,'b'))}</p><button type="button" class="rubric-chip" data-strategy-open="${esc(rubricSelected)}">查看原文标注</button></div>`:'';
   return `${divider}<article class="rubric-item" data-rubric="${esc(r.id)}"><div class="rubric-item-head"><span class="rubric-index">${esc(r.id)}</span><h4>${esc(r.name)}</h4><span class="rubric-source">${esc(r.source)}</span></div><dl class="rub-def">${r.labels.map(l=>`<dt>${esc(l)}</dt><dd>${esc(definitions[r.id][l])}</dd>`).join('')}</dl>${expert}<details><summary>${r.descriptiveOnly?'记录标签与证据':'记录标签与评分'}</summary><div class="rubric-body"><div class="rubric-left"><div class="tag-label">可观察子标签</div><div class="rubric-tags">${r.labels.map(l=>`<button type="button" class="rubric-chip ${selected.includes(l)?'chosen':''}" data-dim="${r.id}" data-label="${esc(l)}" title="点击记录这个标签" ${!rubricSelected?'disabled':''}>${esc(l)}</button>`).join('')}</div><p class="rubric-observe">${esc(r.observe)}</p></div>${evaluation}</div></details></article>`;
  });
  return `<section class="rubric-group"><div class="group-head"><h3>${group}</h3><span>${group==='语言表达'?'结构 · 理解策略 · 参与策略':group==='副语言'?'声音与节奏':'可见身体行为'}</span></div><div class="rubric-list">${contents.join('')}</div></section>`;
 }).join('');
 q('rubricProgress').textContent=rubricSelected?`${rubric.filter(r=>!r.descriptiveOnly&&Object.hasOwn((notes[rubricSelected]||{}).rubricScores||{},r.id)).length} / ${rubric.filter(r=>!r.descriptiveOnly).length} 个评分维度已记录 · 另有 2 个策略维度`:'未选择';
}
'''
def main():
 text=PAGE.read_text();rule=json.loads((ROOT/'语言策略编码规则.json').read_text())
 payload=json.loads((ROOT/'双专家语言策略标注.json').read_text())
 match=re.search(r'(<script id="rubric-data"[^>]*>)(.*?)(</script>)',text,re.S);assert match
 rubric=[r for r in json.loads(match[2]) if r['id'] not in ['LCOMP','LENG']]
 for index,d in enumerate(rule['dimensions'],1):
  rubric.insert(index,{'id':d['id'],'group':'语言表达','subGroup':d['subtitle'],'name':d['name'],'labels':list(d['labels']),
    'observe':'按原文功能定位，允许同句多标；记录解释对象及依据，出现不代表效果。' if d['id']=='LCOMP' else '按听众指向判读；团队 we 不算观众指称，指称与指令可并存。',
    'criteria':[],'descriptiveOnly':True,'source':d['source']})
 text=text[:match.start()]+match[1]+compact(rubric)+match[3]+text[match.end():]
 text=re.sub(r'/\* language-strategy-definitions:start \*/[\s\S]*?/\* language-strategy-definitions:end \*/\n?','',text)
 definitions={d['id']:d['labels'] for d in rule['dimensions']}
 block='/* language-strategy-definitions:start */\nObject.assign(definitions,'+compact(definitions)+');\n/* language-strategy-definitions:end */\n'
 anchor="const storageKey='pitch-atlas-20261123-notes-v1'";assert text.count(anchor)==1
 text=text.replace(anchor,block+anchor,1)
 start=text.index('function renderRubric(){');end=text.index("for(const b of document.querySelectorAll('.tab'))",start)
 text=text[:start]+RENDER+text[end:]
 text=re.sub(r'\n*/\* language-strategies:start \*/[\s\S]*?/\* language-strategies:end \*/\n*','\n',text)
 js=(BASE/'语言策略双专家展示.js').read_text()
 block='/* language-strategies:start */\nconst languageStrategies='+compact(payload)+';\n'+js+'\ninitializeLanguageStrategies();\n/* language-strategies:end */\n'
 anchor="saveRubric();\nq('view-research').addEventListener";assert text.count(anchor)==1
 text=text.replace(anchor,block+'\n'+anchor,1)
 text=re.sub(r'<style id="language-strategies-styles">[\s\S]*?</style>','',text)
 text=text.replace('</head>','<style id="language-strategies-styles">'+(BASE/'语言策略双专家展示.css').read_text()+'</style></head>',1)
 if '<option value="strategies">' not in text:text=text.replace('<option value="prosody">副语言</option>','<option value="prosody">副语言</option><option value="strategies">理解 / 参与策略</option>',1)
 if '<option value="LCOMP">' not in text:text=text.replace('<option value="LMIT">语言结构</option>','<option value="LMIT">语言结构</option><option value="LCOMP">理解策略</option><option value="LENG">参与策略</option>',1)
 text=text.replace('语言表达与非语言表达分别评价。子标签记录可观察行为；评分判断使用是否恰当。语言结构使用 MIT Communication Lab 原文五阶段，非语言行为沿用此前分类。','语言包含结构、理解策略与参与策略。策略按原文定位，不设分数；原有语言结构、副语言及非语言评价保留。')
 text=text.replace('选择候选视频后，标记子标签并为各维度评分。结果保存在本浏览器，支持 CSV 导出。','选择视频，记录标签与证据；策略维度可查看双专家原文标注。结果保存在本浏览器，支持 CSV 导出。')
 text=text.replace('评分：<b>0</b>','适用于原有评分维度：<b>0</b>',1)
 # The original queue handles all dimensions; strategy candidates use A/B decisions.
 text=text.replace("x.domain==='language'?'语言':rubric.find(r=>r.id===x.dimension)?.name||x.dimension","x.domain==='language'?'语言结构':rubric.find(r=>r.id===x.dimension)?.name||x.dimension")
 text=text.replace("// Language has a single dimension; expose its labels without a redundant selection.","// A single available dimension may be selected automatically.")
 # Source navigation should not open the annotation editor as a side effect.
 guard=" if(e.target.closest('[data-ls-ids],[data-ls-focus]'))return;\n"
 click="q('modalContent').addEventListener('click',e=>{\n"
 text=text.replace(click+guard,click)
 text=text.replace(click,click+guard)
 oldmouseup="q('modalContent').addEventListener('mouseup',e=>{if(e.target.closest('.tx-segments')){setTimeout(()=>txSelectionFromDom(),0)}});"
 newmouseup="q('modalContent').addEventListener('mouseup',e=>{if(e.target.closest('.tx-segments')&&!window.getSelection()?.isCollapsed&&window.getSelection()?.toString().trim()){setTimeout(()=>txSelectionFromDom(),0)}});"
 text=text.replace(oldmouseup,newmouseup,1)
 # Include the new evidence in the existing per-video JSON export.
 text=text.replace("expertReview:expertCase(txActiveId)};downloadBlob", "expertReview:expertCase(txActiveId),languageStrategies:languageStrategyCase(txActiveId)};downloadBlob",1)

 if '<option value="history">' not in text:text=text.replace('<option value="all">全部</option>','<option value="history">上轮策略记录</option><option value="all">全部</option>',1)
 PAGE.write_text(text)
 print('已加入理解策略、参与策略rubric及双专家逐字稿展示，原标注不覆盖。')
 if (BASE/'全库逐字稿/视频级元数据/双专家视频级元数据.json').exists():
  from 嵌入视频级元数据 import main as embed_metadata
  embed_metadata()
if __name__=='__main__':main()
