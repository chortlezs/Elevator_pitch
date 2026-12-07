#!/usr/bin/env python3
"""把MIT语言AI初标加入同一个案例页面；不覆写已有语言标注与编辑字幕。"""
import json,re
from pathlib import Path

BASE=Path(__file__).resolve().parent
ROOT=BASE/'全库逐字稿'
PAGE=BASE/'Pitch_Atlas_真实演讲视频库_v2.html'

def main():
 annotations=json.loads((ROOT/'新增102条语言初标.json').read_text(encoding='utf-8-sig'))
 stats=json.loads((ROOT/'语言初标统计.json').read_text(encoding='utf-8-sig'))
 payload={'schema':'pitch-language-annotations-v1','version':'20261207-1','dimension':'LMIT',
          'review_status':'AI首轮功能标注，待人工复核；不含质量评分','method':stats['method'],
          'videos':{id:{'annotations':items} for id,items in annotations.items()}}
 (ROOT/'语言初标导入包.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
 code=r'''
/* language-ai-annotations:start */
function importLanguageAnnotations(pack){
 if(pack?.schema!=='pitch-language-annotations-v1'||!pack.videos||typeof pack.videos!=='object')throw Error('不是有效的语言标注包');
 const counts={added:0,existing:0,mismatch:0,unknown:0,protected:0};
 const labels=new Set(['Intro','Hook','Line','Sinker','Ask']);
 for(const [id,entry] of Object.entries(pack.videos)){
  if(!txRow(id)){counts.unknown++;continue}
  const current=getNote(id),segs=current.transcriptSegments||[],existing=current.segmentAnnotations||[];
  // Once reviewed, deleted, or edited in this browser, do not restore generated notes on reload.
  if(current.languageAiBatchVersion===pack.version){counts.existing++;continue}
  if(existing.some(a=>a.dimension==='LMIT'&&!String(a.id||'').startsWith('ai-lmit-20261207-'))){counts.protected++;continue}
  const valid=[];
  for(const a of entry.annotations||[]){
   if(a.video_id!==id||a.dimension!=='LMIT'||!labels.has(a.label)||!Number.isInteger(a.firstSegment)||!Number.isInteger(a.lastSegment)||a.firstSegment<0||a.lastSegment<a.firstSegment||a.lastSegment>=segs.length){counts.mismatch++;continue}
   const source=segs.slice(a.firstSegment,a.lastSegment+1);
   const quote=source.map((s,j)=>String(s.text).slice(j===0?a.startOffset:0,j===source.length-1?a.endOffset:undefined)).join(' ');
   const start=Number(source[0].start),end=Math.max(...source.map(s=>Number(s.end)));
   if(quote!==a.quote||Math.abs(start-a.start)>.0001||Math.abs(end-a.end)>.0001){counts.mismatch++;continue}
   if(!existing.some(x=>x.id===a.id))valid.push(a);
  }
  if(!valid.length)continue;
  current.segmentAnnotations=[...existing,...valid];current.languageAiBatchVersion=pack.version;
  current.languageAiBatchStatus='AI初标，待人工复核';notes[id]=current;counts.added+=valid.length;
 }
 saveRubric();return counts;
}
importLanguageAnnotations(__PAYLOAD__);
/* language-ai-annotations:end */
'''.replace('__PAYLOAD__',json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c'))
 text=PAGE.read_text(encoding='utf-8-sig')
 text=re.sub(r'/\* language-ai-annotations:start \*/[\s\S]*?/\* language-ai-annotations:end \*/\n?','',text)
 anchor="saveRubric();\nq('view-research').addEventListener"
 assert text.count(anchor)==1
 text=text.replace(anchor,code+'\nsaveRubric();\n'+"q('view-research').addEventListener",1)
 old="const pack=JSON.parse(await file.text()),counts=txImportPackObject(pack);alert(`字幕库已导入：新增 ${counts.added} 条；已存在或无字幕 ${counts.skipped} 条；未匹配 ${counts.unknown} 条。`);"
 new="const pack=JSON.parse(await file.text());if(pack.schema==='pitch-language-annotations-v1'){const counts=importLanguageAnnotations(pack);alert(`语言AI初标已导入：新增 ${counts.added} 处；保护已有标注 ${counts.protected} 条视频；原文/时间不匹配 ${counts.mismatch} 处；待人工复核。`)}else{const counts=txImportPackObject(pack);alert(`字幕库已导入：新增 ${counts.added} 条；已存在或无字幕 ${counts.skipped} 条；未匹配 ${counts.unknown} 条。`)};"
 if old in text:text=text.replace(old,new,1)
 # Keep the existing button; extend its file-type explanation only.
 text=text.replace('title="导入批量字幕提取程序生成的 JSON"','title="导入字幕库或语言初标 JSON；已有编辑优先保留"',1)
 PAGE.write_text(text,encoding='utf-8')
 print('已在原单页嵌入',sum(map(len,annotations.values())),'处AI语言初标；支持原导入按钮，保护已有标注。')

if __name__=='__main__':main()
