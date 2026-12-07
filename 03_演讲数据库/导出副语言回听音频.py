#!/usr/bin/env python3
"""把已分析的精确WAV制作低码率回听副本；原始测量仍指向WAV哈希。"""
import concurrent.futures,json,sys,wave,hashlib
from pathlib import Path
BASE=Path(__file__).resolve().parent;PROJECT=BASE.parent
sys.path.insert(0,str(PROJECT/'temp/caption-runtime'))
import av,numpy as np
ROOT=BASE/'全库逐字稿/副语言复核';OUT=BASE/'副语言音频'
def convert(item):
 id,v=item
 if v['status']!='available':return None
 target=OUT/(id+'.mp3');stamp=OUT/(id+'.source.json')
 if target.exists() and stamp.exists() and json.loads(stamp.read_text()).get('wav_sha256')==v['sha256']:return id
 source=PROJECT/v['path']
 with wave.open(str(source),'rb') as w:audio=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2');sr=w.getframerate()
 with av.open(str(target),'w') as c:
  stream=c.add_stream('libmp3lame',rate=sr);stream.bit_rate=48000;stream.layout='mono'
  for i in range(0,len(audio),sr):
   frame=av.AudioFrame.from_ndarray(audio[i:i+sr][None,:],format='s16',layout='mono');frame.sample_rate=sr
   for packet in stream.encode(frame):c.mux(packet)
  for packet in stream.encode(None):c.mux(packet)
 stamp.write_text(json.dumps({'video_id':id,'wav_sha256':v['sha256'],'mp3_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'purpose':'回听副本，声学测量基于原WAV','source':v['source']},ensure_ascii=False,indent=2))
 return id
def main():
 OUT.mkdir(exist_ok=True);d=json.loads((ROOT/'音频索引.json').read_text())
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:ids=[x for x in pool.map(convert,d['videos'].items()) if x]
 print('已制作回听音频',len(ids),'条，MB',round(sum(p.stat().st_size for p in OUT.glob('*.mp3'))/1e6,2))
if __name__=='__main__':main()
