#!/usr/bin/env python3
"""只比较两位独立AI专家的时间窗候选，不把一致当作听辨确认。"""
import collections,csv,json,math,re
from pathlib import Path
BASE=Path(__file__).resolve().parent;ROOT=BASE/'全库逐字稿/副语言复核'
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def dump(p,o):p.write_text(json.dumps(o,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
def overlap(a,b):
 inter=max(0,min(a['end'],b['end'])-max(a['start'],b['start']));long=max(a['end']-a['start'],b['end']-b['start']);short=min(a['end']-a['start'],b['end']-b['start'])
 return inter/max(long,1e-9),inter/max(short,1e-9)
def main():
 revised=(ROOT/'专家A_标注_修订版.json').exists() and (ROOT/'专家B_标注_修订版.json').exists()
 A=load(ROOT/('专家A_标注_修订版.json' if revised else '专家A_标注.json'));B=load(ROOT/('专家B_标注_修订版.json' if revised else '专家B_标注.json'));index=load(ROOT/'音频索引.json')
 if revised:
  available={id for id,v in index['videos'].items() if v['status']=='available'}
  if set(A['videos'])!=available or set(B['videos'])!=available:raise ValueError('新口径A/B重算尚未完成，暂不导出部分结果。')
  if any(v.get('rubric_version')!=A['rubric_version'] for v in A['videos'].values()) or any(v.get('rubric_version')!=B['rubric_version'] for v in B['videos'].values()) or A['rubric_version']!=B['rubric_version']:
   raise ValueError('新口径重算版本尚未统一，请等待A/B都完成。')
 sentence_units=load(ROOT/'副语言完整语句.json')['videos'] if revised else {}
 transcripts=load(BASE/'全库逐字稿/电梯演讲字幕库.json')['videos'];html=(BASE/'Pitch_Atlas_真实演讲视频库_v2.html').read_text()
 rubric={r['id']:r for r in json.loads(re.search(r'<script id="rubric-data"[^>]*>(.*?)</script>',html,re.S)[1]) if r['id'].startswith('P')}
 videos={};flat=[];summary=collections.Counter();totals=collections.Counter();obs_counts=collections.Counter()
 for id,tr in sorted(transcripts.items()):
  source=index['videos'][id]
  if source['status']!='available':
   videos[id]={'status':'音频未取得','reason':'平台要求登录验证，未取得完整音轨；本条未作副语言检测。','source_error':source.get('error',''),'annotations_a':[],'annotations_b':[],'matches':[],'differences':[],'observations':[]};continue
  av=A['videos'].get(id);bv=B['videos'].get(id)
  if not av or not bv:raise ValueError(id+'有音频但双专家未完成')
  if av['audio_sha256']!=source['sha256'] or bv['audio_sha256']!=source['sha256']:raise ValueError(id+'音轨hash不一致，不能比较')
  aa=av['annotations'];bb=bv['annotations'];duration=source['duration']
  excluded=[]
  speech_context=[s for s in tr['segments'] if not re.fullmatch(r'\s*(?:>>\s*)?\[(?:music|applause|clapping)\]\s*',s['text'],re.I)]
  def within_speech(a,expert):
   # Pause gaps can sit between two cues; pitch/rate/volume needs nearby transcript speech.
   if a['dimension']=='P02':return True
   amount=sum(max(0,min(a['end'],s['end'])-max(a['start'],s['start'])) for s in speech_context)
   if amount>=(.05 if a['dimension']=='P03' else .30):return True
   excluded.append({'expert':expert,'annotation':a,'reason':'缺少字幕语音范围支持，可能为片头/片尾音乐或非目标人声；不显示为语音rubric候选。'})
   return False
  aa=[a for a in aa if within_speech(a,'A')];bb=[a for a in bb if within_speech(a,'B')]
  if revised:
   all_words=[w for u in sentence_units.get(id,[]) for w in u['aligned_words']]
   for candidate in aa+bb:
    if candidate['dimension']!='P02':continue
    before=[w for w in all_words if w['end']<=candidate['start']+.12 and candidate['start']-w['end']<=1.5]
    after=[w for w in all_words if w['start']>=candidate['end']-.12 and w['start']-candidate['end']<=1.5]
    if before:
     word=max(before,key=lambda w:w['end']);offset=word['source_endOffset']
    elif after:
     word=min(after,key=lambda w:w['start']);offset=word['source_startOffset']
    else:continue
    candidate['pause_anchor']={'segmentIndex':word['source_cue'],'offset':offset,'source':'同轨机器词位相邻边界，准确位置待校听'}
  for expert,anns in [('A',aa),('B',bb)]:
   ids=set()
   for a in anns:
    if a['dimension'] not in rubric or a['label'] not in rubric[a['dimension']]['labels']:raise ValueError((id,expert,'标签越界'))
    if not 0<=a['start']<a['end']<=duration+.003:raise ValueError((id,expert,'时窗越界',a))
    if a['id'] in ids:raise ValueError((id,expert,'重复候选ID'))
    ids.add(a['id']);totals[expert+'_'+a['dimension']]+=1
  links=[]
  for i,a in enumerate(aa):
   for j,b in enumerate(bb):
    if a['dimension']!=b['dimension']:continue
    if revised and a['dimension']=='P01' and (a['label']=='快慢变化')!=(b['label']=='快慢变化'):continue
    long,short=overlap(a,b)
    near=a['dimension']=='P02' and abs((a['start']+a['end'])/2-(b['start']+b['end'])/2)<=.30
    if not (long>=.18 and short>=.5 or near):continue
    links.append((a['label']==b['label'],long+.2*short,i,j))
  used_a=set();used_b=set();matches=[];diffs=[]
  for same,score,i,j in sorted(links,reverse=True):
   if i in used_a or j in used_b:continue
   used_a.add(i);used_b.add(j);a,b=aa[i],bb[j]
   entry={'dimension':a['dimension'],'start':min(a['start'],b['start']),'end':max(a['end'],b['end']),
    'a_id':a['id'],'b_id':b['id'],'a_label':a['label'],'b_label':b['label'],'a_window':[a['start'],a['end']],'b_window':[b['start'],b['end']],
    'comparison':'双方同标签候选' if same else '同区域标签分歧','note':'时间窗有匹配；尚未排除伴乐、换人、设备增益或词界误差，不是已确认现象。'}
   (matches if same else diffs).append(entry)
  for expert,anns,used in [('A',aa,used_a),('B',bb,used_b)]:
   for j,a in enumerate(anns):
    if j not in used:
     diffs.append({'dimension':a['dimension'],'start':a['start'],'end':a['end'],'a_id':a['id'] if expert=='A' else None,'b_id':a['id'] if expert=='B' else None,
      'a_label':a['label'] if expert=='A' else None,'b_label':a['label'] if expert=='B' else None,'a_window':[a['start'],a['end']] if expert=='A' else None,'b_window':[a['start'],a['end']] if expert=='B' else None,
      'comparison':expert+'单方定位','note':'另一方法未在匹配范围定位同类候选；阈值、窗口和证据门槛不同，不能解释为另一方否认。'})
  observations=[]
  for dim,events in av.get('undetermined_events',{}).items():
   for j,e in enumerate(events):observations.append({**e,'expert':'A','dimension':dim,'id':f'{id}-A-observation-{dim}-{j+1}','finding':e.get('type','未定类观察'),'comment':e.get('reason','')})
  for j,e in enumerate(bv.get('observations',[])):observations.append({**e,'expert':'B','id':f'{id}-B-observation-{j+1}'})
  text_only=[{'dimension':'P02','label_hint':'填充停顿','start':s['start'],'end':min(duration,s['end']),
             'quote':s['text'],'tokens':re.findall(r'\b(?:um|uh|erm|er)\b|嗯|呃',s['text'],re.I),
             'status':'字幕含填充词线索；机器新转写未保留，须原声逐词定位，不算音频已命中'}
            for s in tr['segments'] if s['start']<duration and re.search(r'\b(?:um|uh|erm|er)\b|嗯|呃',s['text'],re.I)]
  for e in observations:obs_counts[e['expert']+'_'+e['dimension']]+=1
  for e in matches+diffs:
   summary[e['comparison']]+=1
   text=' '.join(s['text'] for s in tr['segments'] if s['start']<e['end'] and s['end']>e['start'])
   flat.append({'视频ID':id,'维度':rubric[e['dimension']]['name'],'比较':e['comparison'],'开始秒':e['start'],'结束秒':e['end'],
    '专家A标签':e['a_label'] or '未定位','专家B标签':e['b_label'] or '未定位','专家A窗口':json.dumps(e['a_window']),'专家B窗口':json.dumps(e['b_window']),
    '专家A候选ID':e['a_id'] or '','专家B候选ID':e['b_id'] or '','关联字幕':text,'限制':e['note']})
  videos[id]={'status':'双专家实际声学扫描，候选待听辨','audio_sha256':source['sha256'],'duration':duration,'audio_url':'副语言音频/'+id+'.mp3',
   'source_segments':tr['segments'],'dimensions_a':av['dimensions'],'dimensions_b':bv['dimensions'],
   'annotations_a':aa,'annotations_b':bb,'excluded_non_speech_candidates':excluded,'matches':sorted(matches,key=lambda a:a['start']),'differences':sorted(diffs,key=lambda a:a['start']),
   'observations':observations,'text_only_filler_cues':text_only,'sentence_units':[{k:v for k,v in u.items() if k!='aligned_words'} for u in sentence_units.get(id,[])],'limitations':list(dict.fromkeys(av.get('limitations',[])+bv.get('limitations',[])))}
 payload={'schema':'pitch-paralanguage-comparison-v1','version':'20261207-v2' if revised else '20261207-1','rubric_version':A.get('rubric_version','original'),'scope':'用户修订rubric P01–P05；实际音轨的AI声学候选，不是人类听辨确认',
  'matching_method':'同维度候选按重叠/邻近匹配；优先同标签，交集≥长窗18%且≥短窗50%，停顿中心相差≤0.30秒可匹配；一对一贪心，不计算人工信度。',
  'videos':videos,'methods':{'A':A['method'],'B':B['method']}}
 dump(ROOT/'双专家副语言复核.json',payload)
 with (ROOT/'副语言双专家_diff.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(flat[0]));w.writeheader();w.writerows(flat)
 annotated=[]
 for id,v in videos.items():
  for expert,key in [('A','annotations_a'),('B','annotations_b')]:
   for a in v[key]:
    annotated.append({'视频ID':id,'专家':expert,'维度':rubric[a['dimension']]['name'],'标签':a['label'],'开始秒':a['start'],'结束秒':a['end'],
     '语句ID':a.get('sentence_id',''),'原文':a.get('quote',''),'原文范围JSON':json.dumps(a.get('text_ranges',[]),ensure_ascii=False),
     '判断依据':a.get('comment',''),'声学证据JSON':json.dumps(a.get('evidence',{}),ensure_ascii=False),'状态':a.get('status',''),'口径版本':a.get('rubric_version','旧口径')})
 if annotated:
  with (ROOT/'副语言逐字稿对应标注.csv').open('w',encoding='utf-8-sig',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(annotated[0]));w.writeheader();w.writerows(annotated)
 stats={'dataset_videos':len(transcripts),'audio_available':sum(v['status']=='available' for v in index['videos'].values()),'audio_unavailable':[i for i,v in index['videos'].items() if v['status']!='available'],
  'expert_a_candidates':sum(len(v.get('annotations_a',[])) for v in videos.values()),'expert_b_candidates':sum(len(v.get('annotations_b',[])) for v in videos.values()),
  'comparisons':dict(summary),'dimension_candidates':dict(totals),'unclassified_observations':dict(obs_counts),
  'excluded_non_speech_candidates':sum(len(v.get('excluded_non_speech_candidates',[])) for v in videos.values()),
  'text_only_filler_cues':sum(len(v.get('text_only_filler_cues',[])) for v in videos.values()),
  'same_label_is_not_confirmation':True,'pending':'新口径语句边界、停顿/重音候选及句内音高方向需听辨；音量为本视频相对数字电平，音乐/换人/增益需排除。'}
 dump(ROOT/'双专家副语言统计.json',stats);print(json.dumps(stats,ensure_ascii=False))
if __name__=='__main__':main()
