#!/usr/bin/env python3
"""补齐公开可访问的原生字幕，保留核心样本；仅抓字幕，不绕过登录/风控。"""
import argparse,collections,concurrent.futures,csv,datetime,html,json,re,sys,time
from pathlib import Path

BASE=Path(__file__).resolve().parent
PROJECT=BASE.parent
sys.path.insert(0,str(PROJECT/'temp/caption-runtime'))
import requests
from youtube_transcript_api import YouTubeTranscriptApi

ROOT=BASE/'全库逐字稿'
EXTRA={'A44':'cpSJ9EYK0SY','A45':'nzlPNlVb59U','A46':'-D_ka3z2vYg'}
# Same URL, different candidate titles: verify identity before attaching a transcript.
CONFLICT={'V14','V61'}

def atomic(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(path.suffix+'.tmp')
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    temp.replace(path)

def timestamp(x):
    ms=round(x*1000);h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);s,ms=divmod(ms,1000)
    return f'{h:02}:{m:02}:{s:02}.{ms:03}'

def persist(id,entry):
    atomic(ROOT/'单条JSON'/f'{id}.json',entry)
    segs=entry['segments']
    (ROOT/'VTT').mkdir(exist_ok=True)
    (ROOT/'VTT'/f'{id}.vtt').write_text('WEBVTT\n\n'+'\n\n'.join(f'{timestamp(x["start"])} --> {timestamp(x["end"])}\n{x["text"]}' for x in segs)+'\n',encoding='utf-8')

class Session(requests.Session):
    def __init__(self,id):super().__init__();self.id=id;self.watch=None
    def request(self,*args,**kwargs):
        kwargs.setdefault('timeout',25)
        r=super().request(*args,**kwargs)
        if '/api/timedtext' in r.url and r.ok and r.content:
            (ROOT/'原始字幕').mkdir(parents=True,exist_ok=True)
            ext='json' if r.text.lstrip().startswith('{') else 'xml'
            (ROOT/'原始字幕'/f'{self.id}.{ext}').write_bytes(r.content)
        if '/watch?' in r.url and r.ok:self.watch=r.text
        return r

def metadata(s):
    if not s:return {}
    m=re.search(r'var ytInitialPlayerResponse\s*=\s*',s)
    if not m:return {}
    try:
        player=json.JSONDecoder().raw_decode(s[m.end():])[0];d=player.get('videoDetails') or {}
        return {k:d[k] for k in ['title','author','lengthSeconds','videoId'] if k in d}
    except Exception:return {}

def valid(rows):
    out=[]
    for x in rows:
        start,end=float(x['start']),float(x['end']);text=str(x['text']).strip()
        if text and end>start>=0:out.append({'start':round(start,3),'end':round(end,3),'text':text})
    out.sort(key=lambda x:x['start'])
    if len(' '.join(x['text'] for x in out))<65:raise ValueError('字幕正文过短，需人工判断是否完整')
    return out

def fetch(row):
    id=row['编号'];yt=EXTRA.get(id) or row.get('YouTube_ID')
    if id in CONFLICT:return id,None,{'status':'来源冲突待核对','error':'与另一候选共用视频 ID，但作品题名不同；不自动复用字幕'}
    if not yt:return id,None,{'status':'待解析来源页','error':'候选记录没有已核实的独立 YouTube ID'}
    url='https://www.youtube.com/watch?v='+yt
    client=Session(id)
    try:
        listing=list(YouTubeTranscriptApi(http_client=client).list(yt))
        langs=['zh-Hant','zh-Hans','zh','zh-TW','zh-CN','en','en-US','en-GB','fr'] if re.search('影音|履歷|一分钟',row['作品']) else ['fr','en','en-US','en-GB','zh','zh-Hant','zh-Hans'] if 'révèlent' in row['作品'] else ['en','en-US','en-GB','zh-Hans','zh-Hant','zh','fr']
        tracks=sorted(listing,key=lambda x:(x.is_generated,langs.index(x.language_code) if x.language_code in langs else len(langs)))
        if not tracks:raise ValueError('平台未提供原生字幕轨')
        track=tracks[0];result=track.fetch()
        segs=valid([{'start':x.start,'end':x.start+x.duration,'text':x.text} for x in result])
        kind='自动字幕' if track.is_generated else '人工字幕'
        entry={'status':'已提取字幕，待人工复核','source':f'YouTube {kind} / youtube-transcript-api · {url}','language':track.language_code,'segments':segs,'video_url':url,'caption_type':kind,'review_status':'未逐字校听','timing':'平台句段时间（非词级）','retrieved_at':datetime.datetime.now().astimezone().isoformat(),'source_page':row['观看入口'],'video_metadata':metadata(client.watch)}
        persist(id,entry)
        return id,entry,{'status':'已获取','error':'','source':entry['source'],'segment_count':len(segs)}
    except Exception as e:
        return id,None,{'status':'未取得','error':type(e).__name__+': '+str(e).split('If you are sure')[0].strip()[:700],'video_url':url}

def main():
    p=argparse.ArgumentParser();p.add_argument('--workers',type=int,default=3);p.add_argument('--ids',default='');p.add_argument('--retry',action='store_true');a=p.parse_args()
    ROOT.mkdir(exist_ok=True)
    rows=list(csv.DictReader((BASE/'电梯演讲真实演讲候选库_扩充版.csv').open(encoding='utf-8-sig')))
    pack={'schema':'pitch-transcripts-v1','videos':{}}
    for file in [BASE/'15条逐字稿/电梯演讲字幕库.json',ROOT/'电梯演讲字幕库.json']:
        if file.exists():pack['videos'].update(json.loads(file.read_text(encoding='utf-8-sig'))['videos'])
    auditfile=ROOT/'获取日志.json';audit=json.loads(auditfile.read_text()) if auditfile.exists() else {}
    def save():atomic(ROOT/'电梯演讲字幕库.json',pack);atomic(auditfile,audit)
    chosen=set(a.ids.split(',')) if a.ids else None
    pending=[r for r in rows if not pack['videos'].get(r['编号'],{}).get('segments') and (chosen is None or r['编号'] in chosen) and (a.retry or r['编号'] not in audit)]
    print(f'已有 {len(pack["videos"])} 条，待检查 {len(pending)} 条',flush=True)
    # Small bounded pool for independent public caption requests; no agent delegation.
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as executor:
        futures={executor.submit(fetch,r):r for r in pending}
        for future in concurrent.futures.as_completed(futures):
            id,entry,event=future.result();audit[id]={**event,'checked_at':datetime.datetime.now().astimezone().isoformat()}
            if entry:pack['videos'][id]=entry
            save();print(id,event['status'],event.get('segment_count',''),event.get('error','').replace('\n',' ')[:130],flush=True)
    save();print('当前字幕总数',len(pack['videos']),'句段',sum(len(v['segments']) for v in pack['videos'].values()),flush=True)

if __name__=='__main__':main()
