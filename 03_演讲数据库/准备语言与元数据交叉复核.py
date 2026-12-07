#!/usr/bin/env python3
"""独立全文复查完成后冻结自查结果，供两位专家交叉检查；不替代讨论。"""
import importlib.util,json,shutil
from pathlib import Path
BASE=Path(__file__).resolve().parent
ROOT=BASE/'全库逐字稿'
LS=ROOT/'语言策略双专家';ROUND=LS/'逐篇复查';META=ROOT/'视频级元数据'
def read(p):return json.loads(p.read_text())
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2))
def main():
 ids=read(LS/'逐字稿_专家共同输入.json');source=read(ROOT/'电梯演讲字幕库.json')['videos']
 spec=importlib.util.spec_from_file_location('strategy',BASE/'生成语言策略双专家.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
 rules=read(LS/'语言策略编码规则.json');valid={d['id']:d['labels'] for d in rules['dimensions']}
 comparisons={}
 for id in ids:
  v={};text,pos=mod.canonical_map(source[id]['segments'])
  for e in ['A','B']:
   p=ROUND/('专家'+e)/(id+'.json');a=read(p)
   assert a['status']=='done' and a['self_review']['full_text_checked']
   v[e]=[mod.locate(a,text,pos,source[id]['segments'],e,id,i,valid) for i,a in enumerate(a['annotations'])]
   m=read(META/('专家'+e)/(id+'.json'));assert m['status']=='done'
   for f in read(META/'视频级元数据规则.json')['fields']:
    x=m['fields'][f['id']];assert x.get('evidence') and x.get('source')
    if f['type']=='enum':assert x['value'] is None or x['value'] in f['values'],(id,e,f,x)
  comparisons[id]={'title':ids[id]['title'],'annotations_a':v['A'],'annotations_b':v['B'],'groups':mod.compare(id,v['A'],v['B'])}
 for root in [ROUND,META]:
  frozen=root/'独立阶段快照';frozen.mkdir(exist_ok=True)
  for e in ['A','B']:
   dest=frozen/('专家'+e)
   if not dest.exists():shutil.copytree(root/('专家'+e),dest)
 packet={'schema':'pitch-language-self-review-comparison-v1','videos':comparisons}
 dump(ROUND/'独立复查比较.json',packet)
 print('117稿双方自查及元数据完成，已冻结独立版本并生成比较包。')
if __name__=='__main__':main()
