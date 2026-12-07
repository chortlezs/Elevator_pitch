#!/usr/bin/env python3
"""交付当前三分钟内数据集；长录像与旧交付保留在历史归档。"""
import json,shutil,zipfile
from pathlib import Path

BASE=Path(__file__).resolve().parent
PROJECT=BASE.parent
ROOT=BASE/'全库逐字稿'
OUT=PROJECT/'output'

def main():
 OUT.mkdir(exist_ok=True)
 archive=BASE/'历史版本/20261207_三分钟筛选前/旧交付文件'
 archive.mkdir(parents=True,exist_ok=True)
 stale=['Pitch_Atlas_逐字稿补齐版.html','全库逐字稿与采集记录.zip',
        '电梯演讲_全库逐字稿.json','逐字稿补齐清单.csv','逐字稿补齐结果.md']
 for name in stale:
  old=OUT/name
  if old.exists():
   if not (archive/name).exists():shutil.copy2(old,archive/name)
   old.unlink()
 exports=[(BASE/'Pitch_Atlas_真实演讲视频库_v2.html','Pitch_Atlas_三分钟内数据集.html'),
          (ROOT/'电梯演讲字幕库.json','三分钟内电梯演讲逐字稿.json'),
          (BASE/'三分钟内电梯演讲数据集.csv','三分钟内电梯演讲数据集.csv'),
          (ROOT/'三分钟筛选清单.csv','三分钟筛选清单.csv'),
          (ROOT/'三分钟数据集说明.md','三分钟数据集说明.md')]
 for name in ['语言初标导入包.json','语言标注明细.csv','语言初标特殊情况.md','演讲专家复核_diff.csv','演讲专家复核_diff.md','演讲专家复核说明.md','未标部分作用解释.csv','分歧裁决使用说明.md']:
  if (ROOT/name).exists():exports.append((ROOT/name,name))
 strategy_root=ROOT/'语言策略双专家'
 if (strategy_root/'双专家语言策略标注.json').exists():
  for src in strategy_root.glob('*.json'):
   if src.name not in ['逐字稿_专家共同输入.json']:exports.append((src,src.name))
 metadata_root=ROOT/'视频级元数据'
 # Existing user annotation backups must never be overwritten by an empty project template.
 annotation_out=OUT/'标注数据';annotation_out.mkdir(exist_ok=True)
 for src in (BASE/'标注数据').glob('*'):
  dest=annotation_out/src.name
  if src.is_file() and not dest.exists():shutil.copy2(src,dest)
 for src,name in exports:shutil.copy2(src,OUT/name)
 audio_review=ROOT/'副语言复核'
 if (audio_review/'双专家副语言统计.json').exists():
  for name in ['副语言双专家_diff.csv','双专家副语言说明.md','副语言待讨论_diff.md','副语言量规修订说明.md','副语言逐字稿对应标注.csv']:
   if (audio_review/name).exists():shutil.copy2(audio_review/name,OUT/name)
  negotiation=audio_review/'双专家讨论'
  for name in ['副语言协商逐项结果.csv','需用户裁决.csv','副语言协商结果.md','双专家协商说明.md']:
   if (negotiation/name).exists():shutil.copy2(negotiation/name,OUT/name)
  # Relative playback companions keep standalone HTML copies usable offline.
  if (BASE/'副语言音频').exists():shutil.copytree(BASE/'副语言音频',OUT/'副语言音频',dirs_exist_ok=True)
 with zipfile.ZipFile(OUT/'三分钟内电梯演讲数据集.zip','w',zipfile.ZIP_DEFLATED) as z:
  for f in ROOT.rglob('*'):
   if f.is_file():z.write(f,str(f.relative_to(ROOT)))
  for name in ['补齐案例库逐字稿.py','合并全库逐字稿.py','筛选三分钟数据集.py','导出三分钟数据集.py','生成全库语言初标.py','嵌入全库语言初标.py','生成演讲专家复核.py','嵌入演讲专家复核.py','专家复核展示.js','专家复核展示.css','分歧裁决工作台.js','分歧裁决工作台.css','嵌入分歧裁决工作台.py','生成语言策略双专家.py','嵌入语言策略双专家.py','语言策略双专家展示.js','语言策略双专家展示.css','生成视频级元数据.py','嵌入视频级元数据.py','视频级元数据展示.js','视频级元数据展示.css','准备语言与元数据交叉复核.py','嵌入标注文件保存.py','标注文件保存.js','标注文件保存.css','合并标注版本.py']:
   z.write(BASE/name,'脚本/'+name)
  z.write(PROJECT/'temp/verify_three_minute_dataset.py','验证/verify_three_minute_dataset.py')
  if (PROJECT/'temp/verify_expert_review.py').exists():z.write(PROJECT/'temp/verify_expert_review.py','验证/verify_expert_review.py')
  if (PROJECT/'temp/verify_disagreement_queue.py').exists():z.write(PROJECT/'temp/verify_disagreement_queue.py','验证/verify_disagreement_queue.py')
  for f in (BASE/'标注数据').glob('*'):
   if f.is_file():z.write(f,'标注数据/'+f.name)
  if (PROJECT/'temp/verify_annotation_files.py').exists():z.write(PROJECT/'temp/verify_annotation_files.py','验证/verify_annotation_files.py')
  if (PROJECT/'temp/verify_metadata_peer_tab.py').exists():z.write(PROJECT/'temp/verify_metadata_peer_tab.py','验证/verify_metadata_peer_tab.py')
  if (PROJECT/'temp/verify_simplified_database.py').exists():z.write(PROJECT/'temp/verify_simplified_database.py','验证/verify_simplified_database.py')
  for name in ['verify_inline_metadata.py','verify_compact_adjudication.py','verify_adjudication_retention.py']:
   if (PROJECT/'temp'/name).exists():z.write(PROJECT/'temp'/name,'验证/'+name)
  z.write(PROJECT/'TODO.md','项目进度.md')
  if (audio_review/'双专家副语言统计.json').exists():
   z.write(BASE/'Pitch_Atlas_真实演讲视频库_v2.html','Pitch_Atlas_三分钟内数据集.html')
   for name in ['准备副语言音频.py','副语言词时刻估计.py','副语言专家A检测.py','副语言专家B检测.py','比较副语言双专家.py','导出副语言回听音频.py','嵌入副语言复核.py','副语言复核展示.js','副语言复核展示.css','副语言语句对齐.py','按修订量规重算副语言.py','修订副语言量规.py','副语言量规_用户修订.json','副语言专家A分歧复查.py','副语言专家B分歧复查.py','生成副语言协商结果.py','副语言协商展示.js']:
    if (BASE/name).exists():z.write(BASE/name,'脚本/'+name)
   for f in (BASE/'副语言音频').glob('*.mp3'):z.write(f,'副语言音频/'+f.name)
   if (PROJECT/'temp/verify_paralanguage_review.py').exists():z.write(PROJECT/'temp/verify_paralanguage_review.py','验证/verify_paralanguage_review.py')
   if (PROJECT/'temp/verify_revised_prosody.py').exists():z.write(PROJECT/'temp/verify_revised_prosody.py','验证/verify_revised_prosody.py')
 # The previous training demo stays available, with the same training code and updated library.
 if (OUT/'演讲训练_demo.html').exists():shutil.copy2(BASE/'Pitch_Atlas_真实演讲视频库_v2.html',OUT/'演讲训练_demo.html')
 sourcezip=OUT/'演讲训练_demo源码.zip'
 if sourcezip.exists():
  with zipfile.ZipFile(sourcezip,'w',zipfile.ZIP_DEFLATED) as z:
   z.write(BASE/'Pitch_Atlas_真实演讲视频库_v2.html','03_演讲数据库/Pitch_Atlas_真实演讲视频库_v2.html')
   for f in (PROJECT/'05_AI训练系统').rglob('*'):
    if f.is_file() and '__pycache__' not in str(f):z.write(f,str(f.relative_to(PROJECT)))
   for name in ['AGENTS.md','TODO.md','README.md']:z.write(PROJECT/name,name)
   for name in ['三分钟内电梯演讲数据集.csv','三分钟数据集筛选.json','合并全库逐字稿.py','导出三分钟数据集.py','生成全库语言初标.py','嵌入全库语言初标.py','生成演讲专家复核.py','嵌入演讲专家复核.py','专家复核展示.js','专家复核展示.css','副语言复核展示.js','副语言复核展示.css','嵌入副语言复核.py','副语言量规_用户修订.json','分歧裁决工作台.js','分歧裁决工作台.css','嵌入分歧裁决工作台.py','生成语言策略双专家.py','嵌入语言策略双专家.py','语言策略双专家展示.js','语言策略双专家展示.css','生成视频级元数据.py','嵌入视频级元数据.py','视频级元数据展示.js','视频级元数据展示.css','准备语言与元数据交叉复核.py','嵌入标注文件保存.py','标注文件保存.js','标注文件保存.css','合并标注版本.py']:
    z.write(BASE/name,'03_演讲数据库/'+name)
   for f in (BASE/'标注数据').glob('*'):
    if f.is_file():z.write(f,'03_演讲数据库/标注数据/'+f.name)
   z.write(ROOT/'电梯演讲字幕库.json','03_演讲数据库/全库逐字稿/电梯演讲字幕库.json')
   for name in ['新增102条语言初标.json','语言初标判读.json','语言初标统计.json','演讲专家复核判读.json','演讲专家复核.json','演讲专家复核统计.json']:
    if (ROOT/name).exists():z.write(ROOT/name,'03_演讲数据库/全库逐字稿/'+name)
   if strategy_root.exists():
    for f in strategy_root.rglob('*'):
     if f.is_file():z.write(f,'03_演讲数据库/全库逐字稿/语言策略双专家/'+str(f.relative_to(strategy_root)))
   if metadata_root.exists():
    for f in metadata_root.rglob('*'):
     if f.is_file():z.write(f,'03_演讲数据库/全库逐字稿/视频级元数据/'+str(f.relative_to(metadata_root)))
   z.write(ROOT/'三分钟数据集说明.md','三分钟数据集说明.md')
 for name in ['三分钟内电梯演讲数据集.zip','演讲训练_demo源码.zip']:
  if (OUT/name).exists():
   with zipfile.ZipFile(OUT/name) as z:assert z.testzip() is None
 stats=json.loads((ROOT/'补齐统计.json').read_text())
 print('已交付',stats['records_with_transcripts'],'条',stats['segments'],'段')
 print('\n'.join(p.name for p in OUT.iterdir() if p.is_file()))

if __name__=='__main__':main()
