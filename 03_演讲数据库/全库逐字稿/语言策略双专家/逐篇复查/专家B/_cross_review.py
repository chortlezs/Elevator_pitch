import copy,json,re
from pathlib import Path
R=Path(__file__).resolve().parents[3];S=R/'语言策略双专家';O=S/'逐篇复查/专家B'
C=json.loads((S/'逐篇复查/独立复查比较.json').read_text())['videos'];I=json.loads((S/'逐字稿_专家共同输入.json').read_text());result={};ch={}
for id,v in C.items():
 p=O/(id+'.json');d=json.loads(p.read_text());ch[id]=[]
 aa={a['id']:a for a in v['annotations_a']};bb={a['id']:a for a in v['annotations_b']}
 def key(a):return (a['dimension'],a['label'],a['quote'],a.get('occurrence',0))
 # Only unambiguous one-to-one comparable ranges; semantic exceptions are handled below.
 for g in v['groups']:
  a=aa.get(g['a_id']);b=bb.get(g['b_id'])
  if not a or not b or a['label']!=b['label']:continue
  current=next((x for x in d['annotations'] if (x['dimension'],x['label'],x['quote'],x.get('occurrence',0))==(b['dimension'],b['label'],b['normalized_quote'],b.get('occurrence',0))),None)
  if not current:continue
  uncertain=a['uncertain'] or b['uncertain']
  if current['uncertain']!=uncertain:current['uncertain']=uncertain;ch[id].append('交叉核对后保留双方任一未消除的不确定：'+current['label'])
  if a['canonical_start']==b['canonical_start'] and a['canonical_end']==b['canonical_end']:continue
  if id in ['A02','A46','C22','V12','V33','V49']:continue
  chosen=a if len(a['normalized_quote'])>=len(b['normalized_quote']) else b
  if current['quote']!=chosen['normalized_quote']:
   current['quote']=chosen['normalized_quote'];current['occurrence']=chosen.get('occurrence',0);ch[id].append('同标签完整分句范围统一：'+current['label'])
 result[id]=d

def remove(id,label,contains,reason):
 d=result[id];old=d['annotations'];new=[a for a in old if not(a['label']==label and contains in a['quote'])]
 if len(new)!=len(old):d['annotations']=new;ch[id].append('交叉撤下'+label+'：'+reason)
def add(id,dim,label,quote,reason,uncertain=False):
 if any(a['dimension']==dim and a['label']==label and a['quote']==quote for a in result[id]['annotations']):return
 result[id]['annotations'].append(dict(dimension=dim,label=label,quote=quote,occurrence=0,reason=reason,uncertain=uncertain));ch[id].append('交叉增补'+label+'：'+reason)
def update(id,label,contains,**changes):
 a=next((a for a in result[id]['annotations'] if a['label']==label and contains in a['quote']),None)
 if a:a.update(changes);ch[id].append('交叉修订'+label+'：'+changes.get('reason','统一完整分句或不确定状态'))
# Jointly discussed semantic decisions.
update('A01','类比','battery',uncertain=True,reason='塑料是实际电池原料，电池待建的拟像也可能只是转化潜力陈述，类比边界仍不确定。')
remove('A02','类比',"Without them",'两个独立参照分别记录，避免一条跨两种解释。')
add('A02','LCOMP','类比',"Without them, we'd be trying to speak a foreign language with little more than trial and error.",'以陌生语言解释缺模型时理解细菌的困难。')
add('A02','LCOMP','类比','these models creation and analysis serve as biological. Rosetta Stones','以罗塞塔石碑解释模型解码作用。')
add('A03','LENG','观众指称','with microwaves, you can actually push these whirlpools or vortices into a magnetic storm','实验you可能为观众代入，也可能仅泛指操作人员。',True)
update('A03','类比','djinn in a bottle',uncertain=True,reason='瓶中精灵可解释随机性被捕获利用，也可能只是装饰隐喻，保留边界。')
remove('A29','提问','how have the salamanders','此处在介绍研究问题而非明确向当前听众发问。')
update('A13','定义','conversational interface',uncertain=True,reason='avatar对会话界面作释义，但也近于产品描述，保留定义边界。')
add('A25','LCOMP','定义','automated Predators a robotic herin and novel Falcon programmed with Arduino to mimic natural predation threats','用同位描述说明自动化捕食者为程序化机器人，鸟名错识不影响候选识别。',True)
add('A26','LENG','附带评论','to be or not to be','展示头骨时暂插戏剧性玩笑，偏离扫描机制主线。')
add('A31','LCOMP','举例','user experiences such as agent likeability','以智能体喜好度举例说明用户体验。')
add('A31','LCOMP','定义','alone or the control condition','alone组与对照条件的命名关系，亦可能只是组别名称，保留待核。',True)
remove('A32','类比','patchwork','只是装饰性社会隐喻，缺清楚阐释关系。')
add('A36','LCOMP','举例','sociocultural factors like family expectations gender roles and stigma','以家庭期待、性别角色、污名说明社会文化因素。')
add('A38','LENG','观众指称','thanks for watching','直接面向观看者致谢但省略you，指称边界不确定。',True)
add('A41','LENG','观众指称',"now I'll show you the behind",'可能向观众展示幕后，也可能片中人物对话，字幕不完整。',True)
update('A44','指令','imagine',quote='To put it simple, imagine we have a tank of molten salt with two rod connected to a power source.')
add('A44','LENG','观众指称','On one side we have iron ore.','共享想象槽罐场景的we将听众纳入解释。')
# A45 segmentation of two adjacent audience-directed clauses.
update('A45','观众指称','When you dropped',quote='When you dropped it into a recycling bin, you probably felt good')
add('A45','LENG','观众指称',"we've all been told the same story.",'we all把听众纳入共同回收叙事。')
add('A45','LENG','诉诸共享知识','Of course, using a catalyst make the process less energy intensive and ultimately greener.','Of course将催化剂节能呈现为已知，但也可能强调断言，保留边界。',True)
add('A45','LCOMP','重述',"yesterday's body will become tomorrow's bottle, and that's the vision of moving towards a circular economy and sustainability.",'以瓶子的循环场景解释循环经济，亦可能新增愿景，字幕body错识。',True)
# Merge the opening baking comparison and extension into one explanatory event.
remove('A46','类比','similar to making a cake','与后续完整烘焙场景为同一解释事件，合并避免重复。')
update('A46','类比','Imagine you are making a cake',quote="Because making it is similar to making a cake. This looks like a badly burnt cake. It looks pretty under UV, but yeah. So it is made in a graphite oven. Imagine you are making a cake, which is sealed, and you use $10,000 of raw material, and then you open up and found out, OK, it got burnt or it got cracked. That's what happens in silicon carbide processes.",reason='将封闭晶体生长过程与高成本烘焙失败完整对应，按同一延展类比事件记录。')
add('A46','LENG','附带评论','It looks pretty under UV, but yeah.','暂插对样品外观的轻松评价。')
remove('A52','定义',"they're known",'危害与持久性是物质性质陈述，非充分术语释义。')
add('A53','LENG','观众指称',"we can transform one of the world's largest industries into part of the climate solution.",'we可指共同气候行动者或研究团队，保留不确定。',True)
add('A54','LCOMP','举例','diseases like cancers','以癌症说明失调导致的疾病。')
update('A55','类比','cells do not follow',uncertain=True,reason='不守规则的拟人表述用于解释细胞异常，也可能一般修辞，保留边界。')
add('C24','LCOMP','举例','I collaborated with my team to create a lot of engaging tick tocks some of them go viral and have almost half a million views','以具体合作视频说明前述摄影剪辑能力；经历与例证边界保留。',True)
add('C26','LCOMP','举例',"I've done so many programs from spots volunteering professional costs multimedia even a technical professional organization and many more",'列举多种活动说明programs，但字幕错识且可能仅履历列表。',True)
update('C22','观众指称','welcome to my channel',quote='welcome to my channel thank you so much for watching this video',uncertain=False,reason='同一欢迎致谢开场直接面向观看者。')
remove('C22','观众指称','thank you so much for watching this video','欢迎致谢同一开场已包含，去除重复。')
add('C22','LENG','观众指称','welcome to my channel thank you so much for watching this video','直接欢迎并感谢当前观看者。')
add('C31','LENG','观众指称','hi there thanks for watching','直接欢迎观看者并致谢，省略you的边界仍待核。',True)
add('C32','LENG','附带评论',"except I'm not as old and huge and able to be seen from out of space",'比较大堡礁后插入年龄体型玩笑，关系旁语功能可疑，保留待核。',True)
update('V01','指令','You remove',uncertain=True,reason='产品操作演示you可引导想象，但非明确要求当前听众实际操作。')
update('V01','观众指称',"We're getting 3 days",uncertain=True,reason='we为潜在用户群，是否包含当前比赛听众未核。')
update('V09','举例',"there's pull support",uncertain=True,reason='列现有解决方案可为举例，亦可能方案清单，且pull错识。')
update('V09','观众指称','our boats',uncertain=True,reason='our为船主群体，是否当前听众仍未明。')
update('V11','重述',"That's right",uncertain=True,reason='把杯广告概括为品牌到手的口号，存在普通价值口号边界。')
add('V16','LCOMP','举例','can result from traumatic brain injuries, stroke and cardiac arrest.','以创伤中风心搏骤停说明导致颅压升高的情形。')
add('V18','LCOMP','举例','lift a glass, tie your shoes, or even just reach something on the shelf.','具体日常任务说明前述肩袖损伤的困难。')
update('V45','重述','Saturday inconvenience',uncertain=True)
update('V48','定义','Cassava',uncertain=True)
update('V49','观众指称','we have all been',quote='we have all been on a self-loathing journey that has caused several people to lose their lives, left many disadvantaged and others restricted.')
# No separate with-your segment nested inside one same clause already marked in B.
for id,d in result.items():
 for a in d['annotations']:
  hits=list(re.finditer(re.escape(a['quote']),I[id]['text']));assert hits and a.get('occurrence',0)<len(hits),(id,a['quote'])
 seen=set();unique=[]
 for a in d['annotations']:
  k=(a['dimension'],a['label'],a['quote'],a.get('occurrence',0))
  if k not in seen:seen.add(k);unique.append(a)
 d['annotations']=unique
 d['cross_review']={'note':'逐稿对照双方独立意见、全文与规则；一对一非实质范围统一，实质不确定和未采纳意见保留，不以一致当人工确认。','changes':ch[id]}
 (O/(id+'.json')).write_text(json.dumps(d,ensure_ascii=False,indent=2))
print('B 117篇交叉检查已保存',sum(len(d['annotations']) for d in result.values()),'条')
