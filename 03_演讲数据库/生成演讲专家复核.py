#!/usr/bin/env python3
"""编译独立AI专家判读，保留原初标；未标文本的普通作用解释另存。"""
import argparse,collections,csv,hashlib,json,re
from pathlib import Path

BASE=Path(__file__).resolve().parent
ROOT=BASE/'全库逐字稿'
LABELS={'Intro','Hook','Line','Sinker','Ask'}

def load(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def dump(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
def jslen(text):return len(text.encode('utf-16-le'))//2
def utf16_slice(text,start,end=None):return text.encode('utf-16-le')[start*2:end*2 if end is not None else None].decode('utf-16-le')

def anchor_span(segs,raw,previous=None):
 first=raw.get('firstSegment',raw.get('segment',previous.get('firstSegment') if previous else None))
 last=raw.get('lastSegment',raw.get('segment',previous.get('lastSegment') if previous else first))
 if first is None or not 0<=first<=last<len(segs):raise ValueError('无效字幕序号')
 start=raw.get('startOffset');end=raw.get('endOffset')
 anchors=raw.get('start_anchor') or raw.get('end_anchor')
 if anchors:
  pieces=[s['text'] for s in segs[first:last+1]];joined=' '.join(pieces);indexes=[];folded=[]
  for i,char in enumerate(joined):
   if char.isspace():
    if folded and folded[-1]==' ':continue
    folded.append(' ');indexes.append(i)
   else:
    for c in char.lower():folded.append(c);indexes.append(i)
  folded=''.join(folded)
  def locate(needle,tail=False):
   needle=re.sub(r'\s+',' ',needle.lower());pattern=(r'(?<!\w)' if needle[0].isalnum() else '')+re.escape(needle)+(r'(?!\w)' if needle[-1].isalnum() else '')
   matches=list(re.finditer(pattern,folded))
   if not matches:raise ValueError('原文未找到锚点 '+repr(needle))
   m=matches[-1] if tail else matches[0]
   return indexes[m.start()],indexes[m.end()-1]+1
  left=locate(raw['start_anchor'])[0] if raw.get('start_anchor') else 0
  right=locate(raw['end_anchor'],True)[1] if raw.get('end_anchor') else len(joined)
  if right<=left:raise ValueError('锚点范围为空或逆序')
  pos=0;newfirst=newlast=None
  for i,t in enumerate(pieces):
   if pos<=left<pos+len(t):newfirst=first+i;start=jslen(t[:left-pos])
   if pos<right<=pos+len(t):newlast=first+i;end=jslen(t[:right-pos])
   pos+=len(t)+1
  first,last=newfirst,newlast
 elif previous and not any(k in raw for k in ['firstSegment','lastSegment','segment','startOffset','endOffset']):
  first,last=previous['firstSegment'],previous['lastSegment'];start=previous.get('startOffset',0);end=previous.get('endOffset',jslen(segs[last]['text']))
 start=0 if start is None else start;end=jslen(segs[last]['text']) if end is None else end
 if first==last and end<=start:raise ValueError('空原文范围')
 for i in range(first,last+1):
  l=start if i==first else 0;r=end if i==last else jslen(segs[i]['text'])
  if not 0<=l<r<=jslen(segs[i]['text']):raise ValueError(f'字符范围越界 {i} {l} {r}')
 quote=' '.join(utf16_slice(s['text'],start if j==0 else 0,end if j==last-first else None) for j,s in enumerate(segs[first:last+1]))
 return {'firstSegment':first,'lastSegment':last,'startOffset':start,'endOffset':end,'quote':quote,
         'start':segs[first]['start'],'end':max(s['end'] for s in segs[first:last+1])}

def ranges_for(annotation,segs):
 return [(i,annotation.get('startOffset',0) if i==annotation['firstSegment'] else 0,annotation.get('endOffset',jslen(segs[i]['text'])) if i==annotation['lastSegment'] else jslen(segs[i]['text'])) for i in range(annotation['firstSegment'],annotation['lastSegment']+1)]

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--partial',action='store_true',help='仅开发测试允许编译尚未全部复核的批次，不作最终交付');args=parser.parse_args()
 raw=load(ROOT/'演讲专家复核判读.json');transcripts=load(ROOT/'电梯演讲字幕库.json')['videos'];initial=load(ROOT/'全117条语言标注.json')
 if not args.partial and set(raw['reviewed_ids'])!=set(transcripts):raise ValueError('独立专家复核范围不等于当前117条')
 annotations={a['id']:(id,a) for id,items in initial.items() for a in items}
 videos={id:{'source_segments':v['segments'],'changes':[],'explanations':[]} for id,v in transcripts.items()};errors=[]
 for index,c in enumerate(raw.get('changes',[]),1):
  try:
   id=c['video_id'];old=annotations.get(c.get('annotation_id'),(None,None))[1]
   if c['action']!='add':
    if old is None or annotations[c['annotation_id']][0]!=id:raise ValueError('初标ID不存在或不属于该视频')
    if c['before_label']!=old['label']:raise ValueError('before_label与原初标不一致')
   if c.get('after_label') and c['after_label'] not in LABELS:raise ValueError('不得新增量规标签')
   if old and c['action'] in ['remove','relabel'] and not any(c.get(k) for k in ['start_anchor','end_anchor']):
    # The expert may cite the source cues only; preserve the original phrase offsets.
    if c.get('firstSegment',old['firstSegment'])==old['firstSegment'] and c.get('lastSegment',old['lastSegment'])==old['lastSegment']:
     c={**c,'startOffset':c.get('startOffset',old.get('startOffset',0)),'endOffset':c.get('endOffset',old.get('endOffset',jslen(transcripts[id]['segments'][old['lastSegment']]['text'])))}
   span=anchor_span(transcripts[id]['segments'],c,old)
   videos[id]['changes'].append({**c,**span,'id':f'expert-diff-{index:04}',
    'before_quote':old['quote'] if old else '', 'before_label':old['label'] if old else None,
    'status':'独立AI专家文本复核意见，未覆盖初标'})
  except Exception as e:errors.append('diff '+str(index)+': '+str(e))
 for index,n in enumerate(raw.get('explanations',[]),1):
  try:
   id=n['video_id'];span=anchor_span(transcripts[id]['segments'],n)
   videos[id]['explanations'].append({**n,**span,'id':f'expert-other-{index:04}',
     'uncertain':bool(n.get('uncertain')),'kind':'普通表达作用说明；不是量规标签'})
  except Exception as e:errors.append('explanation '+str(index)+': '+str(e))
 if errors:raise SystemExit('\n'.join(errors))
 # Coverage auditing is descriptive only, never a quality metric.
 missing=[];covered=total=0
 for id,video in videos.items():
  ss=transcripts[id]['segments']
  for i,s in enumerate(ss):
   length=jslen(s['text']);lang=[];other=[]
   for a in initial[id]:lang.extend((l,r) for j,l,r in ranges_for(a,ss) if j==i)
   for a in video['explanations']:
    if a.get('source')!='proposed-removal':other.extend((l,r) for j,l,r in ranges_for(a,ss) if j==i)
   bounds=sorted({0,length,*[z for pair in lang+other for z in pair]})
   for l,r in zip(bounds,bounds[1:]):
    quote=utf16_slice(s['text'],l,r)
    if not quote.strip() or any(a<=l and b>=r for a,b in lang):continue
    total+=len(quote.strip())
    if any(a<=l and b>=r for a,b in other):covered+=len(quote.strip())
    else:missing.append({'video_id':id,'firstSegment':i,'lastSegment':i,'startOffset':l,'endOffset':r,'quote':quote})
 payload={'schema':'pitch-speech-expert-review-v1','version':'20261207-1','reviewer':raw['reviewer'],'reviewed_ids':raw['reviewed_ids'],
          'scope':f'{len(raw["reviewed_ids"])}条逐字稿的AI文本复核，无音视频核验，非人类专家评定。','videos':videos}
 dump(ROOT/'演讲专家复核.json',payload)
 dump(ROOT/'未标解释覆盖核查.json',{'unmarked_characters':total,'explained_characters':covered,'unexplained_ranges':missing})
 changes=[{'视频ID':id,'初标ID':c.get('annotation_id',''),'复核动作':c['action'],'原标签':c.get('before_label') or '未标','建议':c.get('after_label') or c.get('other_function') or '不纳入五阶段','原句':c['before_quote'],'复核原句':c['quote'],'开始秒':c['start'],'结束秒':c['end'],'理由':c['reason']} for id,v in videos.items() for c in v['changes']]
 if changes:
  with (ROOT/'演讲专家复核_diff.csv').open('w',encoding='utf-8-sig',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(changes[0]));w.writeheader();w.writerows(changes)
 explanation_rows=[{'视频ID':id,'原文':a['quote'],'开始秒':a['start'],'结束秒':a['end'],'作用说明':a['function'],'解释依据':a['reason'],'说明范围':a.get('source','unmarked'),'需音视频确认':a['uncertain'],'起始字幕序号':a['firstSegment'],'末尾字幕序号':a['lastSegment'],'起始字符UTF16':a['startOffset'],'末尾字符UTF16':a['endOffset']} for id,v in videos.items() for a in v['explanations']]
 if explanation_rows:
  with (ROOT/'未标部分作用解释.csv').open('w',encoding='utf-8-sig',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(explanation_rows[0]));w.writeheader();w.writerows(explanation_rows)
 summary=['# 演讲专家agent复核分歧','', '独立AI专家角色阅读全文后复核，已知初标，属于非盲AI意见；未校听、未人工独立编码。未列出的案例表示本轮没有提出实质修改，不能当作人类专家验证通过。原初标不自动覆盖。','']
 for id,v in sorted(videos.items()):
  if not v['changes']:continue
  summary+=['## '+id,'']
  for c in v['changes']:
   summary+=['- **'+str(c.get('before_label') or '未标')+' → '+str(c.get('after_label') or c.get('other_function') or '不纳入五阶段')+'**：'+c['reason'],
             '  原句：'+c['quote'].replace('\n',' '),'']
 (ROOT/'演讲专家复核_diff.md').write_text('\n'.join(summary),encoding='utf-8')
 stats={'reviewed_videos':len(raw['reviewed_ids']),'reviewed_annotations':sum(len(initial[id]) for id in raw['reviewed_ids']),
        'videos_with_changes':sum(bool(v['changes']) for v in videos.values()),'changes':len(changes),
        'actions':dict(collections.Counter(c['复核动作'] for c in changes)),
        'explanations':sum(len(v['explanations']) for v in videos.values()),'unexplained_ranges':len(missing),
        'method':raw['reviewer']}
 dump(ROOT/'演讲专家复核统计.json',stats);print(json.dumps(stats,ensure_ascii=False))

if __name__=='__main__':main()
