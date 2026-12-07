#!/usr/bin/env python3
"""仅合并双方真实交换后均签认的逐项结论；不把共同不确定说成确认。"""
import collections,copy,csv,hashlib,json
from pathlib import Path
BASE=Path(__file__).resolve().parent;ROOT=BASE/'全库逐字稿/副语言复核';DIR=ROOT/'双专家讨论'
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
def rows(data):
 value=data.get('conclusions',data.get('reviews',data.get('decisions',data.get('results',[]))))
 return value if isinstance(value,list) else list(value.values())
def canonical_windows(resolution):
 return sorted((w['label'],round(float(w['start']),3),round(float(w['end']),3)) for w in resolution.get('windows',[]))
def main():
 packet=load(DIR/'待讨论302处.json');packets={d['dispute_id']:d for d in packet['disputes']}
 source=load(ROOT/'双专家副语言复核.json')
 if hashlib.sha256((ROOT/'双专家副语言复核.json').read_bytes()).hexdigest()!=packet['source_sha256']:
  raise ValueError('协商开始后底层比较数据已改变，需要重新核对来源。')
 a=load(DIR/'专家A_协商结论.json');b=load(DIR/'专家B_协商结论.json');ar={x['dispute_id']:x for x in rows(a)};br={x['dispute_id']:x for x in rows(b)}
 if set(ar)!=set(packets) or set(br)!=set(packets):raise ValueError('双方未各自完成302项结论')
 payload={'schema':'pitch-prosody-negotiation-v1','source_sha256':packet['source_sha256'],
          'method':'两位AI角色独立复查后交换理由与再次回应，按双方逐项签认一致才合并；没有直接人类听辨，不作为人类编码信度。',
          'videos':{},'records':[]}
 for id,v in source['videos'].items():
  if not v.get('source_segments'):continue
  payload['videos'][id]={'audio_sha256':v['audio_sha256'],'affected_annotation_ids':[],
    'consensus_annotations':[],'pending_markers':[],'resolved':[],'uncertain':[],'unresolved':[],'original_disputes':0}
 counter=collections.Counter();export=[]
 for key,p in packets.items():
  aa,bb=ar[key],br[key];ra,rb=aa.get('resolution',{}),bb.get('resolution',{})
  both=aa.get('disposition')=='agreed' and bb.get('disposition')=='agreed'
  if both:
   if ra.get('type')!=rb.get('type') or canonical_windows(ra)!=canonical_windows(rb):raise ValueError('双方声称同意但类型/窗口不同：'+key)
  id=p['video_id'];video=payload['videos'][id];video['original_disputes']+=1
  record={'dispute_id':key,'video_id':id,'dimension':p['dimension'],'start':p['start'],'end':p['end'],
    'a_label':p['a']['label'],'b_label':p['b']['label'],'a_id':p['a']['id'],'b_id':p['b']['id'],
    'a_reason':aa.get('reason',ra.get('reason','')),'b_reason':bb.get('reason',rb.get('reason','')),
    'a_final':aa,'b_final':bb,'agreement':'agreed' if both else 'unresolved'}
  if not both:
   record['question']=aa.get('question') or bb.get('question') or '双方复查和讨论后仍未同意，请结合原声与当前量规裁决。'
   video['unresolved'].append(record);counter['unresolved']+=1;record['resolution_type']='unresolved'
  else:
   typ=ra.get('type');record['resolution_type']=typ
   record['reason']=ra.get('reason','')+' B复核：'+rb.get('reason','')
   record['evidence']={'A':ra.get('evidence',aa.get('evidence',{})),'B':rb.get('evidence',bb.get('evidence',{}))}
   video['affected_annotation_ids'].extend([p['a']['id'],p['b']['id']])
   if typ in ['uncertain','withdraw']:
    record['status']='双方同意暂不定标签，未确认现象';video['uncertain'].append(record);counter['uncertain' if typ=='uncertain' else 'withdrawn']+=1
    if p['dimension']=='P01':
     ea,eb=p['a']['evidence'],p['b']['evidence']
     concise=f"同一句相对视频整体基线：A为{ea.get('ratio_to_baseline')}倍，B为{eb.get('ratio_to_baseline')}倍。发声活动时间估计及正常范围边界不同；双方同意暂不定快/慢/正常，需回听核对。"
    elif p['dimension']=='P05':
     ea,eb=p['a']['evidence'],p['b']['evidence']
     concise=f"相对本视频语音电平：A差{ea.get('difference_db')}dB，B差{eb.get('difference_db')}dB。窗口/活动基线及分类边界不一致，双方同意暂不定大/小/正常；原数值和讨论保留。"
    else:concise='共同原音窗复测后，方向仍受局部转折、缺帧或倍频/跟踪参数影响。双方同意暂不保留相反方向标签，需回听这段原声确认。'
    marker=copy.deepcopy(p['a']);marker.update(id=f'{id}-AB-pending-{key.split("-")[-1]}',label='待确认',kind='review_pending',expert='待确认',
     status='复查后双方同意证据不足；不是新rubric标签，不计已确认标注',comment=concise,negotiation_id=key,
     origin_a_id=p['a']['id'],origin_b_id=p['b']['id'],evidence={'review_reason':record['reason']})
    video['pending_markers'].append(marker)
   elif typ in ['adopt_a','adopt_b','coexist']:
    windows=ra.get('windows',[])
    if not windows:raise ValueError('具体结论未给窗口：'+key)
    for n,w in enumerate(windows,1):
     candidates=[p['a'],p['b']];exact=next((v for v in candidates if v['label']==w['label'] and abs(v['start']-w['start'])<.004 and abs(v['end']-w['end'])<.004),None)
     if not exact:raise ValueError('协商窗口未与已核对原文范围一致，请先补定位：'+key)
     new=copy.deepcopy(exact);new.update(id=f'{id}-AB-negotiated-{key.split("-")[-1]}-{n}',expert='A/B协商',
       status='双AI复查协商候选，未人类听辨确认',comment=record['reason'],negotiation_id=key,
       origin_a_id=p['a']['id'],origin_b_id=p['b']['id'],evidence={**new['evidence'],'negotiation_type':typ,'discussion_evidence':record['evidence']})
     video['consensus_annotations'].append(new)
    video['resolved'].append(record);counter['concrete_agreement']+=1
   else:raise ValueError('未知结论类型 '+str(typ))
  payload['records'].append(record)
  export.append({'分歧ID':key,'视频ID':id,'维度':p['dimension'],'开始秒':p['start'],'结束秒':p['end'],
    '原A':p['a']['label'],'原B':p['b']['label'],'协商状态':record['agreement'],'结论类型':record['resolution_type'],
    '专家A理由':record['a_reason'],'专家B理由':record['b_reason'],'共同理由':record.get('reason',''),'原文':p['a_sentence']['quote']})
 for v in payload['videos'].values():v['affected_annotation_ids']=list(dict.fromkeys(v['affected_annotation_ids']))
 stats={'original_disputes':len(packets),**dict(counter),'reviewed_audio_tracks':len({p['video_id'] for p in packets.values()}),
  'agreed_does_not_mean_verified':True,'consensus_annotations':sum(len(v['consensus_annotations']) for v in payload['videos'].values()),
  'raw_302_and_original_annotations_preserved':True}
 payload['statistics']=stats;dump(DIR/'副语言协商结果.json',payload);dump(DIR/'副语言协商统计.json',stats)
 with (DIR/'副语言协商逐项结果.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(export[0]));w.writeheader();w.writerows(export)
 unresolved=[x for x in export if x['协商状态']=='unresolved' or x['结论类型'] in ['uncertain','withdraw']]
 with (DIR/'需用户裁决.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(export[0]));w.writeheader();w.writerows(unresolved)
 report=['# 副语言双agent协商结果','',f'原{len(packets)}处分歧已分别复查并交换意见。具体候选处理结论{counter["concrete_agreement"]}处；共同不确定{counter["uncertain"]}处；共同撤回{counter["withdrawn"]}处；仍各持相反意见{counter["unresolved"]}处。共同不确定不计作确认标签，也不是已解决的内容判断。','',f'仍需回听/研究者确认的{len(unresolved)}处均保留在“需用户裁决.csv”，包括双方一致认为证据不足的位置，不能以0处互相反对掩盖这些缺口。','']
 for item in payload['records']:
  if item['agreement']!='unresolved':continue
  report+=['## '+item['video_id']+' · '+item['dispute_id'],f'{item["start"]:.2f}–{item["end"]:.2f}s；A {item["a_label"]} / B {item["b_label"]}',
   'A：'+item['a_reason'],'B：'+item['b_reason'],item['question'],'']
 (DIR/'副语言协商结果.md').write_text('\n'.join(report),encoding='utf-8')
 print(json.dumps(stats,ensure_ascii=False))
if __name__=='__main__':main()
