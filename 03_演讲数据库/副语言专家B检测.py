#!/usr/bin/env python3
"""专家 B：独立、可恢复的 Praat/包络声学候选检测。无跨专家输入。"""
from __future__ import annotations
import argparse, hashlib, importlib.metadata, json, math, os, re, sys, time
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'temp/caption-runtime'))
import numpy as np
import parselmouth
import soundfile as sf
from scipy.ndimage import gaussian_filter1d, median_filter, binary_closing, binary_opening
from scipy.signal import butter, sosfiltfilt, find_peaks
from scipy.stats import theilslopes

BASE = ROOT / '03_演讲数据库'
OUT = BASE / '全库逐字稿/副语言复核'
INDEX = OUT / '音频索引.json'
RESULT = OUT / '专家B_标注.json'
VERSION = 'B-praat-envelope-1.1.1'
HOP = .01
FRAME = .03

def load(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))

def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def rnd(x, n=4):
    return round(float(x), n) if np.isfinite(x) else None

def runs(mask):
    a = np.r_[False, mask, False].astype(np.int8)
    return list(zip(np.flatnonzero(np.diff(a) == 1), np.flatnonzero(np.diff(a) == -1)))

def atomic(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    q = p.with_suffix(p.suffix + '.tmp-b')
    q.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    q.replace(p)

def read_sources():
    html = (BASE / 'Pitch_Atlas_真实演讲视频库_v2.html').read_text(encoding='utf-8')
    rubric = json.loads(re.search(r'<script id="rubric-data"[^>]*>(.*?)</script>', html, re.S)[1])
    definitions = json.loads(re.search(r'const definitions=(\{.*?\});', html, re.S)[1])
    dataset = json.loads(re.search(r'<script id="dataset"[^>]*>(.*?)</script>', html, re.S)[1])
    transcripts = load(BASE / '全库逐字稿/电梯演讲字幕库.json')['videos']
    return {r['编号']:r for r in dataset}, transcripts, {r['id']:r for r in rubric if r['id'].startswith('P')}, {k:v for k,v in definitions.items() if k.startswith('P')}

def get_segments(transcript, dur):
    good, excluded = [], []
    for i, s in enumerate(transcript.get('segments', [])):
        start, end = max(0., float(s['start'])), min(dur, float(s['end']))
        if end <= start:
            continue
        x = dict(s, start=start, end=end, segment_index=i)
        (excluded if re.search(r'\[(?:[^\]]*(?:music|applause|laughter|音乐|掌声)[^\]]*)\]', s['text'], re.I) else good).append(x)
    return good, excluded

def features(audio, sr, segments, exclusions):
    # 带通包络独立于音高估计；响度仍使用原始数字幅度。
    band = sosfiltfilt(butter(4, [200, min(3800, sr*.43)], fs=sr, btype='bandpass', output='sos'), audio)
    hop, frame = int(sr*HOP), int(sr*FRAME)
    def rms_frames(y):
        e = np.r_[0., np.cumsum(y*y)]
        start = np.arange(0, max(1, len(y)-frame+1), hop)
        end = np.minimum(start+frame, len(y))
        return np.sqrt(np.maximum((e[end]-e[start])/(end-start), 1e-14)), (start+end)/2/sr
    envelope, t = rms_frames(band)
    raw, _ = rms_frames(audio)
    db = 20*np.log10(envelope+1e-12)
    rawdb = 20*np.log10(raw+1e-12)
    speech = np.zeros(len(t), bool)
    for s in segments:
        speech |= (t >= s['start']) & (t <= s['end'])
    for s in exclusions:
        speech &= ~((t >= s['start']) & (t <= s['end']))
    db = gaussian_filter1d(db, 1.)
    inside = db[speech]
    threshold = max(float(np.percentile(inside, 20)+3), float(np.percentile(inside, 80)-24)) if len(inside) else -45.
    activity = db > threshold
    # 仅为活动估计，不声称独立VAD或发声真值；保留0.15秒以上静默。
    activity = binary_closing(activity, structure=np.ones(11))
    activity = binary_opening(activity, structure=np.ones(5))
    snd = parselmouth.Sound(audio, sampling_frequency=sr)
    pitch = snd.to_pitch_ac(time_step=HOP, pitch_floor=65, pitch_ceiling=500, voicing_threshold=.55, octave_cost=.01, octave_jump_cost=.45, very_accurate=True)
    pt = pitch.xs()
    f0 = pitch.selected_array['frequency']
    strength = pitch.selected_array['strength']
    hnr = snd.to_harmonicity_ac(time_step=HOP, minimum_pitch=65, silence_threshold=.1, periods_per_window=3.)
    ht, hv = hnr.xs(), hnr.values[0]
    hn = np.interp(pt, ht, hv, left=-200, right=-200)
    spectral_env = gaussian_filter1d(envelope, 2.)
    peaks, _ = find_peaks(spectral_env, distance=round(.13/HOP), prominence=max(1e-5, float(np.percentile(envelope[speech], 80))*.15) if speech.any() else .005)
    peaks = peaks[speech[peaks] & activity[peaks]]
    return dict(t=t, db=db, rawdb=rawdb, threshold=threshold, speech=speech, activity=activity, pt=pt, f0=f0, strength=strength, hnr=hn, peaks=peaks)

def analyse(vid, item, transcript, rubric):
    p = Path(item.get('audio_path') or item['path'])
    if not p.is_absolute(): p = ROOT/p
    actual_sha = sha(p)
    if actual_sha != item.get('sha256'): raise ValueError('音轨SHA256与索引不符，停止本条')
    audio, sr = sf.read(p, dtype='float64', always_2d=True)
    audio = audio.mean(axis=1)
    dur = len(audio)/sr
    segments, exclusions = get_segments(transcript, dur)
    f = features(audio, sr, segments, exclusions)
    t, db, rawdb, act = f['t'], f['db'], f['rawdb'], f['activity']
    pt, f0, strength, hnr = f['pt'], f['f0'], f['strength'], f['hnr']
    reliable = (f0 > 0) & (strength >= .7) & (hnr >= 6)
    anns, obs, windows = [], [], []
    def annotation(dim, label, start, end, evidence, comment, segment_ids=None):
        if label not in rubric[dim]['labels']: raise ValueError('rubric之外标签')
        start, end = max(0., start), min(dur, end)
        if end <= start: return
        related = [s for s in segments if s['end'] > start and s['start'] < end]
        relation='测量窗相交句段'
        if not related:
            previous=[s for s in segments if s['end']<=start]
            following=[s for s in segments if s['start']>=end]
            related=previous[-1:]+following[:1]
            relation='静默区前后语句上下文，非静默区内有词'
        anns.append(dict(id=f'{vid}-B-{len(anns)+1:04d}', video_id=vid, dimension=dim, label=label, start=rnd(start,3), end=rnd(end,3), status='声学候选，待原声复核', audio_sha256=actual_sha, text_range={'level':'句段关联，非词级对齐','relationship':relation,'segment_indices':segment_ids if segment_ids is not None else [s['segment_index'] for s in related], 'text':' '.join(s['text'] for s in related)}, evidence=evidence, comment=comment))
    def observation(dim, start, end, finding, evidence):
        obs.append(dict(dimension=dim, start=rnd(max(0.,start),3), end=rnd(min(dur,end),3), finding=finding, evidence=evidence, audio_sha256=actual_sha, status='未映射rubric标签，证据不足'))
    # 速度：仅在无字幕交叠的真实连续句段窗中计数；分母为包络活动时长。
    overlaps = sum(segments[i]['start'] < segments[i-1]['end']-.05 for i in range(1,len(segments)))
    for i,s in enumerate(segments):
        if (i and s['start'] < segments[i-1]['end']-.05) or (i+1<len(segments) and segments[i+1]['start'] < s['end']-.05): continue
        a,b = s['start'],s['end']
        if not 3 <= b-a <= 20: continue
        text=s['text']; han=re.findall(r'[\u3400-\u9fff]',text); latin=re.findall(r"[A-Za-z]+(?:['’][A-Za-z]+)?",text)
        if han and not latin: unit,count='汉字（近似音节，未含多音节字母数字）',len(han)
        elif latin and not han: unit,count='字幕正字词（非声学音节）',len(latin)
        else: continue
        mask=(t>=a)&(t<=b)
        active=float(np.count_nonzero(mask&act)*HOP)
        if count<6 or active<2 or active/(b-a)<.45: continue
        peaks=int(np.count_nonzero((t[f['peaks']]>=a)&(t[f['peaks']]<=b)))
        windows.append(dict(start=a,end=b,unit=unit,count=count,active=active,rate=count/active,wall_rate=count/(b-a),envelope_peak_density=peaks/active,segment_index=s['segment_index']))
    for w in windows:
        comp=[z for z in windows if z is not w and z['unit']==w['unit'] and abs((z['start']+z['end'])/2-(w['start']+w['end'])/2)<=40]
        if len(comp)<3: continue
        rates=np.array([z['rate'] for z in comp]); base=float(np.median(rates)); mad=float(np.median(np.abs(rates-base)))
        ratio=w['rate']/base; delta=abs(w['rate']-base)
        evidence=dict(count_unit=w['unit'],subtitle_count=w['count'],activity_seconds=rnd(w['active']),rate_per_activity_minute=rnd(w['rate']*60,2),rate_including_pauses_per_minute=rnd(w['wall_rate']*60,2),envelope_peaks_per_activity_second=rnd(w['envelope_peak_density']),baseline={'scope':'同一录音±40秒可比较句段；讲者一致性未人工确认','windows':[[rnd(z['start'],3),rnd(z['end'],3)] for z in comp],'median_per_activity_minute':rnd(base*60,2),'MAD_per_activity_minute':rnd(mad*60,2)},ratio_to_baseline=rnd(ratio),confidence={'level':'低','reason':'字幕未经逐词校对；包络活动不等于真实发声；同讲者假设待核实'})
        if ratio>=1.3 and delta>max(.4,2.5*mad): label='偏快'
        elif ratio<=.77 and delta>max(.4,2.5*mad): label='偏慢'
        else: continue
        annotation('P01',label,w['start'],w['end'],evidence,'片段相对速度候选。阈值仅用于筛选复核位置，不代表可理解性或质量。')
    for left,right in zip(windows,windows[1:]):
        if left['unit']!=right['unit'] or not -.05<=right['start']-left['end']<=1.5: continue
        ratio=right['rate']/left['rate']
        if max(ratio,1/ratio)<1.45 or abs(right['rate']-left['rate'])<.65: continue
        annotation('P01','快慢变化',left['start'],right['end'],{'count_unit':left['unit'],'comparison_windows':[{k:rnd(w[k]) if isinstance(w[k],float) else w[k] for k in ['start','end','count','active','rate','wall_rate']} for w in [left,right]],'direction':'加速' if ratio>1 else '减速','rate_ratio':rnd(ratio),'confidence':{'level':'低','reason':'连续字幕窗的相对变化；同讲者和字幕完整性待核实'}},'活动时长不含低能量间隔；不是语速适宜性评价。')
    for i in range(0,max(0,len(windows)-2),3):
        group=windows[i:i+3]
        if len({w['unit'] for w in group})!=1 or any(not -.05<=b['start']-a['end']<=1.5 for a,b in zip(group,group[1:])): continue
        rates=[w['rate'] for w in group]
        if max(rates)/min(rates)>1.2: continue
        annotation('P01','基本均匀',group[0]['start'],group[-1]['end'],{'count_unit':group[0]['unit'],'comparison_windows':[{k:rnd(w[k]) if isinstance(w[k],float) else w[k] for k in ['start','end','count','active','rate','wall_rate']} for w in group],'max_min_ratio':rnd(max(rates)/min(rates)),'confidence':{'level':'低','reason':'三个连续可比字幕段的代理速度接近；同讲者和字幕准确性待核实'}},'限定比较窗内的相对均匀候选，不评价适宜性，也不推断整段演讲单调。')
    # 每个低能量间隔均记录；只在真实字幕句界邻域提供句间停顿候选。
    speech_start=min([s['start'] for s in segments],default=0.); speech_end=max([s['end'] for s in segments],default=dur)
    for a,b in runs(~act):
        start,end=float(t[a]-.015),float(t[min(b-1,len(t)-1)]+.015)
        if not .18<=end-start<=3 or start<speech_start or end>speech_end: continue
        prev=(pt>=start-.35)&(pt<start); nxt=(pt>end)&(pt<=end+.35)
        if np.count_nonzero(reliable&prev)<5 or np.count_nonzero(reliable&nxt)<5: continue
        bound=[s for s in segments if re.search(r'[.!?。！？]["\'”’]?\s*$',s['text']) and abs(s['end']-(start+end)/2)<=.65]
        evidence={'interval_seconds':rnd(end-start),'bandpass_median_dbfs':rnd(np.median(db[a:b]),2),'activity_threshold_dbfs':rnd(f['threshold'],2),'preceding_window':[rnd(max(0,start-.35),3),rnd(start,3)],'following_window':[rnd(end,3),rnd(min(dur,end+.35),3)],'flanking_reliable_pitch_frames':[int(np.count_nonzero(reliable&prev)),int(np.count_nonzero(reliable&nxt))],'confidence':{'level':'低','reason':'低能量间隔候选；未听辨，呼吸/设备/剪辑/混音未排除'}}
        if bound:
            evidence['subtitle_boundary']=[{'segment_index':s['segment_index'],'end':s['end'],'text':s['text']} for s in bound]
            annotation('P02','句间停顿',start,end,evidence,'波形低能量区邻近有标点句界；句段字幕时间不是词界。功能和自然程度不判定。')
        else: observation('P02',start,end,'检测到两侧有周期语音的低能量间隔；不足以区分句间/重点/异常停顿',evidence)
    # F0：固定1.6秒声学窗，不将其冒充完整语句。所有命中窗保留。
    valid_global=f0[reliable]
    global_f0=float(np.median(valid_global)) if len(valid_global) else 150.
    for start in np.arange(0,max(0,dur-.8),1.6):
        end=min(dur,start+1.6); mask=(pt>=start)&(pt<end)
        ii=np.flatnonzero(mask&reliable)
        if len(ii)<40 or len(ii)/max(1,np.count_nonzero(mask))<.5: continue
        tt=pt[ii]; ff=f0[ii]
        covered=np.interp(tt,t,f['speech'].astype(float))>.5
        if np.mean(covered)<.9: continue
        st=12*np.log2(ff/global_f0)
        med=median_filter(st,size=5,mode='nearest')
        jumps=np.abs(np.diff(st))
        if np.mean(jumps>5)>.08: continue
        early=med[tt<=tt[0]+.35]; late=med[tt>=tt[-1]-.35]
        change=float(np.median(late)-np.median(early))
        spread=float(np.percentile(med,90)-np.percentile(med,10))
        slope=float(theilslopes(med,tt)[0])
        bins=np.array([np.median(med[(tt>=a)&(tt<a+.25)]) if np.any((tt>=a)&(tt<a+.25)) else np.nan for a in np.arange(tt[0],tt[-1],.25)])
        bb=bins[np.isfinite(bins)]; turns=np.diff(bb)
        rising=int(np.count_nonzero(turns>=1.2)); falling=int(np.count_nonzero(turns<=-1.2))
        if rising and falling and spread>=4.5: label='起伏变化'
        elif change>=2 and slope>=1: label='语调上扬'
        elif change<=-2 and slope<=-1: label='语调下降'
        elif spread<=2 and abs(change)<=1: label='语调平直'
        else: continue
        annotation('P04',label,float(tt[0]),float(tt[-1]),{'measurement_window':[rnd(start,3),rnd(end,3)],'early_window':[rnd(tt[0],3),rnd(min(tt[0]+.35,tt[-1]),3)],'late_window':[rnd(max(tt[0],tt[-1]-.35),3),rnd(tt[-1],3)],'early_f0_hz':rnd(global_f0*2**(np.median(early)/12),2),'late_f0_hz':rnd(global_f0*2**(np.median(late)/12),2),'delta_semitones':rnd(change,3),'theil_sen_slope_semitones_second':rnd(slope,3),'p90_p10_range_semitones':rnd(spread,3),'valid_frame_count':len(ii),'voiced_coverage':rnd(len(ii)/np.count_nonzero(mask)),'median_autocorrelation_strength':rnd(np.median(strength[ii])),'median_hnr_db':rnd(np.median(hnr[ii]),2),'rising_substeps':rising,'falling_substeps':falling,'baseline':{'recording_reliable_median_f0_hz':rnd(global_f0,2),'reference_is_same_speaker':'未通过分离或原声确认'},'confidence':{'level':'中（仅周期信号测量）；语音归属低','reason':'已排除字幕明示音乐；潜在伴乐/换人仍需原声排除'}},'固定短窗的真实F0趋势候选，不推断完整句调、意图或语调质量。')
    # 不用响度假造重音：仅存储邻域突出的声学位置。
    pr=(f0>0)&(strength>=.7)
    edb=np.interp(pt,t,rawdb)
    for k in find_peaks(gaussian_filter1d(edb,3),distance=65,prominence=4)[0]:
        a,b=max(0.,pt[k]-.15),min(dur,pt[k]+.15)
        local=(pt>=pt[k]-1)&(pt<=pt[k]+1)&pr
        centre=(pt>=a)&(pt<=b)&pr
        if np.count_nonzero(centre)<10 or np.count_nonzero(local)<35: continue
        gain=float(np.median(edb[centre])-np.median(edb[local]))
        if gain<4: continue
        observation('P03',a,b,'局部数字电平突出；没有可靠词级对齐，不能标关键词/对比重读',{'window_median_dbfs':rnd(np.median(edb[centre]),2),'comparison_window':[rnd(max(0.,pt[k]-1),3),rnd(min(dur,pt[k]+1),3)],'comparison_median_dbfs':rnd(np.median(edb[local]),2),'difference_db':rnd(gain,2),'centre_f0_median_hz':rnd(np.median(f0[centre]),2)})
    active_db=rawdb[act&f['speech']]
    if len(active_db):
        for start in np.arange(speech_start,speech_end,3.):
            end=min(speech_end,start+3); mask=(t>=start)&(t<end)&act&f['speech']
            if np.count_nonzero(mask)<75: continue
            value=float(np.median(rawdb[mask])); baseline=float(np.median(active_db)); delta=value-baseline
            if abs(delta)>=6: observation('P05',start,end,'活动帧电平偏离录音基线；未排除增益/混音，不判断可闻性或强调意图',{'median_dbfs':rnd(value,2),'baseline_recording_activity_median_dbfs':rnd(baseline,2),'difference_db':rnd(delta,2),'baseline_window':[rnd(speech_start,3),rnd(speech_end,3)],'unit':'数字幅度dBFS，非SPL/主观响度','confidence':'仅电平事实'})
    counts=Counter(a['dimension'] for a in anns)
    dim={d:{'status':'声学候选，待原声复核' if counts[d] else '不可判定或无足够证据的候选','annotation_count':counts[d]} for d in rubric}
    dim['P01'].update(measurement_unit='字幕词/汉字 ÷ 包络活动时长；未验证为真实发音速率',comparable_window_count=len(windows),overlapping_caption_pairs_excluded=overlaps)
    dim['P02']['withheld_labels']={'重点停顿':'缺语义和原声强调证据','填充停顿':'缺真实词界和原声填充词听辨','异常停顿':'未排除剪辑/设备/换人，且无理解受阻证据'}
    dim['P03'].update(status='不可判定：缺可靠词级对齐及原声听辨',annotation_count=0)
    dim['P05'].update(status='不可判定：未进行指定回听条件下可闻性检查，增益/混音未排除',annotation_count=0)
    return dict(audio_sha256=actual_sha,audio_source=item.get('source'),sample_rate=sr,analysed_duration=rnd(dur,6),analysed_full_available_track=True,dimensions=dim,annotations=anns,observations=obs,measurement_summary={'activity_threshold_bandpass_dbfs':rnd(f['threshold'],2),'activity_seconds_in_subtitle_regions':rnd(np.count_nonzero(act&f['speech'])*HOP),'f0_algorithm':'Praat autocorrelation','f0_reliable_frame_count':int(np.count_nonzero(reliable)),'f0_reliable_median_hz':rnd(global_f0,2) if len(valid_global) else None,'recording_activity_median_dbfs':rnd(np.median(active_db),2) if len(active_db) else None,'duration_seconds':rnd(dur,6),'excluded_explicit_music_segments':len(exclusions),'rate_windows':[{k:rnd(v) if isinstance(v,float) else v for k,v in w.items()} for w in windows]},limitations=['AI声学候选，未声称人类专家回听；无质量评分。','未分离伴乐、背景人声或说话人；混音/换人未逐窗排除，全部标签须原声复核。','句段字幕仅关联文本，不作为词级边界；字幕错误与重叠可能影响速度估计。','数字电平不代表清晰可闻；候选数量不代表演讲表现。','算法筛选阈值为可复现操作参数，未经本数据集效度验证。'])

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--watch',type=int,default=0,help='每隔N秒刷新索引，0为单次'); ap.add_argument('--force',action='store_true'); args=ap.parse_args()
    dataset,transcripts,rubric,defs=read_sources()
    out=load(RESULT) if RESULT.exists() else {'expert':'B','schema':'pitch-paralanguage-review-v1','videos':{}}
    out.update(method={'version':VERSION,'independence':'未读取专家A脚本或结果；仅使用音轨/字幕/主页面rubric/音频索引','type':'AI声学候选，不是人类听辨','algorithms':['Praat autocorrelation F0 + HNR','200–3800 Hz带通RMS包络','字幕句段词数/活动时长相对比较','原始数字幅度dBFS'],'thresholds_are_validated':False,'quality_scores':False,'rubric':rubric,'definitions':defs,'versions':{'praat-parselmouth':parselmouth.__version__,'numpy':np.__version__,'scipy':importlib.metadata.version('scipy'),'soundfile':sf.__version__}})
    while True:
        idx=load(INDEX); indexed=idx.get('videos',{})
        for vid,item in sorted(indexed.items()):
            if vid not in dataset or item.get('status')!='available': continue
            fingerprint=hashlib.sha256(json.dumps({'audio':item.get('sha256'),'transcript':transcripts.get(vid),'version':VERSION},ensure_ascii=False,sort_keys=True).encode()).hexdigest()
            if not args.force and out['videos'].get(vid,{}).get('analysis_fingerprint')==fingerprint: continue
            started=time.time()
            try:
                result=analyse(vid,item,transcripts.get(vid,{}),rubric)
                result.update(analysis_fingerprint=fingerprint,method_version=VERSION,processed_at=datetime.now().astimezone().isoformat())
                out['videos'][vid]=result
                print(vid,'ok',len(result['annotations']),'annotations',len(result['observations']),'observations',round(time.time()-started,1),'s',flush=True)
            except Exception as e:
                out['videos'][vid]={'status':'分析失败','error':str(e),'audio_sha256':item.get('sha256')};print(vid,'ERROR',repr(e),flush=True)
            out['reviewed_ids']=sorted(k for k,v in out['videos'].items() if v.get('analysed_full_available_track'))
            out['unreviewed_ids']=sorted(set(dataset)-set(out['reviewed_ids']))
            out['coverage']={'dataset_count':len(dataset),'indexed_available_count':sum(v.get('status')=='available' for k,v in indexed.items() if k in dataset),'reviewed_count':len(out['reviewed_ids']),'collection_complete':idx.get('collection_complete',False),'all_available_audio_processed':set(k for k,v in indexed.items() if k in dataset and v.get('status')=='available')<=set(out['reviewed_ids'])}
            out['updated_at']=datetime.now().astimezone().isoformat();atomic(RESULT,out)
        out['reviewed_ids']=sorted(k for k,v in out['videos'].items() if k in dataset and v.get('analysed_full_available_track') and v.get('audio_sha256')==indexed.get(k,{}).get('sha256'))
        out['unreviewed_ids']=sorted(set(dataset)-set(out['reviewed_ids']))
        out['coverage']={'dataset_count':len(dataset),'indexed_available_count':sum(v.get('status')=='available' for k,v in indexed.items() if k in dataset),'reviewed_count':len(out['reviewed_ids']),'collection_complete':idx.get('collection_complete',False),'all_available_audio_processed':set(k for k,v in indexed.items() if k in dataset and v.get('status')=='available')<=set(out['reviewed_ids'])}
        out['updated_at']=datetime.now().astimezone().isoformat();atomic(RESULT,out)
        if not args.watch: break
        if idx.get('collection_complete') and out.get('coverage',{}).get('all_available_audio_processed'): break
        time.sleep(args.watch)

if __name__=='__main__': main()
