#!/usr/bin/env python3
"""取得当前短视频公开音轨，解码本地分析副本；不访问私密或绕过登录/DRM。"""
import argparse,concurrent.futures,datetime,hashlib,json,sys,time,wave
from pathlib import Path
BASE=Path(__file__).resolve().parent;PROJECT=BASE.parent
sys.path.insert(0,str(PROJECT/'temp/caption-runtime'))
import av,numpy as np,yt_dlp
ROOT=BASE/'全库逐字稿/副语言复核';MEDIA=PROJECT/'temp/public-media';WAV=PROJECT/'temp/paralanguage-audio'

class Logger:
 def debug(self,msg):pass
 def warning(self,msg):pass
 def error(self,msg):pass
def dump(path,d):
 path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(path)
def decoded(id,file,source,track=None):
 target=WAV/(id+'.wav');WAV.mkdir(parents=True,exist_ok=True)
 if not target.exists():
  rs=av.AudioResampler(format='s16',layout='mono',rate=16000)
  with av.open(str(file)) as c,wave.open(str(target),'wb') as w:
   w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000)
   for frame in c.decode(audio=0):
    for f in rs.resample(frame):w.writeframes(f.to_ndarray().tobytes())
   for f in rs.resample(None):w.writeframes(f.to_ndarray().tobytes())
 with wave.open(str(target),'rb') as w:duration=w.getnframes()/w.getframerate()
 if duration>181 or duration<2:raise ValueError(f'音轨范围异常 {duration:.3f}s，不进入当前分析')
 return {'id':id,'status':'available','path':str(target.relative_to(PROJECT)),'audio_path':str(target.relative_to(PROJECT)),
         'original_path':str(file.relative_to(PROJECT)),'duration':duration,'sample_rate':16000,'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),
         'source':source,'selected_track':track,'audio_provenance':'公开视频整体音轨，未分离伴乐/多人；用于声学候选，非人类听辨',
         'prepared_at':datetime.datetime.now().astimezone().isoformat()}
def local_file(id):return next((p for p in MEDIA.glob(id+'.*') if p.suffix in ['.m4a','.webm','.wav','.ogg','.mp3','.mp4','.mov'] and p.stat().st_size>500),None)
def collect(id,entry,force=False):
 local=local_file(id)
 try:
  if local and not force:return id,decoded(id,local,entry['video_url'])
  opts={'logger':Logger(),'quiet':True,'no_warnings':True,'skip_download':True,'noplaylist':True,'socket_timeout':20,'retries':0,'extractor_retries':0}
  cache=MEDIA/(id+'.json')
  if force and cache.exists():info=json.loads(cache.read_text())
  else:
   with yt_dlp.YoutubeDL(opts) as y:info=y.extract_info(entry['video_url'],download=False)
  duration=float(info.get('duration') or 0)
  if duration>180:raise ValueError(f'本轮平台时长{duration}秒超过180秒，跳过重新检查')
  # Metadata with temporary signed URLs remains local scratch, not a deliverable.
  (MEDIA/(id+'.json')).write_text(json.dumps(info,ensure_ascii=False))
  formats=[f for f in info.get('formats',[]) if f.get('vcodec')=='none' and f.get('acodec') not in [None,'none'] and f.get('protocol') in ['https','http'] and not f.get('has_drm')]
  if not formats:
   formats=[f for f in info.get('formats',[]) if f.get('acodec')!='none' and f.get('protocol') in ['https','http'] and not f.get('has_drm')]
  # For multilingual sources only choose original/default audio; don't substitute a translated narration.
  language=entry.get('language','').split('-')[0].split('_')[0]
  def priority(f):
   note=f.get('format_note','').lower();lang=str(f.get('language') or '').split('-')[0]
   return (not ('original' in note or float(f.get('language_preference') or 0)>=10),lang not in [language,'en' if language=='fil' else language],lang=='', 'drc' in note,f.get('vcodec')!='none',f.get('abr') or f.get('tbr') or 10000)
  formats.sort(key=priority)
  if not formats:raise ValueError('常规公开播放器没有可直接访问的非DRM音轨')
  f=formats[0];target=MEDIA/(id+('.original' if force else '')+'.'+f.get('ext','m4a'))
  with yt_dlp.YoutubeDL({'logger':Logger(),'quiet':True,'no_warnings':True,'socket_timeout':30,'retries':0,'continuedl':True}) as y:
   y.dl(str(target),{**f,'http_headers':info.get('http_headers',{})})
  if force:
   wav=WAV/(id+'.wav')
   if wav.exists():
    backup=PROJECT/'temp/replaced-audio';backup.mkdir(exist_ok=True)
    wav.replace(backup/(id+'.prior.wav'))
  return id,decoded(id,target,entry['video_url'],{k:f.get(k) for k in ['format_id','language','format_note','language_preference']})
 except Exception as e:return id,{'id':id,'status':'unavailable','source':entry['video_url'],'error':type(e).__name__+': '+str(e)[:600],'checked_at':datetime.datetime.now().astimezone().isoformat()}
def main():
 p=argparse.ArgumentParser();p.add_argument('--local-only',action='store_true');p.add_argument('--workers',type=int,default=2);p.add_argument('--retry',action='store_true');p.add_argument('--force-original',action='store_true');p.add_argument('--ids',default='');args=p.parse_args()
 ROOT.mkdir(parents=True,exist_ok=True);MEDIA.mkdir(exist_ok=True)
 v=json.loads((BASE/'全库逐字稿/电梯演讲字幕库.json').read_text())['videos'];indexfile=ROOT/'音频索引.json'
 index=json.loads(indexfile.read_text()) if indexfile.exists() else {'schema':'pitch-audio-index-v1','videos':{}}
 index['collection_complete']=False
 chosen=set(args.ids.split(',')) if args.ids else None
 pending=[(id,e) for id,e in sorted(v.items()) if (not chosen or id in chosen) and (args.retry or args.force_original or index['videos'].get(id,{}).get('status')!='available') and (not args.local_only or local_file(id))]
 def save():index['updated_at']=datetime.datetime.now().astimezone().isoformat();dump(indexfile,index)
 save()
 with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
  tasks=[pool.submit(collect,id,e,args.force_original) for id,e in pending]
  for future in concurrent.futures.as_completed(tasks):
   id,result=future.result();index['videos'][id]=result;save();print(id,result['status'],round(result.get('duration',0),3),result.get('error','')[:100],flush=True)
 index['collection_complete']=not args.local_only;save();print('可用音频',sum(x['status']=='available' for x in index['videos'].values()),'索引记录',len(index['videos']),flush=True)
if __name__=='__main__':main()
