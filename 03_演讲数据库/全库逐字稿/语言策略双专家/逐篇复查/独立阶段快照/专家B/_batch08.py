from _review_helper import *
def pandemic(id,live=False):
 r=EVIDENCE[id]['record'];return ('预录视频','supported' if live else 'inferred','本条为公开一分钟参赛作品'+('，缓存简介另邀未来五分钟live pitch，二者分开。' if live else '，未直接核实原始拍摄情境，不能仅按上传记录确定。'),'record.材料形式；cached_public_metadata.description；'+r['出处'],[] if live else ['线下'])
def flyer(id):
 r=EVIDENCE[id]['record'];return ('线下','inferred','官方简介为Shark Tank风格/大学电梯演讲竞赛获奖录像；未本轮观看原场地，仍保留预录候选。','cached_public_metadata.description；record.核验备注；'+r['出处'],['预录视频'])
review('V51','推介农村诊所本地营养补充食品加工方案','重读全文；加工厂组成既为方案新信息又近于释义，保留不确定；不扩大到其他未在文本出现配料例证。',fmt=pandemic('V51',True))
review('V52','推介移动诊所改善偏远群体医疗营养可及性','重读全文；you may wonder是间接设问，仍可引发虚拟回应；movable clinic为所指解释但产品定义边界不确定。',updates={2:{'uncertain':True,'reason':'说明Parkers为移动诊所，可作命名释义，也近普通方案介绍，字幕有错识。'}},fmt=pandemic('V52'))
review('V53','倡议采用微量营养素强化食品的社区营养方案','重读全文；called/proposed可能报告过往倡议而非当场请求，保留不确定，不把专业倡议对象认作实际受众。',fmt=pandemic('V53'))
review('V54','推介学校食材包供应及营养成本价值','重读全文；This way归纳前述供应方式的收益，仍可重述，但成本和便利也可能新结论，标不确定。',updates={0:{'uncertain':True,'reason':'将供应方式概括为更鲜/便宜/便利，含收益新信息，重述边界需复核。'}},fmt=pandemic('V54'))
review('V55','推介按需种植与直配模式支持可持续农业','重读全文；our planet是公共共同体指称，our farmers指公司合作方不纳入；技术缩写未释义不补。',fmt=pandemic('V55'))
review('V56','推介大学生活用品订阅服务','重读全文；果篮月订类比和洗护用品例证明确；计算价格的you可能泛指认知操作，保留指称但不当指令。',fmt=flyer('V56'))
review('V57','推介通用鱼饵并寻求生产营销投资','重读全文；两问均为观众虚拟回应，零售链实例清楚；鱼饵仿鱼是产品机制而非话语类比，不补。',fmt=flyer('V57'))
review('V58','推介自动缠绕握力带并寻求股权投资','重读全文；let us face是认知指令及共同知识诉诸，不把受众应同意当客观事实，保留。',fmt=flyer('V58'))
review('V59','推介大学前职业规划平台并寻求资金','重读全文；开头让听众代入新生可保留问句及指称，融资为明示目的但无直接祈使，不强加指令。',fmt=flyer('V59'))
review('V60','推介集成洗手烘干设备并寻求投资','重读全文；Dyson技术是同领域竞品比较，解释性类比范围不够明显，改不确定；谚语共享知识明确。',updates={4:{'uncertain':True,'reason':'以已知Airblade说明烘干机制，但属同类技术比较而非明显跨域解释类比。'}},fmt=flyer('V60'))
review('V62','推介旅行伙伴匹配平台并寻求投资','重读全文；match.com类比与旅行公司例证明确，注册语句为产品使用引导而未必现场请求，标指令不确定；口号祈使也有边界。',updates={2:{'uncertain':True,'reason':'注册流程以祈使呈现，可引导听众想象使用，也可能只演示操作，不等同明确当前行动要求。'},4:{'uncertain':True,'reason':'品牌口号为祈使形式，但实际听众指令功能较弱，保留待核。'}},fmt=flyer('V62'))
review('V63','推介面向女性的应用开发并寻求股权投资','重读全文；性别共同体we未必含全部受众仍不确定；女性也爱技术是项目主张/结尾幽默，旁语不硬判。',fmt=flyer('V63'))
print('B全部117篇')
