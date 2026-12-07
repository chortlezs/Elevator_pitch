import json,pathlib,html,collections,re,statistics
P=pathlib.Path(__file__).resolve().parent; Q=P/'全库逐字稿'; O=P/'数据分析'
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
R=load(O/'分析事件.json'); M=load(Q/'视频级元数据/双专家视频级元数据.json')['videos']; T=load(Q/'电梯演讲字幕库.json')['videos']; ids=sorted({r['video'] for r in R}); L=[r for r in R if r['mode']=='语言']; C=load(O/'共现计数.json')
def e(x):return html.escape(str(x))
def card(title,body,conclusion,note=''):
 return '<article class="ac"><h3>'+e(title)+'</h3>'+body+'<p class="ac-result">'+e(conclusion)+'</p>'+('<details><summary>统计口径</summary><p>'+e(note)+'</p></details>' if note else '')+'</article>'
def bars(vals,percent=False):
 mx=100 if percent else max([v for _,v in vals]+[1]); return '<div class="bars">'+''.join('<div class="barrow"><span>'+e(k)+'</span><div class="track"><i style="width:'+str(v/mx*100)+'%"></i></div><b>'+f'{v:.1f}%'+ '</b></div>' if percent else '<div class="barrow"><span>'+e(k)+'</span><div class="track"><i style="width:'+str(v/mx*100)+'%"></i></div><b>'+str(v)+'</b></div>' for k,v in vals)+'</div>'
def heat(xs,ys,values):
 s='<div class="heatwrap"><div class="heat" style="grid-template-columns:150px repeat('+str(len(xs))+',minmax(80px,1fr))"><b></b>'+''.join('<b>'+e(x)+'</b>' for x in xs)
 for y,row in zip(ys,values):
  s+='<b>'+e(y)+'</b>'
  for v in row:s+='<span style="background:rgba(42,111,168,'+str(.06+.82*v/100)+');color:'+('#fff' if v>55 else '#18344b')+'" title="'+e(y)+'：'+f'{v:.1f}%">'+f'{v:.1f}%</span>'
 return s+'</div></div>'
parts=['<h1>数据分析</h1><h2>01 时间戳关联</h2>']
sc=collections.Counter(M[i]['scene'] for i in ids)
parts+=[card('案例构成',bars(list(sc.items())),f'创业与项目 {sc.get("创业与项目推介",0)} 条、学术 {sc.get("学术推介",0)} 条、求职与个人 {sc.get("求职与个人推介",0)} 条。组间规模不同，后续以组内覆盖率比较。')]
coverage=[('逐字稿',sum(bool(T.get(i,{}).get('segments')) for i in ids)),('一致语言策略',len({r['video'] for r in L})),('一致副语言',len({r['video'] for r in R if r['mode']=='副语言'}))]
parts+=[card('可关联的数据覆盖',bars(coverage),f'当前 {len(ids)} 条视频可通过视频 ID 连接；共 {len(L)} 个语言策略事件、{len(R)-len(L)} 个副语言事件。非语言暂未加入。','覆盖表示有数据，不代表每秒均已标注。语言时间为字幕区间，副语言为机器估计时间；纳入双 AI 一致标签。')]
parts+=['<h2>02 描述性统计</h2>']
for mode in ['语言','副语言']:
 rr=[r for r in R if r['mode']==mode]; keys=sorted({(r['dimension'],r['label']) for r in rr}); vals=[]; pos=[]; ys=[]
 for dim,lab in keys:
  z=[r for r in rr if (r['dimension'],r['label'])==(dim,lab)]; vals.append((dim+' '+lab,len({r['video'] for r in z})/len(ids)*100)); ys.append(dim+' '+lab); pos.append([sum(min(2,int(r['position']*3))==b for r in z)/len(z)*100 for b in range(3)])
 vals.sort(key=lambda v:v[1],reverse=True)
 parts+=[card(mode+'标签的案例覆盖率',bars(vals,True),f'{vals[0][0]}覆盖最广（{vals[0][1]:.1f}%），{vals[-1][0]}覆盖较少（{vals[-1][1]:.1f}%）。频率描述样本中的使用情况，不代表效果排名。','分母为117条视频；每条视频同标签最多计一次。副语言正常状态也计入，不能与强调类标签混为一类。')]
 dominant=sorted([(max(v),y,['前段','中段','后段'][v.index(max(v))]) for y,v in zip(ys,pos)],reverse=True)
 v,y,b=dominant[0]
 parts+=[card(mode+'事件在演讲中的位置',heat(['前 1/3','中 1/3','后 1/3'],ys,pos),f'{y}的位置分布最集中，{v:.1f}%的事件落在{b}。这是区间位置分布，尚不能据此认定表达功能。','每行以该标签全部事件为分母；使用事件中点在本视频字幕起止范围中的相对位置，三段等长。')]
parts+=['<h2>03 跨模态共现</h2>']
xs=sorted({x['dimension']+' '+x['paraverbal'] for x in C}); ys=sorted({x['language'] for x in C}); lookup={(x['language'],x['dimension']+' '+x['paraverbal']):x['count']/x['denominator']*100 for x in C}; vs=[[lookup.get((y,x),0) for x in xs] for y in ys]
strong=max(C,key=lambda x:x['count']/x['denominator'])
parts+=[card('语言 × 副语言时间重叠',heat(xs,ys,vs),f'{strong["language"]}与{strong["paraverbal"]}的事件重叠比例最高，为{strong["count"]}/{strong["denominator"]}（{strong["count"]/strong["denominator"]*100:.1f}%）。该结果定位可回看的片段，不证明两种表达存在功能上的配合。','分母为该行语言策略事件数；正长度时间交集计一次，同一副语言标签不重复计数。长语言片段更容易重叠。')]
# within-language case cooccurrence
sets={y:{r['video'] for r in L if r['label']==y} for y in ys}; jacc=[[100*len(sets[a]&sets[b])/len(sets[a]|sets[b]) if sets[a]|sets[b] else 0 for b in ys] for a in ys]; pairs=[(jacc[i][j],a,b) for i,a in enumerate(ys) for j,b in enumerate(ys) if j>i]; best=max(pairs)
parts+=[card('语言策略的案例共现',heat(ys,ys,jacc),f'{best[1]}与{best[2]}的案例集合重叠最高（Jaccard {best[0]:.1f}%）。这表示两者常出现在同一视频，不要求在同一句出现。','Jaccard＝同时包含两标签的视频数 / 至少包含任一标签的视频数。对角线为自身比较。')]
parts+=['<h2>04 跨情境比较</h2>']
for field,title in [('scene','交流目的大类'),('audience_type','受众类型'),('context','交流情境'),('format','交流形式')]:
 groups=collections.defaultdict(list)
 for i in ids:
  f=M[i]['fields'].get(field,{}); val=M[i]['scene'] if field=='scene' else (f.get('value') if f.get('evidence_status')=='supported' else None)
  if val:groups[str(val)].append(i)
 for mode in ['语言','副语言']:
  rr=[r for r in R if r['mode']==mode]; labels=sorted({r['dimension']+' '+r['label'] for r in rr}); vals=[]
  for lab in labels: vals.append([100*len({r['video'] for r in rr if r['dimension']+' '+r['label']==lab and r['video'] in members})/len(members) for members in groups.values()])
  differences=sorted([(max(v)-min(v),lab,v) for lab,v in zip(labels,vals)],reverse=True) if groups else []
  if not groups:continue
  delta,lab,v=differences[0]; names=list(groups)
  conclusion=f'{lab}的组间覆盖率差最大：{names[v.index(max(v))]} {max(v):.1f}%，{names[v.index(min(v))]} {min(v):.1f}%，相差{delta:.1f}个百分点。' if len(groups)>1 else '当前只有一个有依据支持的分组，无法进行组间比较。'
  conclusion+=f' 本图纳入{sum(map(len,groups.values()))}/117条；差异不等于情境的因果作用。'
  parts+=[card(title+' × '+mode,heat([k+' · n='+str(len(v)) for k,v in groups.items()],labels,vals),conclusion,'组内至少出现一次该标签的视频比例；受众、情境和形式仅采用依据支持的元数据。样本小的组比例不稳定；讲者、来源、主题与时长未控制。')]
parts+=['<details><summary>查看事件与完整计数</summary><p><a href="数据分析/分析事件.json" download>分析事件</a> · <a href="数据分析/共现计数.json" download>共现计数</a></p></details>']
css='''<style id="analysis-charts">#view-analysis{max-width:1180px;margin:auto}.ac{background:white;border:1px solid #e1e7ee;border-radius:18px;padding:26px;margin:20px 0}.ac h3{margin:0 0 24px}.ac-result{background:#eef5fb;border-left:3px solid #397bad;padding:14px 18px;line-height:1.7}.barrow{display:grid;grid-template-columns:180px 1fr 70px;gap:14px;align-items:center;margin:13px 0;font-size:14px}.track{height:14px;background:#eff3f6;border-radius:5px;overflow:hidden}.track i{display:block;height:100%;background:#367fad;border-radius:5px}.heatwrap{overflow:auto}.heat{display:grid;gap:4px;min-width:580px;font-size:12px}.heat b{padding:9px;align-self:center}.heat span{text-align:center;padding:13px 5px;border-radius:5px}.ac details{font-size:12px;color:#657488}.ac details p{max-width:900px}@media(max-width:650px){.ac{padding:14px}.barrow{grid-template-columns:120px 1fr 55px;gap:6px}}</style>'''
f=P/'Pitch_Atlas_真实演讲视频库_v2.html'; s=f.read_text(encoding='utf-8'); s=re.sub(r'<section id="view-analysis".*?</section>','<section id="view-analysis" class="view research">'+''.join(parts)+'</section>',s,flags=re.S); s=re.sub(r'<style id="analysis-charts">.*?</style>','',s,flags=re.S); s=s.replace('</head>',css+'</head>',1); s=s.replace('<span class="progress-check" role="img" aria-label="未勾选"></span><span>04 开展跨案例分析</span>','<span class="progress-check checked" role="img" aria-label="已勾选">✓</span><span>04 开展跨案例分析</span>');f.write_text(s,encoding='utf-8');print('charts',s.count('class="ac"'))
