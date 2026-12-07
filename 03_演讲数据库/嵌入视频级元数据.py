#!/usr/bin/env python3
"""为现有单页数据库加入视频级元数据Tab，保留两位专家证据和独立裁决。"""
import json,re
from pathlib import Path
BASE=Path(__file__).resolve().parent
PAGE=BASE/'Pitch_Atlas_真实演讲视频库_v2.html'
ROOT=BASE/'全库逐字稿/视频级元数据'
RENDER_DATA=r'''function renderData(){let rows=data.filter(r=>!state.search||[r['编号'],r['作品'],r['讲者或团队'],r['来源机构或账号'],r['场景']].join(' ').toLowerCase().includes(state.search));
rows.sort((a,b)=>a['编号'].localeCompare(b['编号']));const max=Math.max(1,Math.ceil(rows.length/25));state.page=Math.min(state.page,max);q('counts').textContent=rows.length+' / '+data.length+' 条演讲';
const part=rows.slice((state.page-1)*25,state.page*25);
q('videoBody').innerHTML=part.length?part.map(r=>{const tr=getTranscript(r),id=r['编号'];return `<tr><td class="mono">${esc(id)}</td><td><span class="tag ${sceneBadge(r['场景'])}">${esc(r['场景'])}</span></td><td><a class="work-title video-title-link" href="${esc(r['观看入口'])}" target="_blank" rel="noopener noreferrer" title="观看原视频">${esc(r['作品'])}</a><div class="work-sub">${esc(r['讲者或团队']||'')}</div>${videoContentSummary(id)?`<div class="video-content-summary" data-video-summary="${esc(id)}">${esc(videoContentSummary(id))}</div>`:''}</td><td>${metadataListCell(id,['audience_type','audience_size'])}</td><td>${metadataListCell(id,['context','duration','format'])}</td><td><button type="button" class="transcript-btn" data-transcript="${esc(id)}">${tr?'逐字稿 · 标注':'逐字稿 · 待获取'}</button></td></tr>`}).join(''):'<tr><td colspan="6" class="no-results">未找到符合条件的视频</td></tr>';
q('pager').innerHTML= max>1?`<button ${state.page===1?'disabled':''} data-page="${state.page-1}">上一页</button>`+Array.from({length:max},(_,i)=>`<button class="${i+1===state.page?'current':''}" data-page="${i+1}">${i+1}</button>`).join('')+`<button ${state.page===max?'disabled':''} data-page="${state.page+1}">下一页</button>`:'';
}
'''
def main():
 text=PAGE.read_text();payload=json.loads((ROOT/'双专家视频级元数据.json').read_text())
 text=re.sub(r'<!-- video-metadata-panel:start -->[\s\S]*?<!-- video-metadata-panel:end -->\n?','',text)
 text=re.sub(r'<button\b[^>]*data-tab="metadata"[^>]*>[\s\S]*?</button>','',text)
 # Replace only the database list columns; original source fields remain in data/export.
 table=re.search(r'(<div class="table-wrap"><table class="table"><thead><tr>)[\s\S]*?(</tr></thead><tbody id="videoBody">)',text);assert table
 text=text[:table.start()]+table[1]+'<th>编号</th><th>场景</th><th>作品 / 演讲者</th><th>受众</th><th>情境</th><th>逐字稿</th>'+table[2]+text[table.end():]
 start=text.index('function renderData(){');end=text.index('function renderGuides()',start)
 text=text[:start]+RENDER_DATA+text[end:]
 text=re.sub(r'<style id="video-metadata-styles">[\s\S]*?</style>','',text)
 text=text.replace('</head>','<style id="video-metadata-styles">'+(BASE/'视频级元数据展示.css').read_text()+'</style></head>',1)
 text=re.sub(r'\n*/\* video-metadata:start \*/[\s\S]*?/\* video-metadata:end \*/\n*','\n',text)
 block='/* video-metadata:start */\nconst videoMetadata='+json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')+';\n'+(BASE/'视频级元数据展示.js').read_text()+'\ninitializeVideoMetadata();\n/* video-metadata:end */\n'
 anchor="saveRubric();\nq('view-research').addEventListener";assert text.count(anchor)==1
 text=text.replace(anchor,block+'\n'+anchor,1)
 PAGE.write_text(text);print('视频级元数据已移至单条视频标注窗口，与语言/副语言/非语言平级。')
 if (BASE/'嵌入标注文件保存.py').exists():
  from 嵌入标注文件保存 import main as embed_annotation_persistence
  embed_annotation_persistence()
if __name__=='__main__':main()
