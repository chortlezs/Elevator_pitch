#!/usr/bin/env python3
"""将完整浏览器备份合入仓库标注版本并重建单页。无需依赖网络或外部库。"""
import argparse,datetime,json,re,shutil
from pathlib import Path
BASE=Path(__file__).resolve().parent
PROJECT='05c0d398-6acc-46e8-afa0-d31898494b41'
SEED=BASE/'标注数据/演讲标注.json'
def stable(x):return json.dumps(x,ensure_ascii=False,sort_keys=True)
def load(path):
 x=json.loads(path.read_text(encoding='utf-8-sig'))
 if x.get('schema')!='pitch-atlas-annotations-v1' or x.get('version')!=1 or x.get('project_id')!=PROJECT:raise ValueError('不是本项目的完整标注JSON')
 if set(x.get('records',{}))!={'notes','review_decisions','metadata_decisions'} or any(not isinstance(v,dict) for v in x['records'].values()) or not isinstance(x.get('conflict_history'),list):raise ValueError('三类记录或冲突历史不完整')
 def scan(v):
  if isinstance(v,dict):
   if any(k in ['__proto__','prototype','constructor'] for k in v):raise ValueError('无效字段')
   for z in v.values():scan(z)
  elif isinstance(v,list):
   for z in v:scan(z)
 scan(x)
 for v in x['records']['notes'].values():
  if not isinstance(v,dict):raise ValueError('演讲标注格式错误')
  if 'segmentAnnotations' in v and (not isinstance(v['segmentAnnotations'],list) or any(not isinstance(a,dict) or not all(k in a for k in ['id','dimension','label','start','end']) for a in v['segmentAnnotations'])):raise ValueError('片段标注不完整')
 for bucket in ['review_decisions','metadata_decisions']:
  if any(not isinstance(d,dict) or not isinstance(d.get('source'),str) for d in x['records'][bucket].values()):raise ValueError('裁决源信息缺失')
 return x

def main():
 parser=argparse.ArgumentParser();parser.add_argument('backup',type=Path);parser.add_argument('--conflict',choices=['file','repository']);args=parser.parse_args()
 current=load(SEED);incoming=load(args.backup);merged=json.loads(json.dumps(current));conflicts=[]
 for bucket,rows in incoming['records'].items():
  for key,value in rows.items():
   old=current['records'][bucket].get(key)
   if old is not None and stable(old)!=stable(value):
    conflicts.append((bucket,key))
    if args.conflict:
     merged['conflict_history'].append({'at':datetime.datetime.now().astimezone().isoformat(),'bucket':bucket,'key':key,'chosen':args.conflict,'repository':old,'file':value})
     if args.conflict=='file':merged['records'][bucket][key]=value
   else:merged['records'][bucket][key]=value
 if conflicts and not args.conflict:
  raise SystemExit('发现 '+str(len(conflicts))+' 条冲突，未修改文件。先在网页恢复界面逐项合并；或明确使用 --conflict file / repository，未采用版本仍留历史。')
 for row in incoming['conflict_history']:
  if not any(stable(row)==stable(old) for old in merged['conflict_history']):merged['conflict_history'].append(row)
 merged['saved_at']=incoming.get('saved_at') or datetime.datetime.now().astimezone().isoformat()
 if stable(current)!=stable(merged):
  history=BASE/'历史版本'/('标注JSON合并前_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S'));history.mkdir(parents=True,exist_ok=True);shutil.copy2(SEED,history/SEED.name)
  temp=SEED.with_suffix('.json.tmp');temp.write_text(json.dumps(merged,ensure_ascii=False,indent=2,sort_keys=True)+'\n');temp.replace(SEED)
 from 嵌入标注文件保存 import main as embed
 embed()
 for name in ['Pitch_Atlas_三分钟内数据集.html','演讲训练_demo.html']:
  target=BASE.parent/'output'/name
  if target.exists():shutil.copy2(BASE/'Pitch_Atlas_真实演讲视频库_v2.html',target)
 print('已将三类标注合入演讲标注.json并重建网页。原有冲突版本保留，Git提交由使用者执行。')
if __name__=='__main__':main()
