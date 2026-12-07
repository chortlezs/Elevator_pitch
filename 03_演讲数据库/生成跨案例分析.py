import json,pathlib,collections,statistics,html,re,shutil
P=pathlib.Path('03_演讲数据库'); Q=P/'全库逐字稿'; out=P/'数据分析'; out.mkdir(exist_ok=True)
def load(p): return json.loads(p.read_text(encoding='utf-8-sig'))
L=load(Q/'语言策略双专家/双专家语言策略标注.json')['videos']; M=load(Q/'视频级元数据/双专家视频级元数据.json')['videos']; T=load(Q/'电梯演讲字幕库.json')['videos']; A=load(Q/'副语言复核/双专家副语言复核.json')['videos']; N=load(Q/'副语言复核/双专家讨论/副语言协商结果.json')['videos']
ids=sorted(set(L)&set(M)&set(T)); rows=[]; audit=[]
for i in ids:
 affected=set(N.get(i,{}).get('affected_annotation_ids',[]))
 ls=[dict(x,label=x['a_label'],mode='语言') for x in L[i]['groups'] if x.get('expert_agreed') and x.get('a_label')==x.get('b_label')]
 ps=[dict(x,label=x['a_label'],mode='副语言') for x in A.get(i,{}).get('matches',[]) if x['a_id'] not in affected and x['b_id'] not in affected and x['a_label']==x['b_label']]
 ps += [dict(x,mode='副语言') for x in N.get(i,{}).get('consensus_annotations',[])]
 seg=T[i]['segments']; lo=min(x['start'] for x in seg); hi=max(x['end'] for x in seg)
 for x in ls+ps:
  if x['end']<=x['start']: continue
  rows.append(dict(video=i,scene=M[i]['scene'],label=x['label'],mode=x['mode'],start=x['start'],end=x['end'],position=max(0,min(1,((x['start']+x['end'])/2-lo)/(hi-lo))),quote=x.get('quote',''),dimension=x.get('dimension',''),uncertain=x.get('needs_verification',False)))
 audit.append([i,len(seg),len(ls),len(ps)])
(out/'分析事件.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
def esc(x): return html.escape(str(x))
def table(head,rs): return '<div class="analysis-scroll"><table><thead><tr>'+''.join('<th>'+esc(h)+'</th>' for h in head)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+str(c)+'</td>' for c in r)+'</tr>' for r in rs)+'</tbody></table></div>'
def rate(n,d): return f'{n}/{d} · {n/d*100:.1f}%' if d else '无可用样本'
parts=['<h1>数据分析</h1><p>117 条案例 · 双 AI 一致标注纳入主分析 · 2026-12-07 数据快照</p><p>按用户口径纳入双方同标签的一致结果，包括一致但证据待核项；双方共同不确定且未给定标签的项目不计入。此快照读取仓库数据，不读取浏览器尚未同步的个人裁决。非语言尚未完成，不作零值处理。</p>']
parts+=['<h2>01 时间戳关联</h2>', '<p>以视频 ID 连接逐字稿、语言策略、副语言与视频级元数据。语言时间为字幕句段范围，副语言为机器估计时间；只分析区间交集，不将其解释为精确词级同步。</p>']
parts+=[table(['视频数','字幕句段','一致语言策略事件','一致副语言事件'],[[len(ids),sum(x[1] for x in audit),sum(x[2] for x in audit),sum(x[3] for x in audit)]])]
parts+=['<details><summary>逐视频覆盖明细</summary>'+table(['视频','字幕句段','语言策略','副语言'],audit)+'</details>','<h2>02 描述性统计</h2><p>案例覆盖率以 117 条为分母；同一视频重复出现只计一次覆盖。事件数保留重复，不能用于比较策略有效性。位置按字幕起止范围归一化，分为前、中、后三等份；不是预设的修辞阶段。语言表覆盖理解与参与策略，不将未复核的 MIT 初标混入双 AI 一致统计。</p>']
for mode in ['语言','副语言']:
 rr=[r for r in rows if r['mode']==mode]; labels=sorted(set((r['dimension'],r['label']) for r in rr)); stats=[]
 for dim,lab in labels:
  z=[r for r in rr if r['dimension']==dim and r['label']==lab]; bins=[sum(min(2,int(r['position']*3))==b for r in z) for b in range(3)]
  stats.append([esc(dim+' '+lab),len(z),rate(len(set(r['video'] for r in z)),len(ids)),' / '.join(map(str,bins))])
 parts+=['<h3>'+mode+'</h3>',table(['子维度','事件数','案例覆盖率','前 / 中 / 后（事件数）'],stats)]
parts+=['<h2>03 跨模态共现</h2><p>每个语言策略事件作为一次观察，检查其时间区间是否与副语言事件有正长度交集；每种副语言标签最多记一次。分母为该语言策略事件数，非独立样本，不做显著性检验。长句和高频声音标签更容易重叠；共现不能证明语义配合或教学价值。</p>']
langs=[r for r in rows if r['mode']=='语言']; pars=collections.defaultdict(list)
for r in rows:
 if r['mode']=='副语言': pars[r['video']].append(r)
co=collections.Counter(); examples={}; denom=collections.Counter(r['label'] for r in langs)
for r in langs:
 hit={(p['dimension'],p['label']) for p in pars[r['video']] if min(r['end'],p['end'])>max(r['start'],p['start'])}
 for dim,lab in hit:
  key=(r['label'],dim,lab); co[key]+=1; examples.setdefault(key,r)
cr=[]
for key,n in co.most_common(24):
 r=examples[key]; url=M[r['video']]['source_url']; url+=('&' if '?' in url else '?')+'t='+str(int(r['start']))+'s'
 cr.append([esc(key[0]),esc(key[1]+' '+key[2]),rate(n,denom[key[0]]),f'<a href="{esc(url)}" target="_blank" rel="noopener">{r["video"]} · {r["start"]:.2f}–{r["end"]:.2f}s</a><br>'+esc(r['quote'])])
parts+=[table(['语言策略','重叠的副语言','事件重叠比例','证据示例（原视频）'],cr),'<p>显示事件重叠数最多的 24 种组合；完整计数见下载。非语言不纳入本轮共现。</p>']
parts+=['<h2>04 跨情境比较</h2><p>比较单位为视频，指标为某标签在该组至少出现一次的比例。场景使用既有分类；受众、情境和交流形式仅纳入元数据中依据支持的值，推断及未知单列排除。不同组的讲者、主题、时长及来源同时变化，因此这些差异只能描述样本，不能归因为受众效应。</p>']
ll=sorted(set(r['label'] for r in langs)); findings=[]
for field,title in [('scene','交流目的大类（场景）'),('audience_type','受众类型'),('context','交流情境'),('format','交流形式')]:
 groups=collections.defaultdict(list)
 for i in ids:
  f=M[i]['fields'].get(field,{})
  val=M[i]['scene'] if field=='scene' else (f.get('value') if f.get('evidence_status')=='supported' else None)
  if val: groups[str(val)].append(i)
 parts+=['<h3>'+title+'</h3><p>可分组 '+str(sum(map(len,groups.values())))+'/117；未纳入 '+str(117-sum(map(len,groups.values())))+'。</p>']
 gr=[]
 for lab in ll:
  vals=[]
  for name,vs in groups.items():
   n=len({r['video'] for r in langs if r['label']==lab and r['video'] in vs}); vals.append(rate(n,len(vs)))
  gr.append([esc(lab)]+vals)
 parts+=[table(['语言策略']+[esc(k)+' n='+str(len(v)) for k,v in groups.items()],gr)]
 if field=='scene':
  for lab in ll:
   rates=[(len({r['video'] for r in langs if r['label']==lab and r['video'] in vs})/len(vs),name) for name,vs in groups.items()]; rates.sort(); findings.append((rates[-1][0]-rates[0][0],lab,rates[-1],rates[0]))
parts+=['<h3>本轮可报告的差异</h3><ul>']
for delta,lab,high,low in sorted(findings,reverse=True)[:3]: parts+=['<li>'+esc(f'{lab}：{high[1]}案例覆盖率 {high[0]*100:.1f}%，{low[1]} {low[0]*100:.1f}%，相差 {delta*100:.1f} 个百分点。需回看代表案例与反例，不能据此判断哪类演讲更好。')+'</li>']
parts+=['</ul><p>下一步定性回看须检查致谢中的观众指称、修辞问句与实际互动的区别，并核对长区间造成的偶然重叠；当前没有将这些统计提升为设计策略。</p><p><a href="数据分析/分析事件.json" download>下载纳入事件</a> · <a href="数据分析/共现计数.json" download>下载全部共现计数</a></p>']
(out/'共现计数.json').write_text(json.dumps([dict(language=k[0],dimension=k[1],paraverbal=k[2],count=v,denominator=denom[k[0]]) for k,v in co.items()],ensure_ascii=False,indent=2),encoding='utf-8')
f=P/'Pitch_Atlas_真实演讲视频库_v2.html'; s=f.read_text(encoding='utf-8'); 
backup=pathlib.Path(__import__('os').environ['TEMP'])/'pitch-before-analysis.html.bak'
if not backup.exists(): shutil.copy2(f,backup)
s=re.sub(r'<section id="view-analysis".*?</section>', '', s, flags=re.S)
s=s.replace('<button class="tab" data-tab="analysis">数据分析</button>', '')
s=s.replace('data-tab="research">研究进展与结果','data-tab="research">研究进展'); start=s.index('<section id="view-research"'); end=s.index('</section>',start)+len('</section>'); old=s[start:end]; cut=old.index('</ol>')+5; s=s[:start]+old[:cut]+'</section>'+s[end:]
s=s.replace('<button class="tab" data-tab="research">研究进展</button>','<button class="tab" data-tab="research">研究进展</button><button class="tab" data-tab="analysis">数据分析</button>')
s=s.replace('<section id="view-research"','<section id="view-analysis" class="view research">'+''.join(parts)+'</section><section id="view-research"',1)
s=s.replace('</head>','<style>#view-analysis{max-width:1200px;margin:auto}#view-analysis h2{margin-top:44px;border-top:1px solid #ddd;padding-top:24px}#view-analysis p{line-height:1.8;color:#536070}.analysis-scroll{overflow:auto}.analysis-scroll td{max-width:480px;vertical-align:top}.analysis-scroll tbody tr:nth-child(even){background:#f5f7fa}</style></head>',1); f.write_text(s,encoding='utf-8')
print('videos',len(ids),'events',len(rows),'cooccurrences',len(co)); print(sorted(findings,reverse=True)[:3])

__import__('runpy').run_path(str(P/'可视化跨案例分析.py'))
