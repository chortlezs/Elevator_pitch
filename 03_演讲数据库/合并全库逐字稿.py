#!/usr/bin/env python3
"""将新增字幕嵌入原单页；不覆写浏览器已有字幕、标注或15条研究样本。"""
import collections,copy,csv,datetime,json,re,shutil,zipfile
from pathlib import Path

BASE=Path(__file__).resolve().parent
ROOT=BASE/'全库逐字稿'
PAGE=BASE/'Pitch_Atlas_真实演讲视频库_v2.html'

def writejson(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def main():
 rows=list(csv.DictReader((BASE/'电梯演讲真实演讲候选库_扩充版.csv').open(encoding='utf-8-sig')))
 active_ids={r['编号'] for r in rows}
 original=json.loads((BASE/'15条逐字稿/电梯演讲字幕库.json').read_text(encoding='utf-8-sig'))
 pack={'schema':original['schema'],'videos':{i:copy.deepcopy(v) for i,v in original['videos'].items() if i in active_ids}}
 for f in sorted((ROOT/'单条JSON').glob('*.json')):
  if f.stem in active_ids and f.stem not in original['videos']:pack['videos'][f.stem]=json.loads(f.read_text(encoding='utf-8-sig'))
 # V12 and V61 are confirmed to be the same Dayton clip; preserve aliases explicitly.
 if 'V12' in pack['videos'] and 'V61' in active_ids:
  v=copy.deepcopy(pack['videos']['V12']);v['duplicate_of']='V12';v['identity_note']='原候选V12和V61均指向2013 BPC Elevator Pitch Winner；同一视频只计一个来源。';pack['videos']['V61']=v
 audit=json.loads((ROOT/'获取日志.json').read_text())
 for f in (ROOT/'平台日志').glob('*.json'):audit[f.stem]=json.loads(f.read_text())
 reasons={
 'A06':('已下架','平台明确提示版权移除，未尝试绕过。'),
 'A27':('私密视频','平台明确提示 private，未访问私人内容。'),
 'A37':('私密视频','平台明确提示 private，未访问私人内容。'),
 'A42':('视频不可用','平台返回 VideoUnavailable，未取得字幕或音轨。'),
 'C23':('因隐私申诉下架','平台明确提示因第三方隐私申诉不可用。'),
 'C12':('平台访问限制','普通浏览器可打开页面，但未登录播放器明确仅试看30秒；未取得完整字幕或音轨，不绕过登录限制。'),
 'C13':('平台访问限制','普通浏览器可打开页面，但未登录播放器明确仅试看30秒；未取得完整字幕或音轨，不绕过登录限制。'),
 'C17':('来源身份待核对','原记录为2025 A，当前主办方页面仅有宣传片及2026决赛录像，不能据此匹配。'),
 'C18':('来源身份待核对','原记录为2025 B，当前主办方页面仅有宣传片及2026决赛录像，不能据此匹配。'),
 'C19':('来源身份待核对','原记录为2025决赛，当前主办方页面为2026决赛，未擅自替换。'),
 }
 for i in range(25,33):reasons['V'+str(i)]=('来源页访问限制','UC Davis 来源页返回 Cloudflare 403；未提取到可靠的独立作品视频地址。')
 for id,v in pack['videos'].items():
  if id in original['videos']:continue
  if v.get('caption_type')=='本地ASR':
   v['review_status']='自动转写未逐字校听；人名、术语和数字待核对'
   if not v['source'].startswith('本地自动转写（未校听）'):
    v['source']='本地自动转写（未校听） · '+v['source']
   if id in ['C08','C09']:v['review_status']='中文自动转写，含疑似人名与专有词识别误差，需重点逐字校听'
  m=v.get('video_metadata',{});duration=float(m.get('lengthSeconds') or m.get('duration') or 0)
  if duration and any(x['end']>duration for x in v['segments']):v['timing_note']='保留原轨时间；部分末尾字幕结束时间超过平台元数据时长，待播放核实，不据此推定词界。'
  if id in ['C16','C20']:v['scope_note']='比赛合集完整转写；尚未拆分并核实各讲者区间，不视作单条30秒至2分钟演讲。'
  if id in ['V13','V14']:v['scope_note']='按原节目公开章节切分，包含问答；时间相对原视频，非纯演讲片段。'
  if id in ['A35','C03']:
   v['coverage_note']='已对完整音轨转写；尾部无文本区间另经语音活动检测未发现语音，仍需人工回听确认音乐/片尾。'
 for id in ['A44','A45','A46']:
  if id in pack['videos']:pack['videos'][id]['identity_note']='已在原候选的主办方单场页面解析并核对嵌入视频。'
 for id,v in original['videos'].items():assert pack['videos'][id]==v
 writejson(ROOT/'电梯演讲字幕库.json',pack)
 # Exports include the original core and aliases as well as newly retrieved records.
 (ROOT/'VTT').mkdir(exist_ok=True)
 def ts(value):
  ms=round(value*1000);hours,ms=divmod(ms,3600000);minutes,ms=divmod(ms,60000);seconds,ms=divmod(ms,1000)
  return f'{hours:02}:{minutes:02}:{seconds:02}.{ms:03}'
 for id,v in pack['videos'].items():
  (ROOT/'VTT'/f'{id}.vtt').write_text('WEBVTT\n\n'+'\n\n'.join(ts(x['start'])+' --> '+ts(x['end'])+'\n'+x['text'] for x in v['segments'])+'\n',encoding='utf-8')
 (ROOT/'带时间逐字稿').mkdir(exist_ok=True)
 for id,v in pack['videos'].items():
  lines=['# '+id,'',v['source'],'',v.get('review_status',v.get('status','')),'']
  for x in v['segments']:lines.append(f"[{x['start']:.3f}–{x['end']:.3f} 秒] {x['text'].replace(chr(10),' ')}")
  (ROOT/'带时间逐字稿'/f'{id}.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
 statuses=[]
 for row in rows:
  id=row['编号'];v=pack['videos'].get(id);event=audit.get(id,{})
  status,reason=('已获取',v.get('review_status') or v.get('status','')) if v else reasons.get(id,('未取得',event.get('error','未取得可验证的字幕正文')))
  statuses.append({'编号':id,'场景':row['场景'],'作品':row['作品'],'状态':status,'字幕类型':v.get('caption_type','原有核心字幕') if v else '', '句段数':len(v['segments']) if v else 0,'说明':reason,'视频地址':v.get('video_url',row['观看入口']) if v else row['观看入口'],'原候选页面':row['观看入口'],'重复来源':v.get('duplicate_of','') if v else ''})
 with (ROOT/'逐字稿补齐清单.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(statuses[0]));w.writeheader();w.writerows(statuses)
 # Add a separate import before pilot annotations; txImportPackObject already skips existing browser segments.
 text=PAGE.read_text(encoding='utf-8-sig')
 # Keep a resolved playback URL only for newly imported records; preserve user-edited records.
 old="installVideoTranscript(id,v.segments,v.source||'批量字幕库',v.language);added++"
 new="installVideoTranscript(id,v.segments,v.source||'批量字幕库',v.language);const imported=getNote(id);if(v.video_url)imported.transcriptVideoUrl=v.video_url;if(v.review_status)imported.transcriptReviewStatus=v.review_status;saveRubric();added++"
 if old in text:text=text.replace(old,new,1)
 text=text.replace("let url=String(r['观看入口']||'');try", "let url=String(getNote(r['编号']).transcriptVideoUrl||r['观看入口']||'');try",1)
 block='/* full-library-transcripts:start */\ntxImportPackObject('+json.dumps(pack,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')+');\n/* full-library-transcripts:end */\n'
 missingmap={x['编号']:{'status':x['状态'],'reason':x['说明']} for x in statuses if not x['句段数']}
 block=block.replace('/* full-library-transcripts:end */','const fullLibraryMissing='+json.dumps(missingmap,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')+';\n/* full-library-transcripts:end */')
 text=re.sub(r'/\* full-library-transcripts:start \*/[\s\S]*?/\* full-library-transcripts:end \*/\n?','',text)
 assert text.count('const pilotAnnotations=')==1
 text=text.replace('const pilotAnnotations=',block+'const pilotAnnotations=',1)
 placeholder='该视频尚未取得带时间戳的逐字稿'
 # Fit actual blockers into the existing empty-state copy, without adding a new panel.
 old="${tr?'该文本还没有时间戳':'"+placeholder+"'}</b><p>"
 new="${tr?'该文本还没有时间戳':esc(fullLibraryMissing[id]?.status||'"+placeholder+"')}</b>${fullLibraryMissing[id]?'<p>'+esc(fullLibraryMissing[id].reason)+'</p>':''}<p>"
 if old in text:text=text.replace(old,new,1)
 PAGE.write_text(text,encoding='utf-8')
 # Rebuild optional annotations from the reviewed source after transcript updates.
 if (ROOT/'新增102条语言初标.json').exists():
  from 嵌入全库语言初标 import main as embed_language_annotations
  embed_language_annotations()
 if (ROOT/'演讲专家复核.json').exists():
  from 嵌入演讲专家复核 import main as embed_expert_review
  embed_expert_review()
 report={'total_records':len(rows),'records_with_transcripts':len(pack['videos']),'new_records':len(pack['videos'])-len(original['videos']),'segments':sum(len(x['segments']) for x in pack['videos'].values()),'caption_types':dict(collections.Counter(x.get('caption_type','原有核心字幕') for x in pack['videos'].values())),'missing':[x for x in statuses if not x['句段数']],'duplicates':[x for x in statuses if x['重复来源']]}
 policyfile=BASE/'三分钟数据集筛选.json'
 if policyfile.exists():
  policy=json.loads(policyfile.read_text(encoding='utf-8-sig'))
  assert set(policy['included_ids'])==active_ids,'当前CSV与三分钟筛选清单不一致，请先重新筛选。'
  assert set(pack['videos'])==active_ids,'当前数据集缺少字幕。'
  report.update({'max_seconds':180,'duration_screened':True,'original_candidate_count':len(policy['decisions']),'excluded_count':len(policy['excluded_ids']),'pending_count':len(policy['pending_ids']),'scene_counts':dict(collections.Counter(r['场景'] for r in rows)),'review_note':policy['scope_note']})
 writejson(ROOT/'补齐统计.json',report)
 print(json.dumps({k:v for k,v in report.items() if k not in ['missing','duplicates']},ensure_ascii=False))
 print('未取得',[x['编号'] for x in report['missing']])

if __name__=='__main__':main()
