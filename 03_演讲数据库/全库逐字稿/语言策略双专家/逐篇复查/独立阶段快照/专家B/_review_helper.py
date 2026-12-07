import copy,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
STRATEGY=ROOT/'语言策略双专家'
INPUT=json.loads((STRATEGY/'逐字稿_专家共同输入.json').read_text())
EVIDENCE=json.loads((ROOT/'视频级元数据/共同来源证据.json').read_text())
OUT=STRATEGY/'逐篇复查/专家B'
META=ROOT/'视频级元数据/专家B'
def add(dim,label,quote,reason,uncertain=False,occurrence=0):return dict(dimension=dim,label=label,quote=quote,occurrence=occurrence,reason=reason,uncertain=uncertain)
def field(value,status,evidence,source,alternatives=None):return dict(value=value,status=status,evidence=evidence,source=source,alternatives=alternatives or [])
def review(id,purpose,review_note,remove=None,updates=None,adds=None,aud=None,context=None,fmt=None,notes='',size=None):
 old=json.loads((STRATEGY/'专家B'/(id+'.json')).read_text());new=copy.deepcopy(old);changes=[]
 remove=remove or {};updates=updates or {};adds=adds or []
 anns=[]
 for i,a in enumerate(old['annotations']):
  if i in remove:changes.append('删除'+a['label']+'：'+remove[i]);continue
  if i in updates:
   a=copy.deepcopy(a);a.update(updates[i]);changes.append('修订'+a['label']+'：'+updates[i].get('reason','调整引用范围/不确定状态'))
  anns.append(a)
 for a in adds:anns.append(a);changes.append('增补'+a['label']+'：'+a['reason'])
 text=INPUT[id]['text']
 for a in anns:
  hits=[m.start() for m in re.finditer(re.escape(a['quote']),text)]
  assert hits and a.get('occurrence',0)<len(hits),(id,a['quote'])
 new.update(annotations=anns,self_review={'full_text_checked':True,'changes':changes,'review_note':review_note})
 if notes:new['notes']=(new.get('notes','')+' '+notes).strip()
 (OUT/(id+'.json')).write_text(json.dumps(new,ensure_ascii=False,indent=2))
 e=EVIDENCE[id];r=e['record'];url=r.get('出处') or r['观看入口'];psrc='逐字稿全文；'+r['观看入口'];msrc='既有数据库材料形式/核验备注；'+url
 fields={'purpose':field(purpose,'supported','逐字稿明确陈述研究/推介内容与希望实现的目标；不额外推定融资等请求。',psrc),
  'audience_type':field(*aud) if aud else field(None,'uncertain','现有来源和逐字稿未明确原听众的专业知识构成；不按学术话题推断同行。',msrc,['普通听众','有一定专业知识的非专家','同领域同行','同细分领域同行']),
  'audience_size':field(*size) if size else field(None,'uncertain','没有本轮现场画面或可靠人数资料，无法确定原交流规模；上传平台不作人数证据。',msrc,['单人','小规模','大规模']),
  'context':field(*context) if context else field('竞赛','supported','既有来源将此条标为真实参赛作品；本轮未重新访问来源。',msrc),
  'duration':{**field(r['整片时长秒'],'supported','既有整片时长及依据：'+str(r.get('时长及依据',''))+'；可能含片头片尾，尚未人工划定净演讲。','record.整片时长秒；record.时长及依据；'+r['观看入口']),'scope':'video_runtime'},
  'format':field(*fmt) if fmt else field(None,'uncertain','现有上传记录未说明原交流为现场、直播还是专门预制；本轮未观看原片。',msrc,['线下','线上实时','预录视频'])}
 meta={'id':id,'expert':'B','status':'done','fields':fields,'notes':notes or '依据已存来源和逐字稿判断，未冒充本轮视频观看或来源重访。'}
 (META/(id+'.json')).write_text(json.dumps(meta,ensure_ascii=False,indent=2))
def general(id):
 r=EVIDENCE[id]['record'];return ('普通听众','inferred','全文以生活问题和通俗解释向非专业对象介绍研究，但来源未披露听众实际构成。','逐字稿全文；'+r['观看入口'],['有一定专业知识的非专家'])
def prerecorded(id):
 r=EVIDENCE[id]['record'];return ('预录视频','inferred','既有材料形式称原创科研短片/一分钟参赛视频，推测为预先制作；未核实活动规则与原始呈现。','record.材料形式；'+r.get('出处',r['观看入口']),['线下','线上实时'])
