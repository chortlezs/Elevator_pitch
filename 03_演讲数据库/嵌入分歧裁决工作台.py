#!/usr/bin/env python3
"""保留单页数据库，移除导入入口并加入语言/副语言逐项裁决汇总。"""
import json,re
from pathlib import Path
BASE=Path(__file__).resolve().parent;PAGE=BASE/'Pitch_Atlas_真实演讲视频库_v2.html'

PANEL='''<section id="disagreementPanel" class="dr-panel" hidden aria-label="分歧汇总与逐项结论">
<header class="dr-head"><div><h2>分歧汇总</h2><p id="disagreementProgress"></p></div><button type="button" id="exportDisagreementDecisions">导出裁决记录</button></header>
<div class="dr-quick-status" aria-label="裁决状态"><button type="button" id="showPendingDecisions" aria-pressed="true">待裁决</button><button type="button" id="showSavedDecisions" aria-pressed="false">已裁决</button></div><div class="dr-filters"><select id="disagreementDomain" aria-label="分歧类别"><option value="">全部类别</option><option value="language">语言</option><option value="prosody">副语言</option></select><select id="disagreementDimension" aria-label="分歧维度"><option value="">全部维度</option><option value="LMIT">语言结构</option><option value="P01">语速</option><option value="P02">停顿</option><option value="P03">重音</option><option value="P04">语调</option><option value="P05">音量</option></select><select id="disagreementStatus" aria-label="裁决状态"><option value="pending">待裁决</option><option value="decided">已裁决</option><option value="expert">双方一致</option><option value="history">上轮策略记录</option><option value="all">全部</option></select><input id="disagreementSearch" type="search" placeholder="搜索编号、作品或原句…" aria-label="搜索分歧"></div>
<div class="dr-layout"><section class="dr-list" aria-label="分歧项目列表"><header><span>选择一项查看原文与意见</span><span id="disagreementListCount"></span></header><div class="dr-table-scroll"><table><thead><tr><th>演讲</th><th>维度</th><th>位置</th><th>分歧</th><th>状态</th></tr></thead><tbody id="disagreementRows"></tbody></table></div></section><section class="dr-detail" id="disagreementDetail" aria-label="当前分歧详情与结论"></section></div></section>'''

def main():
 text=PAGE.read_text(encoding='utf-8-sig')
 for action in ['import','video']:
  text=re.sub(r'<button\b[^>]*data-tx-action="'+action+r'"[^>]*>[\s\S]*?</button>','',text)
 text=re.sub(r'<button\b[^>]*id="importPackBtn"[^>]*>[\s\S]*?</button>','',text)
 text=text.replace("q('importPackBtn').onclick=()=>q('importPackInput').click();",'')
 # Keep the non-visible parsers for import compatibility; no on-screen import buttons.
 for id in ['txSubtitleFile','txMediaFile']:
  text=re.sub(r'<input\b[^>]*id="'+id+r'"[^>]*>','',text)
 text=text.replace("const action=e.target.closest('[data-tx-action]')?.dataset.txAction;if(action==='import')q('txSubtitleFile')?.click();if(action==='video')q('txMediaFile')?.click();",
                   "const action=e.target.closest('[data-tx-action]')?.dataset.txAction;")
 # Existing data and user records remain; only the empty-state instructions change.
 text=text.replace('可用字幕批量获取程序取得字幕后，一次导入整个字幕库；也可以导入本视频的 .srt / .vtt / .json 文件。','当前显示已整理的字幕资料。')
 text=re.sub(r'/\* disagreement-review:start \*/[\s\S]*?/\* disagreement-review:end \*/\n?','',text)
 code=(BASE/'分歧裁决工作台.js').read_text();block='/* disagreement-review:start */\n'+code+'\n/* disagreement-review:end */\n'
 anchor="saveRubric();\nq('view-research').addEventListener";assert text.count(anchor)==1
 text=text.replace(anchor,block+'\nsaveRubric();\n'+"q('view-research').addEventListener",1)
 text=re.sub(r'<!-- disagreement-panel:start -->[\s\S]*?<!-- disagreement-panel:end -->','',text)
 section='<section id="view-data" class="view active">';assert text.count(section)==1
 text=text.replace(section,section+'\n<!-- disagreement-panel:start -->'+PANEL+'<!-- disagreement-panel:end -->',1)
 # Move the panel after the normal filters, before the existing table.
 a=text.index('<!-- disagreement-panel:start -->');z=text.index('<!-- disagreement-panel:end -->',a)+len('<!-- disagreement-panel:end -->')
 panel=text[a:z];text=text[:a]+text[z:]
 tools=text.index('<div class="tools">',text.index(section));tools_end=text.index('</div>',tools)+6
 text=text[:tools_end]+panel+text[tools_end:]
 if 'id="openDisagreements"' not in text:
  needle='<span class="tiny-count" id="counts">';assert needle in text
  text=text.replace(needle,'<button type="button" id="openDisagreements" aria-expanded="false" aria-controls="disagreementPanel">分歧汇总</button>'+needle,1)
 text=re.sub(r'<style id="disagreement-review-styles">[\s\S]*?</style>','',text)
 css=(BASE/'分歧裁决工作台.css').read_text();text=text.replace('</head>','<style id="disagreement-review-styles">'+css+'</style></head>',1)
 old="renderGuides();renderRubric();renderData();"
 if old+'initDisagreementReview();' not in text:text=text.replace(old,old+'initDisagreementReview();',1)
 text=text.replace("function closeTx(){q('overlay').classList.remove('open');", "function closeTx(){q('modalContent').querySelectorAll('audio,video').forEach(player=>player.pause());q('overlay').classList.remove('open');",1) if "function closeTx(){q('modalContent').querySelectorAll" not in text else text
 # Add durable data attributes for queue-to-case navigation.
 text=text.replace('<article class="tx-expert-change"><header>', '<article class="tx-expert-change" data-review-language-diff="${esc(c.id)}"><header>',1)
 text=text.replace('<article class="tx-audio-candidate"><header><b>${esc(rubric.find(r=>r.id===d.dimension)', '<article class="tx-audio-candidate" data-review-prosody-diff="${esc(d.dispute_id)}"><header><b>${esc(rubric.find(r=>r.id===d.dimension)',1)
 PAGE.write_text(text,encoding='utf-8');print('已删除导入入口，加入分歧汇总与独立裁决记录；未覆盖原标注。')
 if (BASE/'全库逐字稿/语言策略双专家/双专家语言策略标注.json').exists():
  from 嵌入语言策略双专家 import main as embed_language_strategies
  embed_language_strategies()

if __name__=='__main__':main()
