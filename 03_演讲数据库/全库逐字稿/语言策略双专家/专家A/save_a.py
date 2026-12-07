from pathlib import Path
import json
ROOT=Path(__file__).resolve().parent
DATA=json.loads((ROOT.parent/'逐字稿_专家共同输入.json').read_text())
LABELS={'例':('LCOMP','举例'),'定':('LCOMP','定义'),'比':('LCOMP','类比'),'述':('LCOMP','重述'),'称':('LENG','观众指称'),'令':('LENG','指令'),'问':('LENG','提问'),'共':('LENG','诉诸共享知识'),'旁':('LENG','附带评论')}
def save(id,rows,notes=''):
 out=[]
 for row in rows:
  key,quote,reason,*extra=row
  uncertain=bool(extra[0]) if extra else False
  occurrence=extra[1] if len(extra)>1 else 0
  assert quote in DATA[id]['text'],(id,quote)
  d,l=LABELS[key]
  out.append(dict(dimension=d,label=l,quote=quote,occurrence=occurrence,reason=reason,uncertain=uncertain))
 (ROOT/(id+'.json')).write_text(json.dumps(dict(id=id,expert='A',status='done',annotations=out,notes=notes),ensure_ascii=False,indent=2))
