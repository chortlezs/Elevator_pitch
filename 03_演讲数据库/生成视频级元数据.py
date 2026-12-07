#!/usr/bin/env python3
"""合并双方元数据证据与逐字段讨论，不以两个AI一致替代来源核验。"""
import hashlib,json
from pathlib import Path
BASE=Path(__file__).resolve().parent
ROOT=BASE/'全库逐字稿/视频级元数据'
def read(p):return json.loads(p.read_text(encoding="utf-8"))
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding="utf-8")
def main():
 rule=read(ROOT/'视频级元数据规则.json');sources=read(ROOT/'共同来源证据.json')
 active_fields=[f for f in rule['fields'] if f.get('active_annotation',True)]
 payload={'schema':'pitch-video-metadata-v1','fields':active_fields,'retained_fields':[f for f in rule['fields'] if not f.get('active_annotation',True)],'summary_field':'purpose','purpose_category_source':rule['purpose_category_source'],'reference':rule['reference'],'videos':{},'stats':{}}
 updates=read(ROOT/'补标证据.json')
 discussions={e:read(ROOT/('专家'+e+'_协商结论.json')) for e in ['A','B']}
 stats={'videos':len(sources),'fields':len(sources)*len(active_fields),'statuses':{},'pending_videos':0,'by_field':{f['id']:{'supported':0,'inferred':0,'uncertain':0} for f in active_fields}}
 for id,source in sources.items():
  a=read(ROOT/'专家A'/(id+'.json'));b=read(ROOT/'专家B'/(id+'.json'))
  assert all(v['id']==id and v['status']=='done' for v in [a,b])
  v={'id':id,'title':source['record']['作品'],'scene':source['record']['场景'],'source_url':source['record']['观看入口'],'fields':{}}
  for f in rule['fields']:
   key=f['id'];aa=a['fields'][key];bb=b['fields'][key]
   for x in [aa,bb]:
    assert x['status'] in ['supported','inferred','uncertain'],(id,key,x)
    assert str(x.get('evidence','')).strip(),(id,key,'no evidence')
    if f['type']=='enum':assert x['value'] is None or x['value'] in f['values'],(id,key,x)
    if f['type']=='duration' and x['value'] is not None:assert isinstance(x['value'],(int,float)) and 0<x['value']<=180.05
   da=discussions['A']['videos'][id]['fields'][key];db=discussions['B']['videos'][id]['fields'][key]
   for x in [da,db]:
    assert x['status'] in ['supported','inferred','uncertain']
    assert x.get('reason')
    if f['type']=='enum':assert x.get('value') is None or x['value'] in f['values']
   if f['type']=='duration':
    assert da.get('value') is None or da['value']==source['record']['整片时长秒'],(id,'discussion duration mismatch')
    assert db.get('value') is None or db['value']==source['record']['整片时长秒'],(id,'discussion duration mismatch')
   agreed=da.get('value')==db.get('value') and da['status']==db['status']
   value=da.get('value') if agreed else None
   evidence_status=da['status'] if agreed else 'uncertain'
   status='依据支持' if agreed and value is not None and evidence_status=='supported' else '一致推断' if agreed and value is not None and evidence_status=='inferred' else '待确认'
   notes=[]
   for x in [da,db]:
    if x['reason'] not in notes:notes.append(x['reason'])
   alternatives=list(dict.fromkeys([z for x in [aa,bb,da,db] for z in ([x.get('value')] if x.get('value') is not None else [])+x.get('alternatives',[]) if z is not None]))
   sig=hashlib.sha256(json.dumps([id,key,aa,bb,da,db],ensure_ascii=False,sort_keys=True).encode()).hexdigest()
   v['fields'][key]={'a':aa,'b':bb,'a_final':da,'b_final':db,'value':value,'status':status,'evidence_status':evidence_status,'agreed':agreed,'pending':status!='依据支持','alternatives':alternatives,'discussion':'；'.join(notes),'signature':sig}
   update=updates.get(id,{}).get(key)
   if update:
    assert update['value'] in f['values'] and update['source'] and update['evidence'],(id,key)
    item=v['fields'][key]
    if item['status']!='依据支持' or update.get('researcher_confirmed'):
     item.update(value=update['value'],status='依据支持',evidence_status='supported',pending=False,
                 discussion=item['discussion']+'；补标依据：'+update['evidence']+' '+update['source'],supplement=update)
     status,evidence_status='依据支持','supported'
   if f.get('active_annotation',True):
    stats['statuses'][status]=stats['statuses'].get(status,0)+1
    stats['by_field'][key][evidence_status]+=1
  v['notes_a']=a.get('notes','');v['notes_b']=b.get('notes','')
  stats['pending_videos']+=any(v['fields'][f['id']]['pending'] for f in active_fields);payload['videos'][id]=v
 payload['stats']=stats
 dump(ROOT/'双专家视频级元数据.json',payload)
 print(json.dumps(stats,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
