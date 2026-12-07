#!/usr/bin/env python3
"""专家A的独立声学候选扫描；不假称人工听辨，不把声学特征直接当质量结论。"""
from __future__ import annotations
import argparse,collections,datetime,hashlib,json,math,re,sys,time
from pathlib import Path
BASE=Path(__file__).resolve().parent
PROJECT=BASE.parent
sys.path.insert(0,str(PROJECT/'temp/caption-runtime'))
import numpy as np
import soundfile as sf
import parselmouth
from scipy.signal import find_peaks
from faster_whisper.vad import get_speech_timestamps,VadOptions

ROOT=BASE/'全库逐字稿/副语言复核'
INDEX=ROOT/'音频索引.json'
OUT=ROOT/'专家A_标注.json'
SR=16000
METHOD={
 'role':'专家A：独立AI声学候选检测；未进行人类听辨，未读取专家B方法/结果',
 'scope':'对当前117条中可得的完整音轨逐帧扫描。静默、音高及电平的事件全量保留；词级/听觉/语境证据不足的维度不冒充完成。',
 'audio':'共享音频索引中的16kHz单声道WAV，保存SHA256；未进行音乐/人声分离或说话人分离。',
 'speech_activity':'Silero VAD，threshold=0.58，min_silence=140ms，pad=0；仅声学活动候选，不证明全为目标讲者。',
 'P01':'以完整字幕句段聚为约10秒、6–18秒可比窗。滚动字幕逐词去重；英语词/中文汉字分开计数，除以实际VAD活动秒数；同片稳健中位数为比较基线。低于0.78/高于1.28为慢/快候选，相邻同口径变化比≥1.35为快慢变化候选。不能排除换人，不作理解难易评分。',
 'P02':'扫描相邻VAD活动间隔0.25–2.5秒，间隔电平较两侧至少低8dB且非音乐字幕窗；只有字幕标点边界在0.55秒内才候选句间停顿。无标点只留未定类静默事件；不自动重点/异常停顿。填充词仅列待听辨文本线索，不从字幕伪造词界。',
 'P03':'扫描50ms电平平滑的局部峰，较两侧0.4–1.2秒背景突出≥5dB，记录F0对比。由于没有强制对齐词界且未听辨，只留未定类声学突出事件，不能确定关键词/对比重读、无明显重读或重读错位。',
 'machine_words':'可用时增量读取同音轨hash的真实ASR机器估计词时刻，仅接受概率≥.70且原字幕邻近文本有同词者；用于填充词候选和未定类突出峰定位，不称强制对齐或真实词界。',
 'P04':'Praat to_pitch_ac，10ms步长、75–500Hz、voicing_threshold=.60；要求局部连续窗口1.2–5秒，有声比例≥.65，中位相关强度≥.70。滑动3秒窗、步长2秒；半音首尾中位数差≥2为方向候选，≤.7且90–10百分位跨度≤2为平直，非单调升降且局部跨度≥4为起伏候选；检测音乐/换人未完全排除。',
 'P05':'30ms RMS/10ms hop dBFS，不作响度/可懂度替代。6秒窗按Praat有声帧取每秒电平中位，至少4个可比秒窗、相邻秒范围≥7dB且至少两次≥3.5dB跳变，候选忽大忽小；另需范围超过本片可比窗第80百分位（最低7dB）。无法排除混音/剪辑/自动增益。清晰可闻、音量不足和强调意图需要实际回听/条件记录，未确定标注。',
 'threshold_status':'所有阈值是本次定位候选的可复现操作参数，未经有效性验证，不是rubric权重、及格线或质量分数。',
 'timing':'候选区间来自音频采样/VAD/F0测量；quote只取覆盖字幕，不是词级对齐。',
 'evaluation':'没有人类独立编码或听众可理解性评价，不能报告信度、训练效果或讲者意图。'
}

def r(x,n=4):
 if isinstance(x,(np.floating,float)):return round(float(x),n) if math.isfinite(x) else None
 return x
def jd(path,data):
 path.parent.mkdir(parents=True,exist_ok=True);p=path.with_suffix('.tmp');p.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');p.replace(path)
def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def overlap_seconds(a,b,intervals):return sum(max(0,min(b,z)-max(a,y)) for y,z in intervals)
def union(intervals):
 out=[]
 for a,b in sorted(intervals):
  if out and a<=out[-1][1]:out[-1][1]=max(out[-1][1],b)
  else:out.append([a,b])
 return out
def clip_stats(times,values,a,b):
 z=np.asarray(values)[(times>=a)&(times<b)];z=z[np.isfinite(z)]
 return z
def text_tokens(text):
 text=re.sub(r'\[[^\]]*\]|<[^>]*>|>>',' ',text)
 return re.findall(r"[A-Za-zÀ-ÿ]+(?:['’\-][A-Za-zÀ-ÿ]+)*|\d+(?:[.,]\d+)*|[\u3400-\u9fff]",text.lower())
def dedup_tokens(segs):
 previous=[];out=[]
 for s in segs:
  t=text_tokens(s['text']);n=0
  for k in range(min(len(previous),len(t),25),0,-1):
   if previous[-k:]==t[:k]:n=k;break
  out.extend(t[n:]);previous=t
 return out
def nearby_text(segs,a,b):
 return ' '.join(s['text'] for s in segs if s['start']<b and s['end']>a)
def special_audio_window(segs,a,b):
 return any(re.search(r'\[(?:music|applause|clapping)\]',s['text'],re.I) and s['start']<b and s['end']>a for s in segs)

def machine_word_observations(id,video,segs):
 """Use actual ASR estimates only when audio hashes and local source words agree."""
 path=ROOT/'机器词时刻'/f'{id}.json'
 if not path.exists():return
 wordpack=read(path)
 video['undetermined_events']['P02']=[x for x in video['undetermined_events'].get('P02',[]) if not x.get('word_estimate')]
 for event in video['undetermined_events'].get('P03',[]):
  event.pop('word_estimate',None)
  event['reason']=event['reason'].split(' 该峰落在ASR机器估计词时段')[0]
 video['annotations']=[a for a in video['annotations'] if not a.get('word_estimate')]
 if wordpack.get('audio_sha256')!=video['audio_sha256']:
  video['dimensions']['P03']['word_estimate_status']='现有词时刻对应不同音轨hash，不使用';return
 words=[]
 for w in wordpack.get('words',[]):
  if isinstance(w,list):a,b,text,prob=w
  else:a,b,text,prob=w.get('start'),w.get('end'),w.get('word'),w.get('probability',0)
  if a is None or b is None or not 0<=a<b<=video['analysed_duration']+.001:continue
  token=text_tokens(str(text))
  if not token:continue
  local=text_tokens(nearby_text(segs,max(0,a-1.2),min(video['analysed_duration'],b+1.2)))
  normalized=token[0];exact=normalized in local
  if prob>=.70 and exact:words.append({'start':float(a),'end':float(b),'word':str(text).strip(),'probability':float(prob),'normalized':normalized})
 for w in words:
  if w['normalized'] not in ['um','uh','erm','er','嗯','呃']:continue
  video['annotations'].append({'id':f'A-{id}-P02-word-{int(w["start"]*1000)}','video_id':id,'dimension':'P02','label':'填充停顿',
   'start':r(w['start'],3),'end':r(w['end'],3),'quote':w['word'],'status':'机器词形/时刻候选，待听辨','timing':'实际ASR机器估计词时刻，非强制对齐',
   'word_estimate':True,'evidence':{'audio_hash_matches':True,'model':wordpack.get('model'),'token_probability':r(w['probability']),'matches_original_subtitle_local_context':True},
   'comment':'同音轨ASR识别填充词且原字幕邻近文本相符；仍需回听确认词形/边界，不推断紧张。'})
 enriched=0
 for event in video['undetermined_events'].get('P03',[]):
  center=(event['start']+event['end'])/2
  matched=[w for w in words if w['start']-.04<=center<=w['end']+.04]
  if not matched:continue
  w=min(matched,key=lambda x:abs((x['start']+x['end'])/2-center))
  event['word_estimate']={'word':w['word'],'start':r(w['start'],3),'end':r(w['end'],3),'probability':r(w['probability']),'model':wordpack.get('model'),'status':'同轨机器估计，非强制对齐，未听辨'}
  event['reason']+=' 该峰落在ASR机器估计词时段，但语义关键词/对比关系仍未确认。';enriched+=1
 video['dimensions']['P03']['word_estimate_status']='同hash词时刻按概率≥.70且与原字幕局部文本一致筛选'
 video['dimensions']['P03']['accepted_word_estimates']=len(words);video['dimensions']['P03']['peaks_with_word_estimates']=enriched
 video['dimensions']['P02']['filler_candidate_count']=sum(a.get('word_estimate',False) for a in video['annotations'] if a['dimension']=='P02')
 video['word_estimate_file_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
 for dim in ['P01','P02','P03','P04','P05']:
  video['dimensions'][dim]['candidate_count']=sum(a['dimension']==dim for a in video['annotations'])
  video['dimensions'][dim]['undetermined_event_count']=len(video['undetermined_events'].get(dim,[]))
 video['annotations'].sort(key=lambda a:(a['start'],a['dimension'],a['end']))

def analyse(id,entry,tr):
 path=Path(entry.get('audio_path') or entry['path']);path=path if path.is_absolute() else PROJECT/path
 audio,sr=sf.read(path,dtype='float32');audio=audio.mean(axis=1) if audio.ndim>1 else audio
 if sr!=SR:raise ValueError(f'{id}: expected16k, actual{sr}')
 duration=len(audio)/sr;sha=hashlib.sha256(path.read_bytes()).hexdigest();segs=tr['segments'];annotations=[];undetermined=collections.defaultdict(list)
 # Analysis always decodes the file instead of trusting its name or index duration.
 raw=get_speech_timestamps(audio,VadOptions(threshold=.58,min_speech_duration_ms=180,min_silence_duration_ms=140,speech_pad_ms=0),sampling_rate=sr)
 speech=union([(x['start']/sr,x['end']/sr) for x in raw]);speech_secs=sum(b-a for a,b in speech)
 win=480;hop=160;padded=np.pad(audio,(0,max(0,win-len(audio))))
 framed=np.lib.stride_tricks.sliding_window_view(padded,win)[::hop]
 rms=np.sqrt(np.mean(framed.astype('float64')**2,axis=1)+1e-12);db=20*np.log10(rms+1e-12);times=np.arange(len(db))*hop/sr+win/(2*sr)
 sound=parselmouth.Sound(audio,sampling_frequency=sr)
 pitch=sound.to_pitch_ac(time_step=.01,pitch_floor=75,pitch_ceiling=500,voicing_threshold=.60,silence_threshold=.05,octave_cost=.02)
 pt=pitch.xs();freq=pitch.selected_array['frequency'];strength=pitch.selected_array['strength'];voiced=(freq>0)&(strength>=.60)
 st=np.full(len(freq),np.nan);st[voiced]=12*np.log2(freq[voiced]/100)
 def add(dim,label,a,b,evidence,comment):
  if not 0<=a<b<=duration+.0001:return
  annotations.append({'id':f'A-{id}-{dim}-{len(annotations)+1:04}','video_id':id,'dimension':dim,'label':label,'start':r(a,3),'end':r(b,3),
   'quote':nearby_text(segs,a,b),'status':'声学候选，未听辨确认','timing':'音频测量窗；非词界','evidence':evidence,'comment':comment})
 # All sentence activity windows are scanned, including those with no matching candidate.
 rate_windows=[];i=0
 while i<len(segs):
  start=float(segs[i]['start']);j=i
  while j+1<len(segs) and max(float(z['end']) for z in segs[i:j+1])-start<9 and float(segs[j+1]['start'])-start<16:j+=1
  end=min(duration,max(float(z['end']) for z in segs[i:j+1]));subset=segs[i:j+1]
  tokens=dedup_tokens(subset);cjk=sum(bool(re.fullmatch(r'[\u3400-\u9fff]',t)) for t in tokens)
  unit='汉字/活动分钟（不含静默；混合语种非汉字另计）' if cjk>len(tokens)*.35 else '字幕词/活动分钟（不含静默）'
  count=cjk if cjk>len(tokens)*.35 else len(tokens)
  voicedsec=overlap_seconds(start,end,speech);wall=end-start
  valid=6<=wall<=18 and voicedsec>=wall*.55 and count>=6 and not special_audio_window(subset,start,end)
  if valid:rate_windows.append({'start':start,'end':end,'units':count,'unit':unit,'speech_seconds':voicedsec,'wall_seconds':wall,'rate':count/voicedsec*60,'first_cue':i,'last_cue':j})
  i=j+1
 groups=collections.defaultdict(list)
 for x in rate_windows:groups[x['unit']].append(x)
 for unit,windows in groups.items():
  if len(windows)<3:continue
  baseline=float(np.median([x['rate'] for x in windows]));reference=min(windows,key=lambda x:abs(x['rate']-baseline))
  for x in windows:
   ratio=x['rate']/baseline;label='偏快' if ratio>=1.28 else '偏慢' if ratio<=.78 else None
   if label:add('P01',label,x['start'],x['end'],{'unit':unit,'count':x['units'],'speech_seconds':r(x['speech_seconds']),'rate':r(x['rate']),'baseline_rate':r(baseline),'ratio':r(ratio),'comparison_window':[r(reference['start']),r(reference['end'])],'speech_activity_included':True,'caption_count_not_word_alignment':True},'字幕锚定整段与VAD活动秒数比较；本片尚未完成说话人分离，可能受滚动字幕/换人影响，不能据此判断快慢妨碍理解。')
  for prev,x in zip(windows,windows[1:]):
   ratio=x['rate']/prev['rate'];delta=max(ratio,1/ratio)
   if x['start']-prev['end']<=1 and delta>=1.35:add('P01','快慢变化',prev['start'],x['end'],{'unit':unit,'comparison_windows':[[r(prev['start']),r(prev['end'])],[r(x['start']),r(x['end'])]],'rates':[r(prev['rate']),r(x['rate'])],'direction':'加速' if ratio>1 else '减速','rate_ratio':r(ratio),'caption_count_not_word_alignment':True},'相邻可比窗计数/实际活动时间不同的声学候选；还需确认同一讲者和完整发声。')
  # Stable segments are not omitted when all nearby rate windows are comparable.
  for k in range(0,len(windows)-1,2):
   pair=windows[k:k+2];rates=[z['rate'] for z in pair]
   if pair[1]['start']-pair[0]['end']<=1 and max(rates)/min(rates)<=1.12:add('P01','基本均匀',pair[0]['start'],pair[-1]['end'],{'unit':unit,'comparison_windows':[[r(z['start']),r(z['end'])] for z in pair],'rates':[r(z) for z in rates],'ratio':r(max(rates)/min(rates))},'两个相邻字幕锚定窗口的活动期话语速率接近；不是语流韵律或听众可跟随性的确认。')
 boundaries=[]
 for x in segs:
  if re.search(r'[.!?。！？,;，；:]\s*$',x['text']):boundaries.append((min(duration,float(x['end'])),x['text']))
 for left,right in zip(speech,speech[1:]):
  a,b=left[1],right[0]
  if not .25<=b-a<=2.5:continue
  gap=clip_stats(times,db,a+.03,b-.03);context=np.r_[clip_stats(times,db,max(left[0],a-.5),a),clip_stats(times,db,b,min(right[1],b+.5))]
  if not len(gap) or not len(context):continue
  contrast=float(np.percentile(context,65)-np.median(gap))
  if contrast<8 or special_audio_window(segs,a,b):continue
  nearest=min(boundaries,key=lambda z:abs(z[0]-(a+b)/2)) if boundaries else None
  ev={'gap_seconds':r(b-a),'gap_median_dbfs':r(np.median(gap)),'adjacent_65percentile_dbfs':r(np.percentile(context,65)),'contrast_db':r(contrast),'vad_window':[r(a),r(b)],'music_or_edit_not_fully_excluded':True}
  if nearest and abs(nearest[0]-(a+b)/2)<=.55:
   ev.update({'nearest_punctuation_cue_end':r(nearest[0]),'boundary_offset_seconds':r(nearest[0]-(a+b)/2)})
   add('P02','句间停顿',a,b,ev,'VAD间隔及相对低电平位于字幕标点边界附近，候选句/分句停顿；标点可能自动生成，需回听排除剪辑、音乐和换人。')
  else:undetermined['P02'].append({'start':r(a,3),'end':r(b,3),'type':'未定类低能量间隔','evidence':ev,'reason':'没有足够清晰的句/分句边界；不机械标成重点或异常停顿。'})
 # Scan energy prominence everywhere but never fake a word label without an aligned word.
 sm=np.convolve(db,np.ones(5)/5,mode='same');peaks,_=find_peaks(sm,distance=30,prominence=3)
 for idx in peaks:
  t=float(times[idx])
  if overlap_seconds(t-.08,t+.08,speech)<.12 or special_audio_window(segs,t-.15,t+.15):continue
  bg=np.r_[clip_stats(times,db,max(0,t-1.2),max(0,t-.4)),clip_stats(times,db,min(duration,t+.4),min(duration,t+1.2))]
  if len(bg)<20:continue
  delta=float(sm[idx]-np.median(bg))
  if delta<5:continue
  local=clip_stats(pt,st,t-.12,t+.12);neighbor=np.r_[clip_stats(pt,st,max(0,t-1),t-.25),clip_stats(pt,st,t+.25,min(duration,t+1))]
  undetermined['P03'].append({'start':r(max(0,t-.12),3),'end':r(min(duration,t+.12),3),'type':'未定类声学突出峰','evidence':{'peak_dbfs':r(sm[idx]),'surrounding_median_dbfs':r(np.median(bg)),'prominence_db':r(delta),'pitch_semitone_delta':r(np.median(local)-np.median(neighbor)) if len(local) and len(neighbor) else None},'reason':'可定位能量突出但无真实词界/听觉和语义焦点确认，不直接赋关键词重读或对比重读。'})
 for a in np.arange(0,max(0,duration-1.2),2):
  b=min(duration,a+3);mask=(pt>=a)&(pt<b);vv=voiced[mask];zz=st[mask];tt=pt[mask];strengths=strength[mask]
  if len(vv)<80 or vv.mean()<.65 or np.median(strengths[vv])<.70 or special_audio_window(segs,a,b):continue
  z=zz[vv];t=tt[vv]
  if len(z)<60:continue
  thirds=max(12,len(z)//4);startmed=float(np.median(z[:thirds]));endmed=float(np.median(z[-thirds:]));delta=endmed-startmed
  spread=float(np.percentile(z,90)-np.percentile(z,10));slope=float(np.polyfit(t,z,1)[0]);midmed=float(np.median(z[len(z)//3:2*len(z)//3]))
  octaves=int(np.sum(np.abs(np.diff(z))>9))
  if octaves>2:continue
  label=None
  if abs(delta)>=2 and abs(slope)>=.45 and np.sign(delta)==np.sign(slope):label='语调上扬' if delta>0 else '语调下降'
  elif abs(delta)<=.7 and spread<=2:label='语调平直'
  elif spread>=4 and ((midmed-startmed)*(endmed-midmed)<0) and min(abs(midmed-startmed),abs(endmed-midmed))>=1.2:label='起伏变化'
  if label:add('P04',label,a,b,{'analysis_window':[r(a),r(b)],'voiced_fraction':r(vv.mean()),'median_autocorrelation_strength':r(np.median(strengths[vv])),'start_hz':r(100*2**(startmed/12),1),'end_hz':r(100*2**(endmed/12),1),'delta_semitones':r(delta),'linear_slope_st_per_s':r(slope),'p90_p10_semitones':r(spread),'octave_jump_count':octaves},'Praat基频短窗候选；未听辨，未完全排除背景音乐、音区变化及换人，不代表完整句调。')
 volume_windows=[]
 for a in np.arange(0,max(0,duration-4),6):
  b=min(duration,a+6)
  if overlap_seconds(a,b,speech)<(b-a)*.65 or special_audio_window(segs,a,b):continue
  bins=[]
  for x in np.arange(a,b-.5,1):
   pm=(pt>=x)&(pt<min(b,x+1))&voiced
   if pm.sum()>=15:
    voice_db=np.interp(pt[pm],times,db);bins.append(float(np.median(voice_db)))
  if len(bins)<4:continue
  dynamic=max(bins)-min(bins);jumps=int(np.sum(np.abs(np.diff(bins))>=3.5))
  volume_windows.append({'start':a,'end':b,'bins':bins,'range':dynamic,'jumps':jumps})
 volume_baseline=float(np.percentile([w['range'] for w in volume_windows],80)) if volume_windows else 7
 for w in volume_windows:
  if w['range']>=max(7,volume_baseline) and w['jumps']>=2:add('P05','忽大忽小',w['start'],w['end'],{'one_second_voiced_median_dbfs':[r(x) for x in w['bins']],'range_db':r(w['range']),'track_p80_dynamic_range_db':r(volume_baseline),'adjacent_jumps_ge3_5db':w['jumps'],'comparison_only_voiced_frames':True},'连续有声帧电平多次变化的候选；未分离伴乐/剪辑/自动增益，不确定来自讲者音量，也不能据此判断可闻性。')
 dims={d:{'status':'已扫描声学候选；未完成听觉确认','candidate_count':sum(a['dimension']==d for a in annotations),'undetermined_event_count':len(undetermined[d])} for d in ['P01','P02','P03','P04','P05']}
 dims['P01'].update({'comparable_windows':len(rate_windows),'unit_types':list(groups),'speaker_diarization':'未完成；同讲者假设待验证','unclaimed_labels':[] if len(rate_windows)>=3 else ['偏快','偏慢','基本均匀','快慢变化']})
 dims['P02'].update({'speech_intervals':len(speech),'fillers_text_only':[{'firstSegment':i,'quote':s['text']} for i,s in enumerate(segs) if re.search(r'\b(?:um|uh|erm|er)\b|嗯|呃',s['text'],re.I)],'unclaimed_labels':['重点停顿','填充停顿','异常停顿'],'note':'填充词仅为字幕待回听线索，不作为已声学确认的填充停顿。'})
 dims['P03'].update({'status':'仅记录未定类声学突出；无词级对齐和听辨，rubric标签不可确定','unclaimed_labels':['关键词重读','对比重读','无明显重读','重读错位']})
 dims['P04'].update({'pitch_total_frames':len(pt),'accepted_voiced_frames':int(voiced.sum()),'pitch_range_hz':[75,500]})
 dims['P05'].update({'status':'电平变化候选；听觉可闻性/强调意图不可判定','unclaimed_labels':['清晰可闻','音量不足','强调增大'],'whole_track_rms_dbfs':r(20*np.log10(np.sqrt(np.mean(audio.astype('float64')**2))+1e-12)),'clipped_sample_fraction':r(float(np.mean(np.abs(audio)>=.999)),6)})
 annotations.sort(key=lambda a:(a['start'],a['dimension'],a['end']))
 return {'video_id':id,'audio_sha256':sha,'index_sha256':entry.get('sha256'),'hash_matches_index':sha==entry.get('sha256'),
  'analysed_duration':r(duration,6),'sample_rate':sr,'channels':1,'speech_activity_seconds':r(speech_secs,3),'dimensions':dims,'annotations':annotations,
  'undetermined_events':dict(undetermined),'limitations':['AI实际声学分析，未进行人类听辨。','未分离背景音乐、不同讲者和剪辑/自动增益，全部标签为候选。','字幕可能错识或滚动重叠，P01计数并非强制对齐结果；不评学习效果或听众理解。']}

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--ids',default='');parser.add_argument('--force',action='store_true');parser.add_argument('--word-only',action='store_true');args=parser.parse_args()
 ROOT.mkdir(parents=True,exist_ok=True);tr=read(BASE/'全库逐字稿/电梯演讲字幕库.json')['videos'];idx=read(INDEX)
 result=read(OUT) if OUT.exists() and not args.force else {'schema':'pitch-paralanguage-expert-v1','expert':'A','method':METHOD,'reviewed_ids':[],'videos':{},'failures':{}}
 result['method']=METHOD;chosen=set(args.ids.split(',')) if args.ids else None
 for id,entry in sorted(idx['videos'].items()):
  if id not in tr or entry.get('status')!='available' or chosen and id not in chosen:continue
  if id in result['videos'] and result['videos'][id].get('index_sha256')==entry.get('sha256') and not args.force:
   machine_word_observations(id,result['videos'][id],tr[id]['segments']);continue
  start=time.monotonic()
  try:
   result['videos'][id]=analyse(id,entry,tr[id]);machine_word_observations(id,result['videos'][id],tr[id]['segments']);result['failures'].pop(id,None);print(id,'完成',len(result['videos'][id]['annotations']),'候选',r(time.monotonic()-start,1),'秒',flush=True)
  except Exception as e:result['failures'][id]=type(e).__name__+': '+str(e);print(id,'失败',result['failures'][id],flush=True)
  result['reviewed_ids']=sorted(result['videos']);result['updated_at']=datetime.datetime.now().astimezone().isoformat();jd(OUT,result)
 result['index_collection_complete']=idx.get('collection_complete',False);result['reviewed_ids']=sorted(result['videos']);result['unavailable_ids']=[id for id in tr if id not in result['videos']]
 result['statistics']={'videos':len(result['videos']),'annotations':sum(len(v['annotations']) for v in result['videos'].values()),'dimensions':dict(collections.Counter(a['dimension'] for v in result['videos'].values() for a in v['annotations'])),'labels':dict(collections.Counter(a['label'] for v in result['videos'].values() for a in v['annotations'])),'undetermined_events':sum(sum(map(len,v['undetermined_events'].values())) for v in result['videos'].values()),'tracks_with_same_hash_machine_words':sum(bool(v.get('word_estimate_file_sha256')) for v in result['videos'].values()),'peaks_with_machine_word_estimates':sum(v['dimensions']['P03'].get('peaks_with_word_estimates',0) for v in result['videos'].values())};jd(OUT,result)
 (ROOT/'专家A_方法.md').write_text('# 专家A独立副语言声学分析\n\n'+'\n\n'.join('**'+k+'**：'+v for k,v in METHOD.items())+'\n\n已处理'+str(len(result['videos']))+'条音轨。所有结果是基于实际波形的定位候选，未虚构人工听辨；P03和P05中的不可判定项目没有强行标完。\n',encoding='utf-8')
 print(json.dumps(result['statistics'],ensure_ascii=False),flush=True)

if __name__=='__main__':main()
