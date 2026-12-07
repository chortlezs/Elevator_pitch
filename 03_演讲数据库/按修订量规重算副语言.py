#!/usr/bin/env python3
"""在已取得音轨上按用户修订规则重算A/B；复用各自声学方法，统一语句边界。"""
import collections,hashlib,importlib.util,json,math,re,sys,time
from pathlib import Path
BASE=Path(__file__).resolve().parent;PROJECT=BASE.parent;ROOT=BASE/'全库逐字稿/副语言复核'
sys.path.insert(0,str(PROJECT/'temp/caption-runtime'))
import numpy as np
import soundfile as sf
import parselmouth
from scipy.ndimage import median_filter,gaussian_filter1d
from scipy.signal import find_peaks
from faster_whisper.vad import get_speech_timestamps,VadOptions
from 副语言语句对齐 import sentence_units,jslen
VERSION='user-paralanguage-20261207-v2.3'
spec=importlib.util.spec_from_file_location('expert_b_features',BASE/'副语言专家B检测.py');B=importlib.util.module_from_spec(spec);spec.loader.exec_module(B)
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def dump(p,d):
 tmp=p.with_suffix('.revised.tmp');tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8');tmp.replace(p)
def number(x,n=4):return round(float(x),n) if np.isfinite(x) else None
def intervals(mask,times):
 edge=np.diff(np.r_[False,mask,False].astype('int8'));return [(max(0,times[a]-.005),times[b-1]+.005) for a,b in zip(np.where(edge==1)[0],np.where(edge==-1)[0])]
def ranges(segs,words):
 out=[]
 for w in words:
  item={'segmentIndex':w['source_cue'],'startOffset':w['source_startOffset'],'endOffset':w['source_endOffset']}
  if out and out[-1]['segmentIndex']==item['segmentIndex']:out[-1]['endOffset']=max(out[-1]['endOffset'],item['endOffset'])
  elif not out or item!=out[-1]:out.append(item)
 return out
def quote_ranges(segs,rr):
 return ' '.join(segs[r['segmentIndex']]['text'].encode('utf-16-le')[r['startOffset']*2:r['endOffset']*2].decode('utf-16-le') for r in rr)
def associate(segs,sentences,start,end,sentence=None,pause=False):
 sentence=sentence or max(sentences,key=lambda s:(max(0,min(s['end'],end)-max(s['start'],start)),-abs((s['start']+s['end'])/2-(start+end)/2)),default=None)
 if not sentence:return None
 if pause:
  ww=sentence['aligned_words'];before=[w for w in ww if w['end']<=start+.10];after=[w for w in ww if w['start']>=end-.10]
  chosen=(before[-1:] if before else [])+(after[:1] if after else [])
 else:chosen=[w for w in sentence['aligned_words'] if w['end']>start and w['start']<end and w.get('probability',0)>=.4]
 rr=ranges(segs,chosen) if chosen else [r for r in sentence['text_ranges'] if segs[r['segmentIndex']]['end']>start and segs[r['segmentIndex']]['start']<end]
 if not rr:rr=sentence['text_ranges']
 return {'sentence_id':sentence['id'],'firstSegment':rr[0]['segmentIndex'],'lastSegment':rr[-1]['segmentIndex'],'text_ranges':rr,
  'quote':quote_ranges(segs,rr),'text_alignment':'停顿前后文本定位，不把停顿涂成发音词' if pause else '原文字序与机器词时刻对应，非人工词级对齐'}
def extract_a(audio,sr):
 hop=160;win=480;t=(np.arange(max(1,(len(audio)-win)//hop+1))*hop+win/2)/sr
 e=np.r_[0,np.cumsum(audio.astype('float64')**2)];st=(t*sr-win/2).round().astype(int);en=st+win
 db=10*np.log10(np.maximum((e[en]-e[st])/win,1e-12))
 speech=get_speech_timestamps(audio.astype('float32'),VadOptions(threshold=.58,min_speech_duration_ms=180,min_silence_duration_ms=140,speech_pad_ms=0),sampling_rate=sr)
 active=np.zeros(len(t),bool)
 for x in speech:active|=(t>=x['start']/sr)&(t<x['end']/sr)
 pitch=parselmouth.Sound(audio,sampling_frequency=sr).to_pitch_ac(time_step=.01,pitch_floor=75,pitch_ceiling=500,voicing_threshold=.60,silence_threshold=.05,octave_cost=.02)
 return {'t':t,'db':db,'active':active,'pt':pitch.xs(),'f0':pitch.selected_array['frequency'],'reliable':(pitch.selected_array['frequency']>0)&(pitch.selected_array['strength']>=.70),'strength':pitch.selected_array['strength']}
def extract_b(audio,sr,segs):
 good,excluded=B.get_segments({'segments':segs},len(audio)/sr);f=B.features(audio,sr,good,excluded)
 return {'t':f['t'],'db':f['rawdb'],'active':f['activity']&f['speech'],'pt':f['pt'],'f0':f['f0'],'reliable':(f['f0']>0)&(f['strength']>=.7)&(f['hnr']>=6),'strength':f['strength']}
def analyse(expert,id,entry,tr,sentences):
 audio,sr=sf.read(PROJECT/entry['path'],dtype='float32');dur=len(audio)/sr;segs=tr['segments']
 f=extract_a(audio,sr) if expert=='A' else extract_b(audio,sr,segs)
 t,db,act=f['t'],f['db'],f['active'];pt,f0,valid=f['pt'],f['f0'],f['reliable']
 # Restrict all measures to available source-speech, never intro/outro music alone.
 textmask=np.zeros(len(t),bool)
 for s in sentences:textmask|=(t>=s['start'])&(t<=s['end'])
 act&=textmask
 anns=[];observations=[]
 def add(dim,label,start,end,evidence,comment,sentence=None,whole=False,pause=False):
  start=max(0,float(start));end=min(dur,float(end))
  if end-start<.025:return
  linked=associate(segs,sentences,start,end,sentence,pause)
  if not linked:return
  if whole and sentence:linked.update(text_ranges=sentence['text_ranges'],quote=sentence['quote'],firstSegment=sentence['firstSegment'],lastSegment=sentence['lastSegment'])
  anns.append({'id':f'{id}-{expert}-v2-{len(anns)+1:05}','video_id':id,'dimension':dim,'label':label,'start':number(start,3),'end':number(end,3),
   **linked,'rubric_version':VERSION,'audio_sha256':entry['sha256'],'status':'AI声学候选，待听辨','evidence':evidence,'comment':comment})
 def active_seconds(a,b):return float(np.sum(act&(t>=a)&(t<b))*.01)
 # Count aligned source tokens, not whatever paraphrase ASR produced.
 windows=[];baseline_units=collections.defaultdict(list)
 for sentence in sentences:
  a,b=sentence['start'],sentence['end'];voiced=active_seconds(a,b)
  if voiced>.08:baseline_units[sentence['count_unit']].append({**sentence,'speech_seconds':voiced})
  if sentence['token_count']<3 or b-a<.8 or b-a>45 or voiced<.5 or sentence['matched_ratio']<.45:continue
  windows.append({**sentence,'speech_seconds':voiced,'rate':sentence['token_count']/voiced*60})
 byunit=collections.defaultdict(list)
 for w in windows:byunit[w['count_unit']].append(w)
 for unit,ww in byunit.items():
  baseline_items=baseline_units[unit]
  total=sum(w['token_count'] for w in baseline_items)
  baseline_mask=np.zeros(len(t),bool)
  for w in baseline_items:baseline_mask|=(t>=w['start'])&(t<w['end'])
  speech=float(np.sum(baseline_mask&act)*.01)
  baseline=total/speech*60
  low,high=(.80,1.25) if expert=='A' else (.77,1.30)
  for w in ww:
   ratio=w['rate']/baseline;label='偏快' if ratio>high else '偏慢' if ratio<low else '正常'
   ev={'sentence_window':[w['start'],w['end']],'boundary_source':w['boundary_source'],'count_unit':unit,'count':w['token_count'],'activity_seconds':number(w['speech_seconds']),
    'rate_per_activity_minute':number(w['rate'],2),'baseline_rate':number(baseline,2),'ratio_to_baseline':number(ratio),
    'baseline_scope':'本条视频全部语句的总原文单位数/全部语音活动时间（去重时段，含短句，不含静默）','baseline_count':total,'baseline_activity_seconds':number(speech),
    'thresholds':[low,high],'thresholds_validated':False,'includes_pauses':False,'speaker_separated':False}
   add('P01',label,w['start'],w['end'],ev,'完整语句相对本视频整体自身基线；不是跨人正常值，不是质量评分。',w,True)
   words=[]
   for x in w['aligned_words']:
    if x.get('probability',0)>=.45 and x['end']>x['start']:words.append(x)
   # Changes must occur inside this sentence, never across two sentences.
   unique={(x['start'],x['end']):x for x in words};words=list(unique.values())
   if len(words)<8 or w['end']-w['start']<3.5:continue
   split=(w['start']+w['end'])/2;halves=[]
   for a,b in [(w['start'],split),(split,w['end'])]:
    count=sum(1 for x in words if a<=(x['start']+x['end'])/2<b);activity=active_seconds(a,b)
    halves.append(count/activity*60 if count>=3 and activity>.6 else None)
   if all(halves) and max(halves)/min(halves)>=(1.35 if expert=='A' else 1.45):
    add('P01','快慢变化',w['start'],w['end'],{'comparison_windows':[[w['start'],number(split,3)],[number(split,3),w['end']]],'rates':[number(x,2) for x in halves],
      'direction':'加速' if halves[1]>halves[0] else '减速','within_sentence':True,'baseline_scope':'仅同一句的前后两半','machine_word_estimates':True},'同一句内部活动期词速发生变化，与该句偏快/偏慢/正常可以并存。',w,True)
 # Pause: retain all qualifying low-energy gaps in the source speech envelope.
 threshold=.25 if expert=='A' else .18
 for start,end in intervals(~act,t):
  if not threshold<=end-start<=3 or not sentences or start<sentences[0]['start'] or end>sentences[-1]['end']:continue
  left=(t>=start-.35)&(t<start)&act;right=(t>end)&(t<=end+.35)&act;inside=(t>=start+.02)&(t<=end-.02)
  if left.sum()<5 or right.sum()<5 or inside.sum()<4:continue
  contrast=(np.median(db[left])+np.median(db[right]))/2-np.median(db[inside])
  if contrast<(8 if expert=='A' else 7):continue
  add('P02','停顿',start,end,{'gap_seconds':number(end-start),'contrast_db':number(contrast,2),'boundary_type':'不细分','waveform_gap':True},'实际低能量间隔位置；未推断重点、异常或紧张，需回听排除剪辑和换人。',pause=True)
 # Stress: locate a source-matched machine word and require real prominence evidence.
 smooth=gaussian_filter1d(db,2 if expert=='A' else 3)
 peaks,_=find_peaks(smooth,distance=45 if expert=='A' else 60,prominence=4 if expert=='A' else 4.5)
 used=set()
 for k in peaks:
  centre=t[k]
  if not act[k]:continue
  sentence=next((s for s in sentences if s['start']<=centre<s['end']),None)
  if not sentence:continue
  ws=[w for w in sentence['aligned_words'] if w['start']-.03<=centre<=w['end']+.03 and w.get('probability',0)>=.70]
  if not ws:continue
  w=min(ws,key=lambda w:abs((w['start']+w['end'])/2-centre));key=(w['source_cue'],w['source_startOffset'],w['source_endOffset'])
  if key in used:continue
  near=(t>=max(sentence['start'],centre-1))&(t<=min(sentence['end'],centre+1))&act
  core=(t>=w['start'])&(t<=w['end'])&act
  if near.sum()<20 or core.sum()<5:continue
  gain=float(np.percentile(db[core],75)-np.median(db[near]))
  pitchcore=f0[valid&(pt>=w['start'])&(pt<=w['end'])];pitchnear=f0[valid&(pt>=centre-1)&(pt<=centre+1)]
  pd=abs(12*np.log2(np.median(pitchcore)/np.median(pitchnear))) if len(pitchcore)>3 and len(pitchnear)>10 else 0
  if gain<(5 if expert=='A' else 6) or pd<.8:continue
  used.add(key)
  add('P03','重音',w['start'],w['end'],{'difference_db':number(gain,2),'pitch_semitone_difference':number(pd,2),'machine_word':w['word'],
   'word_probability':w['probability'],'word_boundary_status':'同轨机器估计，非强制对齐','original_text_matched':True},'局部发音相对邻近语音突出；只标重音，不细分功能，不认定意图。',sentence)
 # Intonation: real local rising/falling runs; both may occur in one sentence.
 for sentence in sentences:
  pm=(pt>=sentence['start'])&(pt<=sentence['end'])&valid
  if pm.sum()<30:continue
  bins=[]
  step=.20 if expert=='A' else .25
  for a in np.arange(sentence['start'],sentence['end'],step):
   q=(pt>=a)&(pt<min(a+step,sentence['end']))&valid
   bins.append((float(a),min(float(a+step),sentence['end']),float(np.median(12*np.log2(f0[q]/100))) if q.sum()>=5 else None))
  if len(bins)<3:continue
  events=[];run=None
  for left,right in zip(bins,bins[1:]):
   if left[2] is None or right[2] is None:
    if run:events.append(run);run=None
    continue
   delta=right[2]-left[2];direction=1 if delta>=(.30 if expert=='A' else .45) else -1 if delta<=(-.30 if expert=='A' else -.45) else 0
   if not direction:
    if run:events.append(run);run=None
    continue
   if run and run['sign']==direction:run.update(end=right[1],last=right[2])
   else:
    if run:events.append(run)
    run={'start':left[0],'end':right[1],'first':left[2],'last':right[2],'sign':direction}
  if run:events.append(run)
  emitted=0
  for e in events:
   delta=e['last']-e['first'];mask=(pt>=e['start'])&(pt<=e['end']);good=mask&valid
   if abs(delta)<(2 if expert=='A' else 2.4) or e['end']-e['start']<.35 or good.sum()/max(mask.sum(),1)<.55:continue
   add('P04','语调上扬' if delta>0 else '语调下降',e['start'],e['end'],{'delta_semitones':number(delta,2),'start_hz':number(100*2**(e['first']/12),1),
     'end_hz':number(100*2**(e['last']/12),1),'voiced_fraction':number(good.sum()/max(mask.sum(),1)), 'local_direction_in_sentence':True,'same_sentence_can_have_both':True},'句内这一局部音高'+('上扬' if delta>0 else '下降')+'；并存方向分别标，不再使用起伏变化。',sentence)
   emitted+=1
  z=12*np.log2(f0[pm]/100)
  if not emitted and np.percentile(z,90)-np.percentile(z,10)<=2 and pm.sum()/max(1,((pt>=sentence['start'])&(pt<=sentence['end'])).sum())>.55:
   add('P04','语调平直',sentence['start'],sentence['end'],{'p90_p10_range_semitones':number(np.percentile(z,90)-np.percentile(z,10),2)},'可测有声范围音高变化较小；没有升降命中本身不等于平直。',sentence,True)
 # Volume: local active-speech digital level relative to this video's active-speech median.
 voice_db=db[act];base=float(np.median(voice_db)) if len(voice_db) else None
 if base is not None:
  for sentence in sentences:
   chunks=[]
   for a in np.arange(sentence['start'],sentence['end'],1.5):
    end=min(sentence['end'],a+1.5);mask=(t>=a)&(t<end)&act
    if mask.sum()<25:continue
    value=float(np.median(db[mask]));difference=value-base;limit=4 if expert=='A' else 5
    label='音量大' if difference>limit else '音量小' if difference<-limit else '正常音量'
    if chunks and chunks[-1]['label']==label:chunks[-1]['end']=end;chunks[-1]['values'].append(value)
    else:chunks.append({'start':a,'end':end,'label':label,'values':[value]})
   for w in chunks:
    value=float(np.median(w['values']))
    add('P05',w['label'],w['start'],w['end'],{'median_dbfs':number(value,2),'baseline_rate_dbfs':number(base,2),'difference_db':number(value-base,2),
       'baseline_scope':'本条视频所有可辨语音活动帧电平中位数','unit':'相对数字电平，非绝对声压/可闻性','comparison_threshold_db':4 if expert=='A' else 5},'按本视频语音电平相对比较；需原声排除混音和自动增益，不等同好坏或可懂度。',sentence)
 dims={dim:{'status':'新量规声学候选，待听辨','candidate_count':sum(a['dimension']==dim for a in anns)} for dim in ['P01','P02','P03','P04','P05']}
 return {'audio_sha256':entry['sha256'],'analysed_duration':dur,'dimensions':dims,'annotations':anns,'observations':observations,
   'rubric_version':VERSION,'sentence_count':len(sentences),'rate_baseline':{u:{'units':sum(w['token_count'] for w in ws),'scope':'本条视频全部语句含短句，活动时间去重','method':'各语句的原文单位数相加；覆盖声学活动时间取并集'} for u,ws in baseline_units.items()},
   'limitations':['实际波形测量；未进行人类听辨。','语句边界及词对应为机器提议，尤其中文和错识字幕待校对。','未分离音乐、不同讲者、剪辑或自动增益。']}

def main():
 index=load(ROOT/'音频索引.json')['videos'];pack=load(BASE/'全库逐字稿/电梯演讲字幕库.json')['videos'];sentences={}
 for id,v in index.items():
  if v['status']!='available':continue
  wp=load(ROOT/'机器词时刻'/f'{id}.json');assert wp['audio_sha256']==v['sha256']
  sentences[id]=sentence_units(id,pack[id]['segments'],wp,v['duration'])
 dump(ROOT/'副语言完整语句.json',{'version':VERSION,'videos':sentences,'method':'保留原字幕，按句末标点及同轨ASR词序/间隔提议完整语句；机器句界待校对'})
 outputs={}
 for expert in ['A','B']:
  target=ROOT/f'专家{expert}_标注_修订版.json';result=load(target) if target.exists() else {'expert':expert,'rubric_version':VERSION,'videos':{}}
  result['rubric_version']=VERSION
  result['method']={'rule_version':VERSION,'type':'原独立专家'+expert+'声学方法按用户新口径统一重算（主agent实施，非新一轮独立人类评定）','speed':'完整语句/本视频整体活动期单位数基线；句内变化另记','pauses_stress':'不细分','intonation':'真实F0局部升降，允许同一句双标签，不把起伏机械拆分','volume':'本视频活动语音电平基线','thresholds_validated':False}
  for id,v in sorted(index.items()):
   if v['status']!='available':continue
   fingerprint=hashlib.sha256(json.dumps({'audio':v['sha256'],'sentences':sentences[id],'version':VERSION},ensure_ascii=False,sort_keys=True).encode()).hexdigest()
   if result['videos'].get(id,{}).get('fingerprint')==fingerprint:continue
   started=time.monotonic();out=analyse(expert,id,v,pack[id],sentences[id]);out['fingerprint']=fingerprint;result['videos'][id]=out
   dump(target,result);print(expert,id,len(out['annotations']),round(time.monotonic()-started,1),flush=True)
  result['reviewed_ids']=sorted(result['videos']);result['statistics']={'videos':len(result['videos']),'annotations':sum(len(v['annotations']) for v in result['videos'].values()),'labels':dict(collections.Counter(a['label'] for v in result['videos'].values() for a in v['annotations']))};dump(target,result);outputs[expert]=result['statistics'];print(expert,json.dumps(result['statistics'],ensure_ascii=False),flush=True)
if __name__=='__main__':main()
