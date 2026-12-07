#!/usr/bin/env python3
"""A独立逐项复查302处；无听觉输入，不声称人类回听。"""
from pathlib import Path
import collections,hashlib,json,re,sys,time
BASE=Path(__file__).resolve().parent; PROJECT=BASE.parent
ROOT=BASE/'全库逐字稿/副语言复核'; DEST=ROOT/'双专家讨论'
sys.path.insert(0,str(PROJECT/'temp/caption-runtime'))
import numpy as np
import soundfile as sf
import parselmouth
from scipy.signal import butter,sosfiltfilt
from scipy.ndimage import gaussian_filter1d,binary_closing,binary_opening
from faster_whisper.vad import get_speech_timestamps,VadOptions

def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def write(p,d): p.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
def num(x,n=4): return round(float(x),n) if x is not None and np.isfinite(x) else None
def measurement(audio,sr,segs,sentences):
    # float64累加，避免长音轨float32累积能量相减损失有效位。
    hop=round(sr*.01); frame=round(sr*.03)
    starts=np.arange(0,max(1,len(audio)-frame+1),hop); ends=starts+frame
    t=(starts+ends)/2/sr
    def rms(y):
        energy=np.r_[0.,np.cumsum(y.astype('float64')**2,dtype='float64')]
        return 10*np.log10(np.maximum((energy[ends]-energy[starts])/frame,1e-14))
    rawdb=rms(audio)
    band=sosfiltfilt(butter(4,[200,min(3800,sr*.43)],fs=sr,btype='bandpass',output='sos'),audio)
    banddb=gaussian_filter1d(rms(band),1)
    good=np.zeros(len(t),bool); excluded=np.zeros(len(t),bool);textmask=np.zeros(len(t),bool)
    for s in segs:
        mask=(t>=s['start'])&(t<=s['end'])
        if re.search(r'\[(?:[^\]]*(?:music|applause|laughter|音乐|掌声)[^\]]*)\]',s['text'],re.I): excluded|=mask
        else: good|=mask
    good&=~excluded
    for s in sentences: textmask|=(t>=s['start'])&(t<=s['end'])
    inside=banddb[good]
    threshold=max(float(np.percentile(inside,20)+3),float(np.percentile(inside,80)-24)) if len(inside) else -45.
    bactive=binary_opening(binary_closing(banddb>threshold,structure=np.ones(11)),structure=np.ones(5))&good&textmask
    raw=get_speech_timestamps(audio.astype('float32'),VadOptions(threshold=.58,min_speech_duration_ms=180,min_silence_duration_ms=140,speech_pad_ms=0),sampling_rate=sr)
    aactive=np.zeros(len(t),bool)
    for x in raw: aactive|=(t>=x['start']/sr)&(t<x['end']/sr)
    aactive&=textmask
    def totals(active):
        units=collections.defaultdict(list)
        for s in sentences:
            if np.count_nonzero(active&(t>=s['start'])&(t<s['end']))*.01>.08: units[s['count_unit']].append(s)
        out={}
        for unit,ss in units.items():
            mask=np.zeros(len(t),bool)
            for s in ss: mask|=(t>=s['start'])&(t<s['end'])
            count=sum(s['token_count'] for s in ss); seconds=np.count_nonzero(active&mask)*.01
            out[unit]={'count':count,'activity_seconds':num(seconds),'rate':num(count/seconds*60)}
        return out
    return {'t':t,'db':rawdb,'a':aactive,'b':bactive,'a_baselines':totals(aactive),'b_baselines':totals(bactive),'b_threshold':threshold,
            'a_level':num(np.median(rawdb[aactive])) if aactive.any() else None,'b_level':num(np.median(rawdb[bactive])) if bactive.any() else None,
            'excluded':excluded}

def level(f,start,end):
    ret={}
    for method in ['a','b']:
        mask=(f['t']>=start)&(f['t']<end)&f[method]
        z=f['db'][mask];base=f[method+'_level']
        ret[method]={'frames':int(mask.sum()),'median_dbfs':num(np.median(z)) if len(z) else None,'baseline_dbfs':base,'difference_db':num(np.median(z)-base) if len(z) else None}
    return ret

def rate(f,row):
    ev=row['a']['evidence'];start,end=row['a']['start'],row['a']['end'];n=ev['count'];unit=ev['count_unit'];ret={}
    for method in ['a','b']:
        seconds=np.count_nonzero(f[method]&(f['t']>=start)&(f['t']<end))*.01
        base=f[method+'_baselines'].get(unit)
        ret[method]={'activity_seconds':num(seconds),'rate':num(n/seconds*60) if seconds else None,'baseline':base,
                     'ratio':num(n/seconds*60/base['rate']) if seconds and base else None}
    ret['explicit_excluded_seconds']=num(np.count_nonzero(f['excluded']&(f['t']>=start)&(f['t']<end))*.01)
    return ret

def pitch_review(audio,sr,row):
    start=max(0,row['start']-.5); end=min(len(audio)/sr,row['end']+.5)
    snd=parselmouth.Sound(audio[round(start*sr):round(end*sr)],sampling_frequency=sr)
    tracks=[]
    for floor,ceiling,threshold,octave in [(65,500,.55,.01),(75,500,.60,.02),(65,400,.65,.03)]:
        pitch=snd.to_pitch_ac(time_step=.01,pitch_floor=floor,pitch_ceiling=ceiling,voicing_threshold=threshold,octave_cost=octave,octave_jump_cost=.45,very_accurate=True)
        tt=pitch.xs()+start;hz=pitch.selected_array['frequency'];strength=pitch.selected_array['strength'];valid=(hz>0)&(strength>=.70)
        st=np.full(len(hz),np.nan);st[valid]=12*np.log2(hz[valid]/100)
        tracks.append((tt,st,valid))
    def calc(a,b):
        records=[]
        for tt,st,valid in tracks:
            mask=(tt>=a)&(tt<b);v=mask&valid;edge=min(.15,(b-a)*.30)
            early=st[v&(tt<a+edge)];late=st[v&(tt>=b-edge)]
            change=float(np.median(late)-np.median(early)) if len(early)>=3 and len(late)>=3 else None
            records.append({'delta_st':num(change),'coverage':num(v.sum()/max(mask.sum(),1)),'early_frames':len(early),'late_frames':len(late)})
        return records
    aw=(row['a']['start'],row['a']['end']);bw=(row['b']['start'],row['b']['end']);lo=max(aw[0],bw[0]);hi=min(aw[1],bw[1])
    # 100ms固定共同网格；用于定位转折，非词级时刻。
    bins=[]
    for a in np.arange(row['start'],row['end'],.10):
        b=min(a+.10,row['end']); vals=[]
        for tt,st,valid in tracks:
            z=st[(tt>=a)&(tt<b)&valid];vals.append(num(np.median(z)) if len(z)>=3 else None)
        bins.append({'start':num(a,3),'end':num(b,3),'semitones_by_setting':vals})
    return {'settings':[[65,500,.55,.01],[75,500,.60,.02],[65,400,.65,.03]],'a_exact_window':calc(*aw),'b_exact_window':calc(*bw),'intersection':{'start':lo,'end':hi,'measurements':calc(lo,hi) if hi-lo>=.08 else []},'common_100ms_bins':bins}

def compatible(label,z):
    if z is None:return False
    return (label=='语调上扬' and z>=1.5) or (label=='语调下降' and z<=-1.5)

def review(row,f,audio,sr):
    a,b=row['a'],row['b'];dim=row['dimension']
    lo=max(a['start'],b['start']);hi=min(a['end'],b['end']);union=max(a['end'],b['end'])-min(a['start'],b['start'])
    ev={'audio_sha256':row['audio_sha256'],'original_a':a['evidence'],'original_b':b['evidence'],
        'window_relation':{'a':[a['start'],a['end']],'b':[b['start'],b['end']],'intersection':[lo,hi],'intersection_seconds':num(max(0,hi-lo)),'intersection_over_union':num(max(0,hi-lo)/union),'same_sentence':row['same_sentence']},
        'quantitative_or_boundary_reason':''}
    ret={'dispute_id':row['dispute_id'],'video_id':row['video_id'],'dimension':dim,'position':'needs_user','proposed_label':None,'proposed_windows':[],'reason':'','evidence':ev}
    if dim=='P01':
        z=rate(f,row);ev['remeasurement']=z;ra,rb=z['a']['ratio'],z['b']['ratio'];oldra=a['evidence']['ratio_to_baseline'];oldrb=b['evidence']['ratio_to_baseline']
        ev['activity_difference_seconds']=num(abs(z['a']['activity_seconds']-z['b']['activity_seconds']))
        threshold_only=(abs(ra-rb)<.035 if ra and rb else False)
        reason=f"同一整句；原A/B相对速率{oldra:.4f}/{oldrb:.4f}，float64活动量复测为{ra}/{rb}。"
        if z['explicit_excluded_seconds']>.25:
            reason+=f"B将含音乐提示的整个字幕窗排除{z['explicit_excluded_seconds']}秒，却保留整句{a['evidence']['count']}个计数，分子分母不对应；背景音乐也使A活动归属不确定。";ret['position']='measurement_artifact'
        elif row['a_sentence']['matched_ratio']<.65 or (a['end']-a['start']>8 and a['evidence']['count']<10):
            reason+='机器句界/字幕词对应不足，不能由该分母确定完整句速率。'
        elif threshold_only:
            reason+='两种活动测量接近，分类主要受未验证的0.80/1.25与0.77/1.30界限影响；无听辨锚例支持在边界选一方。'
        else:
            reason+='两种活动掩码改变本句及全片分母；尚无证据判定哪个掩码覆盖真实全部发声，不将中间值作为裁决。'
        ev['quantitative_or_boundary_reason']=reason;ret['reason']=reason
        ev['need']='核对句界、原文计数及同讲者的全片基线；相同回放条件下听辨偏离程度，校准正常范围'
    elif dim=='P05':
        aw=level(f,a['start'],a['end']);bw=level(f,b['start'],b['end']);iw=level(f,lo,hi) if hi>lo else None
        ev.update({'a_window_remeasurement':aw,'b_window_remeasurement':bw,'intersection_remeasurement':iw,'measurement_unit':'float64原始30ms RMS dBFS；仅相对数字电平，非主观响度'})
        ad=aw['a']['difference_db'];bd=bw['b']['difference_db'];oldbd=b['evidence']['difference_db'];err=abs(bd-oldbd) if bd is not None else 0
        reason=f"A窗{a['start']:.3f}–{a['end']:.3f}s，B窗{b['start']:.3f}–{b['end']:.3f}s，交集{max(0,hi-lo):.3f}s；复测相对电平A窗/A掩码{ad}dB、B窗/B掩码{bd}dB。"
        if err>2.0:
            reason+=f"原B为{oldbd}dB，复测偏差{err:.2f}dB；原脚本float32累计平方和相减存在消减误差风险，原B数值不能直接作为音量证据。";ret['position']='measurement_artifact'
        else: reason+='4dB与5dB为未经验证的操作界限，活动基线也不同，数字电平不足以单独确认听觉音量标签。'
        if abs(a['start']-b['start'])>.001 or abs(a['end']-b['end'])>.001:reason+='两窗长度或位置不同，不以同一句将整窗强制匹配；交集的判断仍需独立证据。'
        ret['reason']=reason;ev['quantitative_or_boundary_reason']=reason
        ev['need']='原声辨别讲者、混音/增益；在完全相同窗口比较本片自身音量'
    else:
        z=pitch_review(audio,sr,row);ev['remeasurement']=z
        sa=[m['delta_st'] for m in z['a_exact_window']];sb=[m['delta_st'] for m in z['b_exact_window']]
        oka=sum(compatible(a['label'],q) for q in sa);okb=sum(compatible(b['label'],q) for q in sb)
        reason=f"精确A窗首尾音高差三设置{sa}半音，B窗{sb}半音；重叠{max(0,hi-lo):.3f}s。"
        # Only different-local-phase directions can coexist. Both exact windows
        # require support from >=2 parameter settings and distinct centers.
        if oka>=2 and okb>=2 and a['label']!=b['label'] and abs((a['start']+a['end'])/2-(b['start']+b['end'])/2)>=.12:
            ret['position']='coexist';ret['proposed_windows']=[{k:a[k] for k in ['label','start','end']},{k:b[k] for k in ['label','start','end']}]
            reason+='两方向分别受共同波形测量支持且中心不同，符合句内先后局部升降，建议保留两个窗口候选；不是同一时刻相反方向。'
        elif oka>=2 and okb==0 and all(q is not None for q in sb):
            ret['position']='keep_a';ret['proposed_label']=a['label'];ret['proposed_windows']=[{k:a[k] for k in ['label','start','end']}]
            reason+='A方向在至少两设置得到支持，B精确窗未获同向支持；建议撤B方向候选，保留A待听辨。'
        elif okb>=2 and oka==0 and all(q is not None for q in sa):
            ret['position']='accept_b';ret['proposed_label']=b['label'];ret['proposed_windows']=[{k:b[k] for k in ['label','start','end']}]
            reason+='B方向在至少两设置得到支持，A精确窗未获同向支持；接受B候选并撤A候选，仍待听辨。'
        else:
            reason+='窗口均非完全一致；首尾有声支持、转折或跟踪设置的敏感性不足以决定一个方向，不依据原阈值硬选。'
        ret['reason']=reason;ev['quantitative_or_boundary_reason']=reason;ev['need']='校听局部升降并检查倍频/失声、邻词及讲者归属；100ms格不是人工词界'
    return ret

def main():
    inp=DEST/'待讨论302处.json';source=read(inp); rows=source['disputes']; sentences=read(ROOT/'副语言完整语句.json')['videos'];tr=read(BASE/'全库逐字稿/电梯演讲字幕库.json')['videos']
    reviews=[];g=collections.defaultdict(list)
    for row in rows:g[row['video_id']].append(row)
    for i,(vid,rr) in enumerate(g.items(),1):
        p=PROJECT/rr[0]['audio_path'];sha=hashlib.sha256(p.read_bytes()).hexdigest()
        if sha!=rr[0]['audio_sha256']:raise ValueError('音轨hash不同:'+vid)
        audio,sr=sf.read(p,dtype='float64');assert audio.ndim==1 and sr==16000
        f=measurement(audio,sr,tr[vid]['segments'],sentences[vid])
        for row in rr: reviews.append(review(row,f,audio,sr))
        print(i,len(g),vid,flush=True)
    reviews.sort(key=lambda x:x['dispute_id']);assert len(reviews)==302 and len({r['dispute_id'] for r in reviews})==302
    payload={'reviewer':'专家A AI声学/边界复核，非人类回听','source_sha256':hashlib.sha256(inp.read_bytes()).hexdigest(),'upstream_comparison_sha256':source['source_sha256'],
             'method':{'independent_stage':True,'peer_stage1_read':False,'scope':'仅302项分歧；全片测量仅用于这些项目的自身基线','audio':'逐音轨hash核实，float64解码、float64能量累加','rate':'复算原A Silero与B带通包络掩码；不取平均/不人为统一未经验证界限','pitch':'每个原始精确窗口、交集和100ms共同网格，三组Praat AC设置敏感性检查；非独立算法投票','volume':'重测两原始窗及交集；数字电平不当作绝对响度','uncertainty':'没有直接听觉输入；全部结果保持AI候选状态，未校准的边界/讲者与混音归属留待裁决'},
             'summary':dict(collections.Counter(r['position'] for r in reviews)),'reviews':reviews}
    write(DEST/'专家A_逐项复查.json',payload);print(payload['summary'])
if __name__=='__main__':main()
