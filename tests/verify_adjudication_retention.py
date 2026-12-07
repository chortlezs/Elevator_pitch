import csv,hashlib,json,os,re,subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
Path('temp').mkdir(exist_ok=True)
os.environ['TMPDIR']=str(Path('temp').resolve())
BASE=Path('03_演讲数据库');PAGE=BASE/'Pitch_Atlas_真实演讲视频库_v2.html';ROOT=BASE/'全库逐字稿';KEY='pitch-atlas-20261123-notes-v1';DEC='pitch-atlas-researcher-decisions-v1'
ls=json.loads((ROOT/'语言策略双专家/双专家语言策略标注.json').read_text());pending=[(id,g) for id,v in ls['videos'].items() for g in v['groups'] if g['pending']];id,g=pending[0];itemid='strategy:'+g['id']
# A historic source mismatch and a record whose expert group no longer exists must be discoverable.
legacy={itemid:{'id':itemid,'video_id':id,'dimension':g['dimension'],'source':'old source version','choice':'custom','conclusion':'old source conclusion','reason':'old researcher evidence','updated_at':'2026-12-07T00:00:00Z','original':{'before':'旧A','after':'旧B','quote':g['quote'],'start':g['start'],'end':g['end']}},'strategy:removed-group':{'id':'strategy:removed-group','video_id':'A02','dimension':'LENG','source':'["A02","LENG",5,8,"A","B","old original",null,null]','choice':'b','conclusion':'orphan saved B','reason':'still belongs to researcher','updated_at':'2026-12-07T00:00:01Z'}}
TMP=Path('temp/裁决留存验证');TMP.mkdir(exist_ok=True);file=TMP/'演讲标注_隔离.json';file.write_text('')
def read(_):return file.read_text()
def write(_,text):file.write_text(text)
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True)
 context=browser.new_context(accept_downloads=True);page=context.new_page();page.set_viewport_size({'width':1536,'height':1100});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.route('https://**/*',lambda r:r.abort())
 page.add_init_script('if(!localStorage.getItem('+json.dumps(DEC)+'))localStorage.setItem('+json.dumps(DEC)+','+json.dumps(json.dumps(legacy,ensure_ascii=False))+')')
 page.expose_binding('retentionRead',read);page.expose_binding('retentionWrite',write)
 page.add_init_script('''window.showSaveFilePicker=async()=>({name:'演讲标注_隔离.json',queryPermission:async()=>'granted',requestPermission:async()=>'granted',getFile:async()=>new File([await window.retentionRead()],'演讲标注_隔离.json'),createWritable:async()=>{let pending='';return {write:async s=>{pending=s},close:async()=>window.retentionWrite(pending),abort:async()=>{}}}})''')
 url=PAGE.resolve().as_uri();page.goto(url,wait_until='domcontentloaded');notes=page.evaluate('(k)=>JSON.parse(localStorage.getItem(k))',KEY)
 page.locator('#annotationMenu summary').click();page.locator('#annotationConnect').click();page.wait_for_function("document.getElementById('annotationSaveStatus').dataset.state==='saved'");page.locator('#annotationMenu summary').click()
 page.locator('#openDisagreements').click();assert page.locator('#showPendingDecisions').inner_text()=='待裁决 401';assert page.locator('#showSavedDecisions').inner_text()=='已裁决 2'
 page.locator('#showSavedDecisions').click();assert page.locator('#disagreementListCount').inner_text()=='2 项';assert 'old source conclusion' in page.locator('#disagreementRows').inner_text() and 'orphan saved B' in page.locator('#disagreementRows').inner_text();assert '历史来源' in page.locator('#disagreementDetail').inner_text();assert page.locator('#disagreementDecision').count()==0
 page.locator('[data-review-source]').click();assert page.locator('#overlay').evaluate('(el)=>el.classList.contains("open")');page.locator('#closeModal').click()
 page.locator('#showPendingDecisions').click();page.locator('#disagreementDomain').select_option('strategies');assert page.locator('#disagreementListCount').inner_text()=='25 项'
 assert '双方一致' not in page.locator('#disagreementRows').inner_text()
 # Normal save retains the selected card and shows where the record went.
 active=page.locator('#disagreementRows tr.selected [data-review-item]').get_attribute('data-review-item');assert active==itemid
 page.locator('#disagreementChoice').select_option('b');page.locator('#disagreementDecision button[type="submit"]').click()
 assert '已保存至“已裁决”' in page.locator('#disagreementSaveStatus').inner_text()
 assert page.locator('[data-show-saved-decision]').is_visible();assert page.locator('.dr-saved-result').inner_text().startswith('你的裁决：')
 assert page.locator('#disagreementListCount').inner_text()=='24 项'
 saved=page.evaluate('(k)=>JSON.parse(localStorage.getItem(k))',DEC)[active];assert saved['choice']=='b' and saved['conclusion']==g['b_label'];assert saved['previous_versions'][-1]['conclusion']=='old source conclusion'
 page.locator('[data-show-saved-decision]').click();assert page.locator('#disagreementStatus').input_value()=='decided';assert page.locator('#disagreementChoice').input_value()=='b';assert g['b_label'] in page.locator('.dr-saved-result').inner_text()
 # Changing a decision keeps the earlier value in a readable audit history.
 page.locator('#disagreementChoice').select_option('a');page.locator('#disagreementDecision button[type="submit"]').click();assert page.locator('.dr-decision-history').count()==1
 saved=page.evaluate('(k)=>JSON.parse(localStorage.getItem(k))',DEC)[active];assert saved['previous_versions'][-1]['choice']=='b' and saved['previous_versions'][0]['conclusion']=='old source conclusion'
 page.wait_for_function("document.getElementById('annotationSaveStatus').dataset.state==='saved'");disk=json.loads(file.read_text());assert disk['records']['review_decisions']==page.evaluate('(k)=>JSON.parse(localStorage.getItem(k))',DEC)
 # Reload and a separate page in the same browser context both recover the completed record.
 page.reload(wait_until='domcontentloaded');page.locator('#openDisagreements').click();page.locator('#showSavedDecisions').click();assert page.locator('#showSavedDecisions').inner_text()=='已裁决 2'
 page.locator('[data-review-item="'+active+'"]').click();assert page.locator('#disagreementChoice').input_value()=='a';assert 'old source conclusion' in page.locator('.dr-decision-history').text_content()
 another=context.new_page();another.route('https://**/*',lambda r:r.abort());another.goto(url,wait_until='domcontentloaded');another.locator('#openDisagreements').click();another.locator('#showSavedDecisions').click();assert active in another.locator('[data-review-item]').evaluate_all('(els)=>els.map(el=>el.dataset.reviewItem)');another.close()
 # Save and next advances while preserving a direct path back to that decision.
 page.locator('#showPendingDecisions').click();page.locator('#disagreementDomain').select_option('prosody');first=page.locator('#disagreementRows tr.selected [data-review-item]').get_attribute('data-review-item');page.locator('#disagreementChoice').select_option('b');page.locator('[data-save-next]').click()
 assert page.locator('#disagreementRows tr.selected [data-review-item]').get_attribute('data-review-item')!=first;assert '上一项已保存' in page.locator('#disagreementSaveStatus').inner_text()
 page.locator('[data-show-saved-decision]').click();assert page.locator('#disagreementRows tr.selected [data-review-item]').get_attribute('data-review-item')==first
 # Deferral is explicitly not a completed adjudication.
 page.locator('#showPendingDecisions').click();page.locator('#disagreementChoice').select_option('uncertain');page.locator('#disagreementDecision button[type="submit"]').click();assert '仍在待裁决中' in page.locator('#disagreementSaveStatus').inner_text()
 assert page.locator('#disagreementListCount').inner_text()=='293 项'
 # Simulated localStorage accepting no data cannot generate a false success receipt.
 page.evaluate('''()=>{const original=Storage.prototype.setItem;window.retentionOriginalSet=original;Storage.prototype.setItem=function(k,v){if(k==='pitch-atlas-researcher-decisions-v1')return;return original.call(this,k,v)}}''')
 page.locator('#disagreementChoice').select_option('a');page.locator('#disagreementDecision button[type="submit"]').click();assert '结论尚未保存' in page.locator('#disagreementSaveStatus').inner_text();assert page.locator('[data-show-saved-decision]').count()==0
 page.evaluate('()=>{Storage.prototype.setItem=window.retentionOriginalSet}')
 with page.expect_download() as dl:page.locator('#exportDisagreementDecisions').click()
 csvpath=TMP/'裁决导出.csv';dl.value.save_as(csvpath);rows=list(csv.DictReader(csvpath.open(encoding='utf-8-sig')));assert any(r['研究者结论']=='orphan saved B' for r in rows)
 # Complete backup restored into a completely clean browser context, including older-source decisions.
 page.locator('#annotationMenu summary').click()
 with page.expect_download() as dl:page.locator('#annotationDownload').click()
 backupfile=TMP/'backup.json';dl.value.save_as(backupfile);packet=json.loads(backupfile.read_text());assert packet['records']['review_decisions'][active]['previous_versions'][0]['conclusion']=='old source conclusion'
 clean=browser.new_context();restore=clean.new_page();restore.route('https://**/*',lambda r:r.abort());restore.goto(url,wait_until='domcontentloaded');restore.locator('#annotationRestoreInput').set_input_files(str(backupfile));restore.locator('#annotationRestore').wait_for(state='visible');restore.locator('#annotationRestoreApply').click();restore.wait_for_function("!document.getElementById('annotationRestore').open");restore.locator('#openDisagreements').click();restore.locator('#showSavedDecisions').click()
 assert 'orphan saved B' in restore.locator('#disagreementRows').inner_text();assert active in restore.locator('[data-review-item]').evaluate_all('(els)=>els.map(el=>el.dataset.reviewItem)')
 assert page.evaluate('(k)=>JSON.parse(localStorage.getItem(k))',KEY)==notes;assert not errors,errors
 page.locator('#annotationMenu summary').click();page.locator('#showSavedDecisions').click();page.screenshot(path='temp/裁决留存_桌面.png')
 browser.close()
 print('PASS pending=actual disagreement only; save receipt/one-click completed list/saved conclusion visible,refresh,new tab,file sync,source-changed/orphan history,all revisions,save-next,deferral,no-op storage detection,CSV/full backup+clean restore;old notes preserved')
