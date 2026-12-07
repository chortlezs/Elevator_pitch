#!/usr/bin/env python3
"""嵌入完整标注备份/恢复/可选文件自动写入，按用户JSON构建可迁移网页。"""
import json,re
from pathlib import Path
BASE=Path(__file__).resolve().parent
PAGE=BASE/'Pitch_Atlas_真实演讲视频库_v2.html'
SEED=BASE/'标注数据/演讲标注.json'
PANEL='''<details class="annotation-menu" id="annotationMenu"><summary class="top-action">导出 / 备份</summary><div class="annotation-menu-panel"><button type="button" id="exportBtn">导出数据 CSV</button><button type="button" id="annotationConnect">关联标注文件</button><button type="button" id="annotationSync">同步标注文件</button><button type="button" id="annotationDownload">下载完整备份</button><button type="button" id="annotationRestoreOpen">恢复标注备份</button><button type="button" id="annotationMergeProject" hidden>合并仓库标注</button><button type="button" id="annotationCheckpoint">恢复前快照</button><span id="annotationSaveStatus" role="status"></span><input type="file" accept=".json,application/json" id="annotationRestoreInput" hidden></div></details>'''
DIALOG='''<dialog id="annotationRestore" class="annotation-restore" aria-labelledby="annotationRestoreTitle"><h3 id="annotationRestoreTitle">合并标注备份</h3><p id="annotationRestoreSummary"></p><div id="annotationRestoreConflicts"></div><p role="status" id="annotationRestoreMessage"></p><footer><button type="button" id="annotationRestoreApply">合并到当前浏览器</button><button type="button" id="annotationRestoreCancel">取消</button></footer></dialog>'''
def compact(x):return json.dumps(x,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
def main():
 text=PAGE.read_text();seed=json.loads(SEED.read_text());assert seed['schema']=='pitch-atlas-annotations-v1' and seed['project_id']=='05c0d398-6acc-46e8-afa0-d31898494b41'
 assert set(seed['records'])=={'notes','review_decisions','metadata_decisions'}
 text=re.sub(r'<!-- annotation-savebar:start -->[\s\S]*?<!-- annotation-savebar:end -->\n?','',text)
 # The full-width savebar is removed; existing persistence lives in a closed header menu.
 text=re.sub(r'<!-- annotation-menu:start -->[\s\S]*?<!-- annotation-menu:end -->','',text)
 header=re.search(r'<header class="top">[\s\S]*?</header>',text);assert header
 text=text[:header.start()]+'<header class="top"><div class="top-inner"><div class="brand">电梯演讲数据库</div><!-- annotation-menu:start -->'+PANEL+'<!-- annotation-menu:end --></div></header>'+text[header.end():]
 # Remove the user-marked scope/filter/sort/reset controls rather than leaving hidden inputs.
 for control in ['sampleScope','scene','language','access','sort']:
  text=re.sub(r'<select\b[^>]*id="'+control+r'"[^>]*>[\s\S]*?</select>','',text)
 text=re.sub(r'<button\b[^>]*id="clear"[^>]*>[\s\S]*?</button>','',text)
 legacy=text.find('const opts=[...new Set(data.map(')
 if legacy>=0:
  end=text.index('const videoSelect=',legacy)
  text=text[:legacy]+"q('search').oninput=e=>{state.search=e.target.value.trim().toLowerCase();state.page=1;renderData()};q('pager').onclick=e=>{const p=e.target.closest('[data-page]');if(p&&!p.disabled){state.page=+p.dataset.page;renderData();q('view-data').scrollIntoView({behavior:'smooth'})}};\n"+text[end:]
 text=re.sub(r'<!-- annotation-restore:start -->[\s\S]*?<!-- annotation-restore:end -->','',text)
 anchor='<script id="dataset"';assert anchor in text
 text=text.replace(anchor,'<!-- annotation-restore:start -->'+DIALOG+'<!-- annotation-restore:end -->'+anchor,1)
 text=re.sub(r'<style id="annotation-file-styles">[\s\S]*?</style>','',text)
 text=text.replace('</head>','<style id="annotation-file-styles">'+(BASE/'标注文件保存.css').read_text()+'</style></head>',1)
 text=re.sub(r'/\* annotation-seed:start \*/[\s\S]*?/\* annotation-seed:end \*/\n?','',text)
 anchor="const esc=v=>";assert text.count(anchor)==1
 boot='/* annotation-seed:start */\nconst repositoryAnnotationSeed='+compact(seed)+";\nfor(const [id,value] of Object.entries(repositoryAnnotationSeed.records.notes))if(!Object.hasOwn(notes,id))notes[id]=value;\n/* annotation-seed:end */\n"
 text=text.replace(anchor,boot+anchor,1)
 text=re.sub(r'/\* annotation-decision-seed:start \*/[\s\S]*?/\* annotation-decision-seed:end \*/\n?','',text)
 anchor="let disagreementRows=[]";assert anchor in text
 text=text.replace(anchor,"/* annotation-decision-seed:start */\nresearcherDecisions={...repositoryAnnotationSeed.records.review_decisions,...researcherDecisions};\n/* annotation-decision-seed:end */\n"+anchor,1)
 text=re.sub(r'/\* annotation-metadata-seed:start \*/[\s\S]*?/\* annotation-metadata-seed:end \*/\n?','',text)
 anchor="const metadataState=";assert anchor in text
 text=text.replace(anchor,"/* annotation-metadata-seed:start */\nvideoMetadataDecisions={...repositoryAnnotationSeed.records.metadata_decisions,...videoMetadataDecisions};\n/* annotation-metadata-seed:end */\n"+anchor,1)
 text=re.sub(r'\n*/\* annotation-persistence:start \*/[\s\S]*?/\* annotation-persistence:end \*/\n*','\n',text)
 block='/* annotation-persistence:start */\n'+(BASE/'标注文件保存.js').read_text()+'\ninitializeAnnotationPersistence();\n/* annotation-persistence:end */\n'
 anchor="saveRubric();\nq('view-research').addEventListener";assert text.count(anchor)==1
 text=text.replace(anchor,block+'\n'+anchor,1)
 text=text.replace("function saveRubric(){try{localStorage.setItem(storageKey,JSON.stringify(notes))}catch(e){}}", "function saveRubric(){try{localStorage.setItem(storageKey,JSON.stringify(notes));window.pitchAnnotationPersistence?.changed();return true}catch(e){window.pitchAnnotationPersistence?.failed();return false}}",1)
 # Reject writes from an older tab before touching localStorage.
 for key,value in [('storageKey','JSON.stringify(notes)'),('decisionStorageKey','JSON.stringify(updated)'),('videoMetadataKey','JSON.stringify(updated)')]:
  old='localStorage.setItem('+key+','+value+')'
  guard='window.pitchAnnotationPersistence?.assertCurrent('+key+');'
  text=text.replace(guard+old,old)
  text=text.replace(old,guard+old)
 # Save markers run only after persistence initialization, not during source-data hydration.
 text=text.replace("researcherDecisions=updated}catch", "researcherDecisions=updated;window.pitchAnnotationPersistence?.changed()}catch",1)
 text=text.replace("videoMetadataDecisions=updated}catch", "videoMetadataDecisions=updated;window.pitchAnnotationPersistence?.changed()}catch",1)
 text=text.replace("n.segmentAnnotations=[...(n.segmentAnnotations||[]),item];notes[txActiveId]=n;saveRubric();q('txNotice').textContent='已保存片段标注';", "n.segmentAnnotations=[...(n.segmentAnnotations||[]),item];notes[txActiveId]=n;if(!saveRubric()){q('txNotice').textContent='浏览器保存失败，请下载完整备份。';return}q('txNotice').textContent='已保存片段标注';",1)
 PAGE.write_text(text);print('完整标注JSON备份/冲突恢复/文件同步与Git版本文件已接入同一网页。')
if __name__=='__main__':main()
