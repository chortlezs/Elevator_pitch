#!/usr/bin/env python3
"""电梯演讲研究数据库字幕批量获取。

仅检索/保存可访问的字幕；不会自动下载原视频。
当对应视频的录制文件已经合法保存在 media/<编号>.* 时，可以开启 --asr 对无字幕视频做本地转写。
输出 `电梯演讲字幕库.json` 可直接从数据库网页顶部的“导入字幕库”按钮载入。

运行：
  python -m pip install -U yt-dlp
  python 电梯演讲字幕批量获取.py --csv 电梯演讲真实演讲候选库_v2.csv
可选：
  python -m pip install faster-whisper
  python 电梯演讲字幕批量获取.py --asr --media-dir ./media --model small
"""
from __future__ import annotations
import argparse,csv,html,json,re,subprocess,sys,time
from pathlib import Path
from urllib.parse import urlparse

LANG_PRIORITIES=['en','en-US','en-GB','zh-Hans','zh-Hant','zh','en-orig']

def parse_time(t):
    t=t.strip().replace(',','.')
    pieces=t.split(':')
    try:
        v=0.0
        for p in pieces:v=v*60+float(p)
        return v
    except ValueError:return None

def parse_subtitles(path):
    text=path.read_text(encoding='utf-8-sig',errors='replace').replace('\r','')
    text=re.sub(r'^WEBVTT[^\n]*\n','',text,flags=re.I)
    rows=[]
    for block in re.split(r'\n\s*\n',text):
        lines=block.split('\n')
        ix=next((i for i,l in enumerate(lines) if '-->' in l),-1)
        if ix<0:continue
        m=re.search(r'(?P<start>\d{1,2}:\d{2}(?::\d{2})?[.,]\d+)\s*-->\s*(?P<end>\d{1,2}:\d{2}(?::\d{2})?[.,]\d+)',lines[ix])
        if not m:continue
        st,en=parse_time(m['start']),parse_time(m['end'])
        txt=html.unescape(re.sub(r'<[^>]+>','', ' '.join(lines[ix+1:]))).strip()
        txt=re.sub(r'\s+',' ',txt)
        if st is None or en is None or en<st or not txt:continue
        # Automatic VTT occasionally repeats previous cue text (rolling caption display).
        # Preserve true cues rather than inventing new timings. Identical overlaps are dropped.
        if rows and rows[-1]['text']==txt and st<rows[-1]['end']:
            rows[-1]['end']=max(rows[-1]['end'],round(en,3));continue
        rows.append({'start':round(st,3),'end':round(en,3),'text':txt})
    return rows

def is_youtube(url):
    try:
        host=(urlparse(url).hostname or '').lower()
        return host=='youtu.be' or host.endswith('.youtube.com') or host=='youtube.com' or host.endswith('.youtube-nocookie.com')
    except Exception:return False

def best_caption(folder,recid):
    files=list(folder.glob(f'{recid}.*.vtt'))+list(folder.glob(f'{recid}.*.srt'))
    if not files:return None
    def priority(f):
        parts=f.name.split('.')
        lang=parts[-2] if len(parts)>=3 else 'unknown'
        return (LANG_PRIORITIES.index(lang) if lang in LANG_PRIORITIES else len(LANG_PRIORITIES),0 if f.suffix=='.vtt' else 1,len(f.name))
    return sorted(files,key=priority)[0]

def yt_captions(url,folder,recid,timeout):
    output=str(folder/f'{recid}.%(ext)s')
    cmd=[sys.executable,'-m','yt_dlp','--skip-download','--no-playlist','--write-subs','--write-auto-subs',
         '--sub-langs','en.*,zh.*,en,zh','--sub-format','vtt/best','--output',output,
         '--socket-timeout','18','--retries','1','--extractor-retries','1',url]
    try:
        p=subprocess.run(cmd,text=True,encoding='utf-8',errors='replace',capture_output=True,timeout=timeout)
        return p.returncode,(p.stderr or p.stdout or '')[-500:]
    except subprocess.TimeoutExpired:return 124,'字幕提取超时'
    except Exception as e:return 125,str(e)[:500]

def available_media(dir,id):
    for ext in ['.mp4','.mkv','.mov','.webm','.mp3','.m4a','.wav']:
        p=dir/f'{id}{ext}'
        if p.exists():return p
    return None

def transcribe_media(path,model_name,device):
    from faster_whisper import WhisperModel
    model=WhisperModel(model_name,device=device,compute_type='int8' if device=='cpu' else 'float16')
    chunks,meta=model.transcribe(str(path),word_timestamps=True,vad_filter=True,beam_size=5)
    result=[]
    for c in chunks:
        entry={'start':round(c.start,3),'end':round(c.end,3),'text':c.text.strip()}
        if c.words:
            entry['words']=[{'start':round(w.start,3),'end':round(w.end,3),'word':w.word} for w in c.words if w.start is not None and w.end is not None]
        result.append(entry)
    return result,getattr(meta,'language','')

def run(args):
    csv_path=Path(args.csv);root=Path(args.output_dir)
    root.mkdir(parents=True,exist_ok=True);cache=root/'字幕缓存';cache.mkdir(exist_ok=True)
    output=root/'电梯演讲字幕库.json';report=root/'字幕获取结果.csv'
    with csv_path.open(encoding='utf-8-sig',newline='') as f:records=list(csv.DictReader(f))
    result={'schema':'pitch-transcripts-v1','videos':{}}
    # Resume from previous output, but never treat an error as completed.
    if output.exists():
        try: result['videos']=json.loads(output.read_text(encoding='utf-8')).get('videos',{})
        except Exception:pass
    asr_model=None
    for ix,row in enumerate(records,1):
        id=row['编号'];url=row.get('观看入口','').strip()
        prev=result['videos'].get(id,{})
        if prev.get('segments') and not args.force:
            print(f'[{ix}/{len(records)}] {id}: 已有 {len(prev["segments"])} 句段，跳过');continue
        cap=best_caption(cache,id);err=''
        if not cap and is_youtube(url) and not args.offline:
            code,err=yt_captions(url,cache,id,args.timeout)
            cap=best_caption(cache,id)
        if cap:
            segments=parse_subtitles(cap)
            if segments:
                lang=cap.name[len(id)+1:].split('.')[0]
                result['videos'][id]={'status':'已提取字幕','source':f'字幕轨道（{lang}） · {url}','language':lang,'segments':segments,'video_url':url}
                print(f'[{ix}/{len(records)}] {id}: 字幕 {len(segments)} 片段')
                output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');continue
            err='已获取字幕文件但无法解析时间戳'
        # If no publisher captions and local authorized media is available, run optional ASR.
        media=available_media(Path(args.media_dir),id) if args.asr else None
        if media:
            try:
                if asr_model is None:
                    from faster_whisper import WhisperModel
                    asr_model=WhisperModel(args.model,device=args.device,compute_type='int8' if args.device=='cpu' else 'float16')
                chunks,meta=asr_model.transcribe(str(media),word_timestamps=True,vad_filter=True,beam_size=5)
                segs=[]
                for c in chunks:
                    entry={'start':round(c.start,3),'end':round(c.end,3),'text':c.text.strip()}
                    if c.words:entry['words']=[{'start':round(w.start,3),'end':round(w.end,3),'word':w.word} for w in c.words if w.start is not None and w.end is not None]
                    segs.append(entry)
                result['videos'][id]={'status':'已自动转写，待校对','source':f'本地 ASR（{args.model}） · {media.name}','language':meta.language,'segments':segs,'video_url':url}
                print(f'[{ix}/{len(records)}] {id}: ASR {len(segs)} 片段');output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');continue
            except Exception as e:err='ASR 失败：'+str(e)[:250]
        status='不属于直接 YouTube 视频' if not is_youtube(url) else '未取得字幕'
        result['videos'][id]={'status':status,'source':url,'language':'','segments':[],'video_url':url,'error':err}
        print(f'[{ix}/{len(records)}] {id}: {status}'+(' · '+err[:100] if err else ''))
        output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        if not args.offline and cap is None and is_youtube(url):time.sleep(args.sleep)
    with report.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f);writer.writerow(['编号','场景','作品','获取状态','字幕片段数','字幕来源','错误/待处理'])
        for r in records:
            item=result['videos'].get(r['编号'],{})
            writer.writerow([r['编号'],r['场景'],r['作品'],item.get('status',''),len(item.get('segments',[])),item.get('source',''),item.get('error','')])
    success=sum(bool(v.get('segments')) for v in result['videos'].values())
    print(f'\n获取到逐字稿 {success}/{len(records)} 条；输出 {output} 和 {report}')

def main():
    ap=argparse.ArgumentParser(description='批量获取电梯演讲字幕，导出网页可识别的 JSON')
    ap.add_argument('--csv',default=str(Path(__file__).with_name('电梯演讲真实演讲候选库_v2.csv')))
    ap.add_argument('--output-dir',default=str(Path(__file__).parent))
    ap.add_argument('--media-dir',default='media',help='用户已授权取得的视频/音频（按 A01.mp4 命名）')
    ap.add_argument('--asr',action='store_true',help='对已经拥有本地视频文件但未获取字幕的条目运行 ASR')
    ap.add_argument('--model',default='small',help='faster-whisper 模型名')
    ap.add_argument('--device',choices=['cpu','cuda'],default='cpu')
    ap.add_argument('--offline',action='store_true',help='只解析字幕缓存或本地媒体，不联网（用于测试）')
    ap.add_argument('--force',action='store_true',help='重试已有字幕的记录')
    ap.add_argument('--timeout',type=int,default=65)
    ap.add_argument('--sleep',type=float,default=1.5)
    args=ap.parse_args()
    if not Path(args.csv).exists():ap.error('找不到 CSV：'+args.csv)
    run(args)
if __name__=='__main__':main()
