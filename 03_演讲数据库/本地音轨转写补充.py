#!/usr/bin/env python3
"""对本次已合法取得的公开音轨补充本地ASR；输出均标待校听。"""
import datetime,importlib.util,json,os,sys,time
from pathlib import Path
PROJECT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(PROJECT/'temp/caption-runtime'))
from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio
BASE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('collector',BASE/'补齐案例库逐字稿.py');c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
model_name=os.environ.get('PITCH_ASR_MODEL','small')
model=WhisperModel(model_name,device='cpu',compute_type='int8',download_root=str(Path('temp/asr-models').resolve()),cpu_threads=int(os.environ.get('PITCH_CPU_THREADS','6')))
print('本地转写模型就绪',flush=True)
ids=sys.argv[1:] or ['A35','C03','C08','C09','V13','V14']
for id in ids:
 if (c.ROOT/'单条JSON'/f'{id}.json').exists():
  if not os.environ.get('PITCH_ASR_RECHECK'):continue
  previous=c.ROOT/'转写复核前';previous.mkdir(exist_ok=True)
  import shutil;shutil.copy2(c.ROOT/'单条JSON'/f'{id}.json',previous/f'{id}.json')
 sourceid='V13' if id=='V14' else id
 meta=json.loads(Path('temp/public-media',sourceid+'.json').read_text())
 files=[x for x in Path('temp/public-media').glob(sourceid+'.*') if x.suffix in ['.m4a','.webm','.mp3','.ogg']]
 if not files:print(id,'无音轨',flush=True);continue
 try:
  audio=decode_audio(str(files[0]),sampling_rate=16000)
  offset=83 if id=='V13' else 320 if id=='V14' else 0
  # The programme chapter includes panel Q&A; keep the full chapter, never call it a verified 2-min sample.
  end=320 if id=='V13' else 543 if id=='V14' else len(audio)/16000
  chunk=audio[round(offset*16000):round(end*16000)]
  start=time.monotonic();segments,info=model.transcribe(chunk,language='zh' if id in ['C08','C09'] else 'en',beam_size=5,vad_filter=True,word_timestamps=False,condition_on_previous_text=False)
  segs=[]
  for x in segments:
   if x.text.strip() and x.end>x.start:
    segs.append({'start':round(x.start+offset,3),'end':round(x.end+offset,3),'text':x.text.strip()})
    if len(segs)%100==0:print(id,'已转写至',round(x.end+offset,1),'秒',flush=True)
  segs=c.valid(segs)
  url=meta.get('webpage_url')
  entry={'status':'本地自动转写，待人工逐字校听','source':f'公开可访问音轨 / faster-whisper {model_name} 本地转写 · {url}','language':info.language,'segments':segs,'video_url':url,'caption_type':'本地ASR','review_status':'未逐字校听；不得当作已校对字幕','timing':'模型句段时间（非词级；未经强制对齐）','retrieved_at':datetime.datetime.now().astimezone().isoformat(),'video_metadata':{'title':meta.get('title'),'author':meta.get('uploader'),'duration':meta.get('duration'),'id':meta.get('id')},'transcription_scope':{'start':offset,'end':end,'description':'节目章节（包含问答，非已核实的纯演讲区间）' if id in ['V13','V14'] else '完整公开视频音轨'}}
  c.persist(id,entry);c.atomic(c.ROOT/'平台日志'/f'{id}.json',{'status':'本地自动转写','segment_count':len(segs),'source':entry['source']})
  print(id,'转写完成',len(segs),'段',round(time.monotonic()-start,1),'秒',flush=True)
 except Exception as e:print(id,type(e).__name__,str(e)[:400],flush=True)
