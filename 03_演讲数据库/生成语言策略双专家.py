#!/usr/bin/env python3
"""校验两位AI语境判读，映射原文/字幕，输出逐视频策略与可审计diff。"""
import csv, hashlib, json, re
from pathlib import Path
BASE=Path(__file__).resolve().parent
ROOT=BASE/'全库逐字稿/语言策略双专家'
OUT=BASE.parent/'output'

def read(path):return json.loads(path.read_text(encoding='utf-8'))
def dump(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
def uid(s):return hashlib.sha256(s.encode()).hexdigest()[:14]
def utf16(s):return len(s.encode('utf-16-le'))//2

def canonical_map(segs):
 chars=[];positions=[]
 for i,s in enumerate(segs):
  tokens=list(re.finditer(r'\S+',s['text']))
  for token in tokens:
   if chars:chars.append(' ');positions.append(None)
   for p in range(token.start(),token.end()):chars.append(s['text'][p]);positions.append((i,p))
 return ''.join(chars),positions

def locate(a,text,positions,segs,expert,id,index,valid):
 assert a['label'] in valid.get(a['dimension'],{}),(id,expert,index,'invalid label',a)
 quote=a['quote'];starts=[m.start() for m in re.finditer(re.escape(quote),text)]
 assert starts,(id,expert,index,'quote missing',quote)
 assert len(starts)==1 or 'occurrence' in a,(id,expert,index,'ambiguous quote',quote)
 occurrence=a.get('occurrence',0);assert 0<=occurrence<len(starts),(id,expert,index,'occurrence')
 left=starts[occurrence];right=left+len(quote)
 source=[p for p in positions[left:right] if p is not None];assert source
 (first,offset),(last,lastoffset)=source[0],source[-1]
 original='\n'.join(s['text'][offset if j==first else 0:lastoffset+1 if j==last else len(s['text'])] for j,s in enumerate(segs) if first<=j<=last)
 ann={**a,'id':'ls-'+expert+'-'+id+'-'+uid(a['dimension']+a['label']+str(left)+str(right)),
      'expert':expert,'video_id':id,'canonical_start':left,'canonical_end':right,
      'firstSegment':first,'lastSegment':last,'startOffset':utf16(segs[first]['text'][:offset]),
      'endOffset':utf16(segs[last]['text'][:lastoffset+1]),'quote':original,'normalized_quote':quote,
      'start':segs[first]['start'],'end':segs[last]['end'],'timing':'segment',
      'review_status':'AI独立判读，待研究者复核','uncertain':bool(a.get('uncertain'))}
 assert ann.get('reason','').strip(),(id,expert,index,'missing reason')
 return ann

def overlap(a,b):
 n=max(0,min(a['canonical_end'],b['canonical_end'])-max(a['canonical_start'],b['canonical_start']))
 return n/max(1,min(a['canonical_end']-a['canonical_start'],b['canonical_end']-b['canonical_start']))

def compare(id,aa,bb):
 useda=set();usedb=set();groups=[]
 candidates=[]
 for i,a in enumerate(aa):
  for j,b in enumerate(bb):
   if a['dimension']!=b['dimension']:continue
   ov=overlap(a,b)
   if a['label']==b['label'] and ov>=.4:
    same=a['canonical_start']==b['canonical_start'] and a['canonical_end']==b['canonical_end']
    candidates.append((int(same),ov,-abs(a['canonical_start']-b['canonical_start']),i,j))
 for _,_,__,i,j in sorted(candidates,reverse=True):
  if i not in useda and j not in usedb:
   useda.add(i);usedb.add(j);groups.append((aa[i],bb[j]))
 # Different categories in the same explanatory passage are candidate label differences.
 candidates=[]
 for i,a in enumerate(aa):
  if i in useda:continue
  for j,b in enumerate(bb):
   if j in usedb or a['dimension']!=b['dimension']:continue
   if a['dimension']=='LCOMP' and overlap(a,b)>=.7:candidates.append((overlap(a,b),i,j))
 for _,i,j in sorted(candidates,reverse=True):
  if i not in useda and j not in usedb:
   useda.add(i);usedb.add(j);groups.append((aa[i],bb[j]))
 groups += [(a,None) for i,a in enumerate(aa) if i not in useda]
 groups += [(None,b) for j,b in enumerate(bb) if j not in usedb]
 output=[]
 for a,b in groups:
  sample=a or b
  exact=a and b and a['canonical_start']==b['canonical_start'] and a['canonical_end']==b['canonical_end']
  uncertain=bool(a and a['uncertain'] or b and b['uncertain'])
  status=('仅A标注' if not b else '仅B标注' if not a else '标签分歧' if a['label']!=b['label'] else '范围不同' if not exact else '双方一致')
  if uncertain:status+=' · 待确认'
  output.append({'id':'lsg-'+id+'-'+uid((a['id'] if a else '')+'|'+(b['id'] if b else '')),
                 'dimension':sample['dimension'],'a_id':a['id'] if a else None,'b_id':b['id'] if b else None,
                 'status':status,'pending':bool(status.split(' · ')[0]!='双方一致'),'needs_verification':uncertain,'expert_agreed':bool(a and b and exact and a['label']==b['label']),'start':min(x['start'] for x in [a,b] if x),
                 'end':max(x['end'] for x in [a,b] if x),'firstSegment':min(x['firstSegment'] for x in [a,b] if x),
                 'a_label':a['label'] if a else '未标','b_label':b['label'] if b else '未标',
                 'quote':sample['quote'],'a_reason':a['reason'] if a else '未标注此处。','b_reason':b['reason'] if b else '未标注此处。'})
 return sorted(output,key=lambda g:(g['start'],g['dimension'],g['id']))

def main():
 inputs=read(ROOT/'逐字稿_专家共同输入.json');rule=read(ROOT/'语言策略编码规则.json')
 reviewed=ROOT/'逐篇复查';use_review=(reviewed/'复查完成.json').exists()
 history_path=reviewed/'首轮完整快照.json'
 original=read(history_path) if use_review and history_path.exists() else None
 transcripts=read(BASE/'全库逐字稿/电梯演讲字幕库.json')['videos']
 valid={d['id']:d['labels'] for d in rule['dimensions']}
 payload={'schema':'pitch-atlas-language-strategies-v1','version':2 if use_review else 1,'experts':['A','B'],'method':rule['scope'],
          'timing':'原字幕句段范围，非人工词级时间','comparison':'同维度同标签的原文重叠比例至少0.4配对；仅理解策略中剩余异标签重叠至少0.7记候选标签分歧。范围不同/单方标注/不确定单列，不当作人工信度。','dimensions':rule['dimensions'],'videos':{}}
 for id,source in inputs.items():
  segs=transcripts[id]['segments'];text,positions=canonical_map(segs);assert text==source['text'],id
  video={**{k:source[k] for k in ['title','scene']},'source_segments':segs}
  for expert in ['A','B']:
   f=(reviewed if use_review else ROOT)/('专家'+expert)/(id+'.json');assert f.exists(),str(f)+' 尚未完成'
   result=read(f);assert result['id']==id and result['expert']==expert and result['status']=='done',id
   annotations=[locate(a,text,positions,segs,expert,id,i,valid) for i,a in enumerate(result['annotations'])]
   assert len(set(a['id'] for a in annotations))==len(annotations),(id,expert,'duplicate')
   video['annotations_'+expert.lower()]=annotations;video['notes_'+expert.lower()]=result.get('notes','')
   if use_review:
    assert result.get('self_review',{}).get('full_text_checked'),(id,expert,'未逐篇复查')
    video['self_review_'+expert.lower()]=result['self_review']
    assert result.get('cross_review',{}).get('note'),(id,expert,'缺交叉复核记录')
    video['cross_review_'+expert.lower()]=result['cross_review']
  video['groups']=compare(id,video['annotations_a'],video['annotations_b']);payload['videos'][id]=video
 stats={'videos':len(inputs),'expert_a_annotations':sum(len(v['annotations_a']) for v in payload['videos'].values()),
        'expert_b_annotations':sum(len(v['annotations_b']) for v in payload['videos'].values()),'comparison_groups':{},'labels':{}}
 for v in payload['videos'].values():
  for g in v['groups']:stats['comparison_groups'][g['status']]=stats['comparison_groups'].get(g['status'],0)+1
 for expert in ['a','b']:
  stats['labels'][expert]={label:sum(a['label']==label and a['dimension']==dim for v in payload['videos'].values() for a in v['annotations_'+expert]) for dim,labels in valid.items() for label in labels}
 stats['needs_adjudication']=sum(g['pending'] for v in payload['videos'].values() for g in v['groups'])
 stats['agreed_with_evidence_uncertainty']=sum(g['expert_agreed'] and g['needs_verification'] for v in payload['videos'].values() for g in v['groups'])
 if use_review:
  payload['method']='两位AI分别逐篇自查后交叉复核；原始独立意见与修改依据保留，非人类信度。'
  payload['history_videos']=original['videos'] if original else {}
  payload['review_summary']=read(reviewed/'复查完成.json')
 payload['stats']=stats;dump(ROOT/'双专家语言策略标注.json',payload);dump(ROOT/'语言策略标注统计.json',stats)
 OUT.mkdir(exist_ok=True)
 def csvwrite(name,head,rows):
  with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
   w=csv.writer(f);w.writerow(head);w.writerows(rows)
 rows=[];summary=[];diff=[]
 for id,v in payload['videos'].items():
  sums=[]
  for expert in ['a','b']:
   for dim in valid:
    counts={label:sum(a['label']==label for a in v['annotations_'+expert] if a['dimension']==dim) for label in valid[dim]}
    sums.append('；'.join(label+'×'+str(n) for label,n in counts.items() if n) or '未发现明确命中')
   for a in v['annotations_'+expert]:rows.append([id,v['title'],expert.upper(),a['dimension'],a['label'],a['quote'],a['reason'],a['start'],a['end'],a['firstSegment'],a['lastSegment'],a['startOffset'],a['endOffset'],a['uncertain'],a['id']])
  summary.append([id,v['scene'],v['title'],*sums,sum(g['pending'] for g in v['groups']),v['notes_a'],v['notes_b']])
  for g in v['groups']:
   if g['pending']:diff.append([g['id'],id,v['title'],g['dimension'],g['status'],g['a_label'],g['b_label'],g['start'],g['end'],g['quote'],g['a_reason'],g['b_reason']])
 csvwrite('逐视频理解与参与策略汇总.csv',['视频ID','场景','作品','A理解策略','A参与策略','B理解策略','B参与策略','待复核比较组','A备注','B备注'],summary)
 csvwrite('语言策略双专家标注明细.csv',['视频ID','作品','专家','维度','标签','原文','依据','开始秒','结束秒','首字幕索引','末字幕索引','首UTF16字位','末UTF16字位','不确定','标注ID'],rows)
 csvwrite('语言策略双专家_diff.csv',['比较组ID','视频ID','作品','维度','状态','A标签','B标签','开始秒','结束秒','原文','A依据','B依据'],diff)
 dump(OUT/'双专家语言策略标注.json',payload)
 print(json.dumps(stats,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
