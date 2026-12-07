#!/usr/bin/env python3
"""把逐条语义判读编译成原文范围、句段时间和可导入的MIT五阶段AI初标。"""
import collections,csv,hashlib,json,re
from pathlib import Path

BASE=Path(__file__).resolve().parent
ROOT=BASE/'全库逐字稿'
LABELS=['Intro','Hook','Line','Sinker','Ask']

def load(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def jslen(s):return len(s.encode('utf-16-le'))//2
def find(text,needle,last=False):
 """Only fold case and whitespace for anchor lookup; export the untouched source."""
 source=[];indexes=[]
 for i,ch in enumerate(text):
  if ch.isspace():
   if source and source[-1]==' ':continue
   source.append(' ');indexes.append(i)
  else:
   for c in ch.lower():source.append(c);indexes.append(i)
 needle=re.sub(r'\s+',' ',needle.lower());hay=''.join(source)
 expression=(r'(?<!\w)' if needle[0].isalnum() else '')+re.escape(needle)+(r'(?!\w)' if needle[-1].isalnum() else '')
 matches=list(re.finditer(expression,hay))
 if not matches:raise ValueError(f'未找到锚点 {needle!r}，原句={text!r}')
 pos=(matches[-1] if last else matches[0]).start()
 return indexes[pos],indexes[pos+len(needle)-1]+1

def unmarked_reason(text):
 t=text.strip()
 if re.fullmatch(r'(?:>>\s*)?(?:\[(?:music|applause|clapping)\]|foreign)',t,re.I):return '音乐/掌声等提示，不承担五阶段表达功能。'
 if re.search(r'^(?:thank you|thanks for|merci|谢谢|掰掰|拜拜)',t,re.I):return '礼貌致谢或结束语，未见明确后续行动邀请，不自动标Ask。'
 if re.search(r'^(?:okay|sorry|one second|when you.re ready|now I.m ready|thumbs up)',t,re.I):return '录制准备、口头调整或过渡，不直接对应五阶段。'
 return '本轮未选为可独立举证的五阶段片段；可能是铺垫、衔接、细节或功能边界不清，保留空白待人工复核。'

def main():
 pack=load(ROOT/'电梯演讲字幕库.json')['videos'];core=load(BASE/'15条逐字稿/语言细标.json')
 plans=load(ROOT/'语言初标判读.json');rows={r['编号']:r for r in csv.DictReader((BASE/'三分钟内电梯演讲数据集.csv').open(encoding='utf-8-sig'))}
 assert set(plans)==set(pack)-set(core),'必须逐条覆盖新增102条，不能覆盖原15条。'
 annotations={};audits={};errors=[]
 for id in sorted(plans):
  segs=pack[id]['segments'];items=[]
  for index,plan in enumerate(plans[id],1):
   try:
    label,first,last,comment,*anchors=plan;assert label in LABELS;assert 0<=first<=last<len(segs)
    start_anchor=anchors[0] if anchors else None;end_anchor=anchors[1] if len(anchors)>1 else None
    # Caption segmentation may split an anchor phrase ("our next" / "step").
    # Locate within the reviewed window, then map back to untouched source cues.
    pieces=[s['text'] for s in segs[first:last+1]]
    joined=' '.join(pieces)
    start_global=find(joined,start_anchor)[0] if start_anchor else 0
    end_global=find(joined,end_anchor,last=True)[1] if end_anchor else len(joined)
    assert end_global>start_global,'锚点顺序不正确'
    positions=[];offset=0
    for j,piece in enumerate(pieces):positions.append((offset,offset+len(piece),first+j));offset+=len(piece)+1
    start_segment=next((a,b,i) for a,b,i in positions if a<=start_global<b)
    end_segment=next((a,b,i) for a,b,i in positions if a<end_global<=b)
    start=start_global-start_segment[0];end=end_global-end_segment[0]
    first=start_segment[2];last=end_segment[2]
    assert first!=last or end>start,'空/逆序文本范围'
    quote=' '.join(s['text'][start if j==0 else 0:end if j==last-first else None] for j,s in enumerate(segs[first:last+1]))
    assert quote.strip()
    source_hash=hashlib.sha256(json.dumps(segs,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
    items.append({'id':f'ai-lmit-20261207-{id}-{index:03}-{label}','video_id':id,'dimension':'LMIT','label':label,
                  'start':segs[first]['start'],'end':max(s['end'] for s in segs[first:last+1]),'quote':quote,
                  'comment':'AI初标（待复核） · '+comment,'timing':'segment','firstSegment':first,'lastSegment':last,
                  'startOffset':jslen(segs[first]['text'][:start]),'endOffset':jslen(segs[last]['text'][:end]),
                  'firstCueId':f'{id}:{first+1:03}','lastCueId':f'{id}:{last+1:03}',
                  'annotation_status':'AI初标，待人工复核','analysis_level':'文本表达功能解释，非效果评价',
                  'evidence_scope':'仅当前逐字稿；未回听原声/回看视频；句段时间不代表短语/词级边界',
                  'transcript_sha256':source_hash})
   except Exception as e:errors.append(f'{id} #{index} {plan}: {e}')
  annotations[id]=items
  covered={j for a in items for j in range(a['firstSegment'],a['lastSegment']+1)}
  counts=dict(collections.Counter(a['label'] for a in items))
  audits[id]={'video_id':id,'title':rows[id]['作品'],'transcript_segment_count':len(segs),'annotation_count':len(items),'label_counts':counts,
              'not_observed_labels':[label for label in LABELS if label not in counts],
              'covered_segment_count':len(covered),'unmarked_segments':[{'segmentIndex':j,'cueId':f'{id}:{j+1:03}','text':s['text'],'reason':unmarked_reason(s['text'])} for j,s in enumerate(segs) if j not in covered],
              'review_status':'AI按完整逐字稿做首轮功能判读；未独立人类复核，未做质量评分',
              'caption_source':pack[id]['source'],'caption_review':pack[id].get('review_status',pack[id].get('status'))}
 if errors:raise SystemExit('\n'.join(errors))
 method={'scope':'117条：原15条168处语言细标不变，新增102条基于全文逐条语义判读进行AI初标。',
         'rubric':'LMIT：Intro / Hook / Line / Sinker / Ask，直接沿用当前网页rubric及definitions，不新增二级标签。',
         'offsets':'UTF-16零基字符偏移，左闭右开，与浏览器String.slice一致；firstSegment零基，cueId一基。跨段quote用一个空格连接。',
         'timing':'start/end为覆盖原字幕的句段边界，未声称短语/词级对齐。保留平台自动字幕重叠和片尾超界，不修改原字幕。',
         'limitations':'未逐字校听，未独立人类编码，不能计算评定者间信度；不将标注频率或阶段齐全程度当作表达效果。',
         'ask_boundary':'普通疑问、感谢、自述未来计划和“欢迎/让我们”口号不自动算Ask；针对听众的明确联系、投资、投票、支持或行动邀请才选取，弱邀约在依据中注明。',
         'caption_boundary':'错识的人名、公司名、专业词不静默修正；功能可辨则带疑点标注，无法判明则留空。'}
 all_ann={**core,**annotations}
 for filename,data in [('新增102条语言初标.json',annotations),('全117条语言标注.json',all_ann),('语言初标覆盖核查.json',{'method':method,'videos':audits})]:
  (ROOT/filename).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 export=[]
 for id,items in sorted(all_ann.items()):
  for a in items:
   export.append({'视频ID':id,'作品':rows[id]['作品'],'标注ID':a['id'],'维度':'LMIT','标签':a['label'],
                  '开始秒':a['start'],'结束秒':a['end'],'时间精度':'句段级，非词级','原文':a['quote'],'判断依据':a['comment'],
                  '起始字幕序号':a['firstSegment'],'结束字幕序号':a['lastSegment'],'起始字符UTF16':a.get('startOffset',''),'结束字符UTF16':a.get('endOffset',''),
                  '状态':'既有试标保留' if id in core else 'AI初标，待人工复核'})
 with (ROOT/'语言标注明细.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(export[0]));w.writeheader();w.writerows(export)
 stats={'video_count':len(all_ann),'existing_videos':len(core),'existing_annotations':sum(map(len,core.values())),
        'new_videos':len(annotations),'new_annotations':sum(map(len,annotations.values())),
        'total_annotations':sum(map(len,all_ann.values())),
        'new_label_counts':dict(collections.Counter(a['label'] for items in annotations.values() for a in items)),
        'new_transcript_segments':sum(len(pack[i]['segments']) for i in annotations),
        'new_covered_segments':sum(a['covered_segment_count'] for a in audits.values()),
        'new_unmarked_segments':sum(len(a['unmarked_segments']) for a in audits.values()),'method':method}
 (ROOT/'语言初标统计.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in stats.items() if k!='method'},ensure_ascii=False))

if __name__=='__main__':main()
