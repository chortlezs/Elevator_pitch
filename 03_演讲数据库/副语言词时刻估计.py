#!/usr/bin/env python3
"""以当前音轨生成机器词时刻，供回听定位；非强制对齐，绝不改原字幕。"""
import argparse,datetime,hashlib,json,os,re,sys,time
from pathlib import Path
BASE=Path(__file__).resolve().parent;PROJECT=BASE.parent
sys.path.insert(0,str(PROJECT/'temp/caption-runtime'))
from faster_whisper import WhisperModel
ROOT=BASE/'全库逐字稿/副语言复核'

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--watch',action='store_true');args=ap.parse_args()
 output=ROOT/'机器词时刻';output.mkdir(parents=True,exist_ok=True)
 pack=json.loads((BASE/'全库逐字稿/电梯演讲字幕库.json').read_text())['videos']
 models={};done=set();last=0
 while True:
  index=json.loads((ROOT/'音频索引.json').read_text());available={i:v for i,v in index['videos'].items() if v['status']=='available'}
  pending=[]
  for id,v in sorted(available.items()):
   target=output/(id+'.json')
   if target.exists():
    if json.loads(target.read_text()).get('audio_sha256')==v['sha256']:done.add(id);continue
   pending.append((id,v,target))
  for id,v,target in pending:
   lang=pack[id]['language'].split('-')[0].split('_')[0];lang='en' if lang in ['fil','en'] else lang
   # Existing ASR is not copied: rerun against and hash this exact decoded audio.
   name='base.en' if lang=='en' else 'base'
   if name not in models:
    print('加载词时刻模型',name,flush=True)
    models[name]=WhisperModel(name,device='cpu',compute_type='int8',cpu_threads=3,download_root=str(PROJECT/'temp/asr-models'))
   start=time.monotonic();chunks,info=models[name].transcribe(str(PROJECT/v['path']),language=lang,word_timestamps=True,beam_size=3,vad_filter=True,condition_on_previous_text=False)
   words=[];segments=[]
   for c in chunks:
    segments.append({'start':round(c.start,3),'end':round(c.end,3),'text':c.text})
    for w in c.words or []:
     if w.start is not None and w.end is not None and w.end>w.start and w.word.strip():words.append({'start':round(w.start,3),'end':round(w.end,3),'word':w.word,'probability':round(w.probability,5)})
   data={'video_id':id,'audio_sha256':v['sha256'],'model':name,'language':info.language,
         'status':'机器估计词时刻，未经人工听辨或强制对齐，仅供候选定位','words':words,'segments':segments,
         'created_at':datetime.datetime.now().astimezone().isoformat()}
   tmp=target.with_suffix('.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2));tmp.replace(target)
   done.add(id);print(id,len(words),'词估计',round(time.monotonic()-start,1),'秒',flush=True)
  if not args.watch or index.get('collection_complete') and len(done)>=len(available):break
  time.sleep(4)
 print('词时刻估计完成',len(done),flush=True)
if __name__=='__main__':main()
