#!/usr/bin/env python3
"""从原140条候选筛选有时长依据、具逐字稿的独立三分钟内演讲。"""
import collections,copy,csv,json,re
from pathlib import Path

BASE=Path(__file__).resolve().parent
ARCHIVE=BASE/'历史版本/20261207_三分钟筛选前'
ROOT=BASE/'全库逐字稿'
JSON=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))

def write_csv(path,rows,fields):
 with path.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)

def main():
 candidates=list(csv.DictReader((ARCHIVE/'电梯演讲真实演讲候选库_扩充版.csv').open(encoding='utf-8-sig')))
 transcripts=JSON(ARCHIVE/'全库逐字稿/电梯演讲字幕库.json')['videos']
 evidence=JSON(BASE/'三分钟时长核查依据.json');play=evidence['playback']
 explicit={'C16':'287秒，多人赛事合集，未核实并切出独立演讲。',
           'C20':'5979秒（约100分钟），整场赛事录像，非单条电梯演讲。',
           'V13':'节目章节83–320秒，共237秒，含主持/评委问答，未核实纯演讲边界。',
           'V14':'节目章节320–543秒，共223秒，含主持/评委问答，未核实纯演讲边界。',
           'V61':'与V12共用同一视频2sE5UXVIkz0，仅保留V12，不重复计数。'}
 formal=[];audit=[];pending=[];excluded=[]
 for row in candidates:
  id=row['编号'];v=transcripts.get(id,{});meta=v.get('video_metadata',{})
  duration=None;source='';scope=v.get('transcription_scope',{})
  if id in play:
   duration=float(play[id]['duration']);source='既有浏览器媒体播放检查'
  elif meta.get('lengthSeconds') is not None or meta.get('duration') is not None:
   duration=float(meta.get('lengthSeconds') or meta['duration']);source='原视频平台播放器元数据'
  elif id in evidence and evidence[id].get('metadata',{}).get('lengthSeconds'):
   duration=float(evidence[id]['metadata']['lengthSeconds']);source='本轮补查原视频播放器元数据'
  if scope and scope.get('start',0)>0:
   duration=float(scope['end'])-float(scope['start']);source='原节目公开章节起止，不是纯演讲边界'
  if id in explicit:status='排除';reason=explicit[id]
  elif not v.get('segments'):status='待补证据';reason='尚未取得可用逐字稿及/或完整视频访问；不纳入当前可用数据集。'
  elif duration is None:status='待补证据';reason='只有字幕，缺少可靠的视频总时长，不用最后字幕时间冒充片长。'
  elif duration>180:status='排除';reason=f'视频/片段{duration:g}秒，超过180秒；未核实独立完整演讲边界。'
  else:status='纳入';reason='独立视频，平台/播放时长不超过180秒，已取得带时间逐字稿；内容质量及字幕仍待复核。'
  record={'编号':id,'场景':row['场景'],'作品':row['作品'],'筛选结论':status,'时长秒':round(duration,3) if duration is not None else '',
          '时长依据':source,'说明':reason,'字幕句段数':len(v.get('segments',[])),
          '视频地址':v.get('video_url',row['观看入口'])}
  audit.append(record)
  if status=='纳入':
   row=copy.deepcopy(row);row['整片时长秒']=round(duration,3);row['时长状态']=source+'（未逐条重新完整播放）'
   row['时长及依据']=f'{duration:.3f}'.rstrip('0').rstrip('.')+'秒 · '+source
   row['样本时长类别']='三分钟内（≤180秒）';row['数据集筛选结论']=status;row['数据集筛选说明']=reason
   if v.get('video_url'):
    row['观看入口']=v['video_url']
    if 'youtube.com/watch?v=' in v['video_url']:
     row['YouTube_ID']=v['video_url'].split('v=')[-1].split('&')[0];row['视频平台']='YouTube'
   if id=='C15':
    row['作品']='BioMed Career Fest 2025 · Holly Chapman'
    row['访问形式']='独立视频';row['材料形式']='真实职业推介参赛录像／单人'
    row['核验备注']='本轮核实链接是Holly Chapman单人参赛录像，平台时长121秒；旧播放列表标签已修正。'
   formal.append(row)
  elif status=='排除':excluded.append(row)
  else:pending.append(row)
 fields=list(candidates[0])+['数据集筛选结论','数据集筛选说明']
 write_csv(BASE/'电梯演讲真实演讲候选库_扩充版.csv',formal,fields)
 write_csv(BASE/'三分钟内电梯演讲数据集.csv',formal,fields)
 write_csv(BASE/'待补证据候选.csv',pending,list(candidates[0]))
 write_csv(BASE/'排除的长录像与重复记录.csv',excluded,list(candidates[0]))
 write_csv(ROOT/'三分钟筛选清单.csv',audit,list(audit[0]))
 policy={'updated_at':'2026-12-07','rule':'独立电梯演讲，已取得带时间逐字稿且可核实视频/演讲时长≤180秒；不强制接近三分钟；不将字幕尾点当片长；排除未切分长合集和重复。',
         'max_seconds':180,'included_ids':[r['编号'] for r in formal],
         'excluded_ids':[r['编号'] for r in audit if r['筛选结论']=='排除'],
         'pending_ids':[r['编号'] for r in audit if r['筛选结论']=='待补证据'],
         'decisions':audit,'counts':dict(collections.Counter(r['筛选结论'] for r in audit)),
         'scope_note':'此处纳入表示通过时长、独立来源及字幕可用性初筛，不代表已完成人工内容核验或字幕校听。'}
 (BASE/'三分钟数据集筛选.json').write_text(json.dumps(policy,ensure_ascii=False,indent=2),encoding='utf-8')
 # Stable case IDs remain unchanged. Only the active page dataset is replaced.
 page=BASE/'Pitch_Atlas_真实演讲视频库_v2.html';text=page.read_text(encoding='utf-8-sig')
 text,n=re.subn(r'(<script id="dataset" type="application/json">)[\s\S]*?(</script>)',lambda m:m[1]+json.dumps(formal,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')+m[2],text,count=1)
 assert n==1
 text=text.replace('<option value="core">本轮 15 条</option><option value="all">全部候选</option>',
                   '<option value="all" selected>三分钟内数据集</option><option value="core">原15条试标样本</option>')
 page.write_text(text,encoding='utf-8')
 print('筛选结论',policy['counts']);print('纳入场景',dict(collections.Counter(r['场景'] for r in formal)))
 print('排除',policy['excluded_ids']);print('待补证据',policy['pending_ids'])

if __name__=='__main__':main()
