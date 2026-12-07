#!/usr/bin/env python3
"""独立 B：仅复核指定 302 处。无任何 A 复查输入；不冒充听辨。"""
from pathlib import Path
import collections, hashlib, json, re, sys, time
BASE=Path(__file__).resolve().parent
PROJECT=BASE.parent
sys.path.insert(0,str(PROJECT/'temp/caption-runtime'))
import numpy as np
import soundfile as sf
import parselmouth
from scipy.ndimage import gaussian_filter1d,binary_closing,binary_opening
from scipy.signal import butter,sosfiltfilt

DIR=BASE/'全库逐字稿/副语言复核/双专家讨论'
SOURCE=DIR/'待讨论302处.json'
def load(p): return json.loads(p.read_text(encoding='utf-8'))
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def rnd(v,n=5): return round(float(v),n) if v is not None and np.isfinite(v) else None
def label_rate(r,limits): return '偏慢' if r<limits[0] else '偏快' if r>limits[1] else '正常'
def rms_frames(y,sr):
    hop,frame=int(sr*.01),int(sr*.03)
    st=np.arange(0,max(1,len(y)-frame+1),hop); en=np.minimum(st+frame,len(y))
    cs=np.r_[0.,np.cumsum(y*y,dtype=np.float64)]
    rms=np.sqrt(np.maximum((cs[en]-cs[st])/(en-st),1e-14))
    return (st+en)/2/sr,20*np.log10(rms+1e-12)
def b_envelope(audio,sr,segs,sentences):
    band=sosfiltfilt(butter(4,[200,min(3800,sr*.43)],fs=sr,btype='bandpass',output='sos'),audio)
    t,banddb=rms_frames(band,sr); _,rawdb=rms_frames(audio,sr)
    good=np.zeros(len(t),bool);excluded=np.zeros(len(t),bool)
    music_cues=[]
    for i,s in enumerate(segs):
        q=(t>=s['start'])&(t<=s['end'])
        if re.search(r'\[(?:[^\]]*(?:music|applause|laughter|音乐|掌声)[^\]]*)\]',s['text'],re.I):
            excluded|=q;music_cues.append({'index':i,**s})
        else: good|=q
    good&=~excluded
    banddb=gaussian_filter1d(banddb,1.)
    inside=banddb[good]
    threshold=max(float(np.percentile(inside,20)+3),float(np.percentile(inside,80)-24)) if len(inside) else -45.
    activity=binary_opening(binary_closing(banddb>threshold,structure=np.ones(11)),structure=np.ones(5))
    text=np.zeros(len(t),bool)
    for s in sentences: text|=(t>=s['start'])&(t<=s['end'])
    active=activity&good&text
    return dict(t=t,rawdb=rawdb,banddb=banddb,active=active,threshold=threshold,music_cues=music_cues)
def pitch_tracks(audio,sr,start,end):
    left=max(0,start-1.5);right=min(len(audio)/sr,end+1.5)
    seg=audio[round(left*sr):round(right*sr)]
    snd=parselmouth.Sound(seg,sampling_frequency=sr)
    tracks={}
    for name,floor,cc in [('ac65',65,False),('ac75',75,False),('cc65',65,True),('ac100',100,False)]:
        kw=dict(time_step=.01,pitch_floor=floor,pitch_ceiling=500,voicing_threshold=.60,octave_cost=.02,octave_jump_cost=.45)
        p=snd.to_pitch_cc(**kw) if cc else snd.to_pitch_ac(**kw)
        tracks[name]=(p.xs()+left,p.selected_array['frequency'],p.selected_array['strength'])
    return tracks
def original_bin_measure(track,ann,expert):
    t,f,s=track;start,end=ann['start'],ann['end'];step=.2 if expert=='a' else .25
    valid=(f>0)&(s>=.7)
    if ann['label']=='语调平直':
        z=f[valid&(t>=start)&(t<=end)]
        return {'p90_p10_semitones':rnd(12*np.log2(np.percentile(z,90)/np.percentile(z,10))) if len(z)>5 else None,'valid_frames':len(z)}
    vals=[]
    for a,b in [(start,min(start+step,end)),(max(start,end-step),end)]:
        z=f[valid&(t>=a)&(t<b)]
        vals.append(float(np.median(z)) if len(z)>=5 else None)
    mask=(t>=start)&(t<=end)
    z=f[mask&valid];tt=t[mask&valid]
    adjacent=(np.diff(tt)<.025)
    jumps=np.abs(12*np.log2(z[1:]/z[:-1])) if len(z)>1 else np.array([])
    return {'start_hz':rnd(vals[0]),'end_hz':rnd(vals[1]),
            'delta_semitones':rnd(12*np.log2(vals[1]/vals[0])) if all(vals) else None,
            'valid_frames':len(z),'valid_fraction':rnd(np.mean(valid[mask])) if mask.any() else None,
            'jumps_over_6st_adjacent':int(np.sum((jumps>6)&adjacent)),
            'max_adjacent_jump_st':rnd(max(jumps[adjacent])) if adjacent.any() else None}
def contour_bins(track,start,end):
    t,f,s=track;v=(f>0)&(s>=.7)
    rows=[]
    for a in np.arange(start,end,.05):
        q=v&(t>=a)&(t<min(a+.05,end))
        rows.append({'start':rnd(a,3),'end':rnd(min(a+.05,end),3),'hz':rnd(np.median(f[q]),2) if q.sum()>=2 else None,'n':int(q.sum())})
    return rows
def main():
    packet=load(SOURCE);ds=packet['disputes']
    allsent=load(BASE/'全库逐字稿/副语言复核/副语言完整语句.json')['videos']
    transcripts=load(BASE/'全库逐字稿/电梯演讲字幕库.json')['videos']
    reviews=[];checks=[]
    byvid=collections.defaultdict(list)
    for d in ds: byvid[d['video_id']].append(d)
    for no,(vid,items) in enumerate(sorted(byvid.items()),1):
        p=PROJECT/items[0]['audio_path'];actual=sha(p);expected=items[0]['audio_sha256']
        assert actual==expected,(vid,'audio hash mismatch')
        audio,sr=sf.read(p,dtype='float64',always_2d=True);audio=audio.mean(axis=1)
        sentences=allsent[vid]; env=b_envelope(audio,sr,transcripts[vid]['segments'],sentences)
        t,act,db=env['t'],env['active'],env['rawdb']
        def sec(a,b): return float(np.sum(act&(t>=a)&(t<b))*.01)
        baseline={}
        for unit in {s['count_unit'] for s in sentences}:
            ss=[s for s in sentences if s['count_unit']==unit and sec(s['start'],s['end'])>.08]
            mask=np.zeros(len(t),bool)
            for s in ss:mask|=(t>=s['start'])&(t<s['end'])
            dur=np.sum(mask&act)*.01;count=sum(s['token_count'] for s in ss)
            baseline[unit]={'count':count,'active_seconds':rnd(dur),'rate':rnd(count/dur*60) if dur else None}
        volume_base=float(np.median(db[act])) if act.any() else None
        checks.append({'video_id':vid,'sha256':actual,'match':True,'sr':sr,'duration':rnd(len(audio)/sr),'float_dtype':'float64'})
        for d in items:
            a,b=d['a'],d['b'];dim=d['dimension']
            r={'dispute_id':d['dispute_id'],'position':'needs_user','proposed_label':None,'proposed_windows':[],
               'reason':'','evidence':{'video_id':vid,'audio_sha256':actual,'source_a_id':a['id'],'source_b_id':b['id'],
                  'source_windows':{'a':[a['start'],a['end']],'b':[b['start'],b['end']]},'same_sentence':d['same_sentence'],
                  'sentence_id':a['sentence_id'],'quote':d['a_sentence']['quote'],'human_listening':False}}
            ev=r['evidence']
            overlap=max(0,min(a['end'],b['end'])-max(a['start'],b['start']))
            ev['window_overlap_seconds']=rnd(overlap)
            if dim=='P01':
                ae,be=a['evidence'],b['evidence'];ratio_a=ae['ratio_to_baseline'];ratio_b=be['ratio_to_baseline']
                unit=be['count_unit'];base=baseline[unit];active=sec(b['start'],b['end'])
                rate=be['count']/active*60 if active else None;ratio=rate/base['rate'] if rate and base['rate'] else None
                cross={'a_ratio_A_threshold':label_rate(ratio_a,[.8,1.25]),'a_ratio_B_threshold':label_rate(ratio_a,[.77,1.3]),'b_ratio_A_threshold':label_rate(ratio_b,[.8,1.25]),'b_ratio_B_threshold':label_rate(ratio_b,[.77,1.3])}
                ev.update({'original_ratio':{'a':ratio_a,'b':ratio_b},'original_activity_seconds':{'a':ae['activity_seconds'],'b':be['activity_seconds']},
                 'original_baseline':{'a':{'count':ae['baseline_count'],'activity_seconds':ae['baseline_activity_seconds'],'rate':ae['baseline_rate']},'b':{'count':be['baseline_count'],'activity_seconds':be['baseline_activity_seconds'],'rate':be['baseline_rate']}},
                 'cross_threshold_audit':cross,'recomputed_b_float64':{'activity_seconds':rnd(active),'rate_per_activity_minute':rnd(rate),'baseline':base,'ratio':rnd(ratio),'method':'原B带通包络及字幕排除；无改阈值'},
                 'sentence_duration':rnd(b['end']-b['start']),'matched_ratio':d['b_sentence']['matched_ratio'],
                 'source_method_validated':False})
                cues=[s for s in env['music_cues'] if s['end']>b['start'] and s['start']<b['end']]
                ev['excluded_music_cues_overlapping_sentence']=cues
                r['reason']=f"同句A/B相对基线比为{ratio_a:.4f}/{ratio_b:.4f}；A活动{ae['activity_seconds']:.2f}s、B活动{be['activity_seconds']:.2f}s，基线活动{ae['baseline_activity_seconds']:.2f}/{be['baseline_activity_seconds']:.2f}s。两套活动估计与0.80/1.25、0.77/1.30未经验证分界同时影响标签；重测数字不能代替偏快/偏慢的听辨，不调整阈值选边。"
                if cues:
                    ev['music_exclusion_can_remove_spoken_words']=any(re.search(r'[A-Za-z\u3400-\u9fff]',re.sub(r'\[[^]]*\]','',s['text'])) for s in cues)
                    if ev['music_exclusion_can_remove_spoken_words']:
                        r['position']='measurement_artifact'
                        r['reason']+=' 原B把含[music]的整条字幕时段排除，文本分子仍含其中讲话词，分子/分母不配套；原B速度标签应撤回待校，不能因此直接采用A。'
                if d['b_sentence']['matched_ratio']<.7 or (b['end']-b['start']>10 and be['count']<10):
                    r['position']='measurement_artifact';r['reason']+=' 原文与机器句界/词时刻配合不足，须先校正文本及整句范围。'
            elif dim=='P05':
                ev['original_difference_db']={'a':a['evidence']['difference_db'],'b':b['evidence']['difference_db']}
                ev['recomputed_b_baseline_dbfs_float64']=rnd(volume_base)
                window_measures={}
                for who,ann in [('a',a),('b',b)]:
                    q=act&(t>=ann['start'])&(t<ann['end']);z=db[q]
                    chunks=[];sent_start=d[who+'_sentence']['start']
                    for st in np.arange(sent_start,d[who+'_sentence']['end'],1.5):
                        en=min(d[who+'_sentence']['end'],st+1.5)
                        if en<=ann['start']+.001 or st>=ann['end']-.001: continue
                        mask=act&(t>=max(st,ann['start']))&(t<min(en,ann['end']))
                        if mask.sum()>=25:
                            val=float(np.median(db[mask]));chunks.append({'start':rnd(max(st,ann['start']),3),'end':rnd(min(en,ann['end']),3),'active_seconds':rnd(mask.sum()*.01),'median_dbfs':rnd(val),'delta_db':rnd(val-volume_base)})
                    vals=[c['median_dbfs'] for c in chunks]
                    window_measures[who]={'pooled_active_seconds':rnd(len(z)*.01),'pooled_median_dbfs':rnd(np.median(z)) if len(z) else None,'pooled_delta_db':rnd(np.median(z)-volume_base) if len(z) else None,'original_chunk_median_of_medians_db':rnd(np.median(vals)-volume_base) if vals else None,'chunks':chunks}
                ev['recomputed_windows_float64_b_mask']=window_measures
                r['reason']=f"A/B数字电平差{a['evidence']['difference_db']:+.2f}/{b['evidence']['difference_db']:+.2f}dB，原规则分界分别4/5dB且活动帧/基线不同。float64原音重测仅确认录音数字电平，未排除不同讲者、增益或伴乐；没有已验证音量分界，暂不把任一方标签确认为讲者音量。"
                if a['start']!=b['start'] or a['end']!=b['end']:
                    r['reason']+=' A/B合并窗不同，已分别重测并展开1.5s子窗；同句并非全句互斥，不把整窗标签直接覆盖另一窗。'
            elif dim=='P04':
                tracks=pitch_tracks(audio,sr,d['start'],d['end'])
                ev['remeasured_pitch']={name:{who:original_bin_measure(track,ann,who) for who,ann in [('a',a),('b',b)]} for name,track in tracks.items()}
                ev['common_contour_50ms_ac75']=contour_bins(tracks['ac75'],d['start'],d['end'])
                r['reason']='已在相同原音片段用65/75/100Hz下限AC和65Hz下限CC复测双方原始首末分箱，并保留共同50ms轮廓；须逐项检查转折、缺帧和倍频跳变，不能因同句标签不同就断言冲突。'
            reviews.append(r)
        print(no,vid,len(items),'checked',flush=True)
    reviews.sort(key=lambda r:r['dispute_id'])
    out={'reviewer':'专家B（独立AI声学复核，非人类专家听辨）','method':{'scope':'仅302个既有分歧；未读A复查输出','audio_integrity':'逐一核对101条原WAV SHA256','waveform':'float64直接读取原WAV；重测指定窗口及视频整体基线，不生成新候选','speed':'检查原文计数/活动分母/整视频基线/跨阈值；不把未经验证阈值设为真值','volume':'重测双方各自窗与既有1.5s子窗；数字电平不等于声压或可闻性','pitch':'同音轨局部窗4种参数/算法轨迹，检查倍频与局部转折','human_listening':False},'source_sha256':packet['source_sha256'],'packet_file_sha256':sha(SOURCE),'audio_checks':checks,'reviews':reviews}
    target=DIR/'专家B_逐项复查.json';target.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    print('written',target.name,collections.Counter(r['position'] for r in reviews),flush=True)
if __name__=='__main__':main()
