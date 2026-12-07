import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
SOURCE=json.loads((ROOT/'逐字稿_专家共同输入.json').read_text())
def save(id, rows, notes=''):
 anns=[]
 for row in rows:
  label,quote,reason,*rest=row
  assert quote in SOURCE[id]['text'],(id,quote)
  occ=rest[0] if rest and isinstance(rest[0],int) and not isinstance(rest[0],bool) else 0
  uncertain=rest[-1] if rest and isinstance(rest[-1],bool) else False
  anns.append(dict(dimension='LCOMP' if label in ['举例','定义','类比','重述'] else 'LENG',label=label,quote=quote,occurrence=occ,reason=reason,uncertain=uncertain))
 obj=dict(id=id,expert='B',status='done',annotations=anns,notes=notes)
 (ROOT/'专家B'/f'{id}.json').write_text(json.dumps(obj,ensure_ascii=False,indent=2))
