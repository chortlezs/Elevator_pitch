import csv,json,os,re,hashlib,subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
Path('temp').mkdir(exist_ok=True)
os.environ['TMPDIR']=str(Path('temp').resolve())
BASE=Path('03_演讲数据库');PAGE=BASE/'Pitch_Atlas_真实演讲视频库_v2.html';KEY='pitch-atlas-20261123-notes-v1';META='pitch-atlas-video-metadata-decisions-v1'
new=PAGE.read_text();old=new;current=json.loads((BASE/'全库逐字稿/视频级元数据/双专家视频级元数据.json').read_text());prior=current
assert [f['id'] for f in current['fields']]==['audience_type','audience_size','context','duration','format']
assert current['stats']['fields']==585
for id,v in current['videos'].items():assert v==prior['videos'][id],id
for name in ['dataset','guide-data','demo-data','pitch-training']:
 pattern=r'<script id="'+name+r'"[^>]*>([\s\S]*?)</script>';assert re.search(pattern,old)[1]==re.search(pattern,new)[1],name
TMP=Path('temp/元数据下拉验证');TMP.mkdir(exist_ok=True);disk=TMP/'演讲标注_隔离.json';disk.write_text('')
legacy={'A01:purpose':{'video_id':'A01','field':'purpose','value':'isolated researcher summary','reason':'keep retired decision','status':'decided','source':prior['videos']['A01']['fields']['purpose']['signature'],'updated_at':'2026-12-07T00:00:00Z'},'A01:audience_type':{'video_id':'A01','field':'audience_type','value':'有一定专业知识的非专家','reason':'keep existing researcher evidence','status':'decided','source':prior['videos']['A01']['fields']['audience_type']['signature'],'updated_at':'2026-12-07T00:00:00Z'}}
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True)
 context=browser.new_context(accept_downloads=True)
 page=context.new_page();page.set_viewport_size({'width':1536,'height':1100});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.route('https://**/*',lambda r:r.abort())
 page.add_init_script('if(!localStorage.getItem('+json.dumps(META)+'))localStorage.setItem('+json.dumps(META)+','+json.dumps(json.dumps(legacy))+')')
 page.expose_binding('inlineRead',lambda _:disk.read_text());page.expose_binding('inlineWrite',lambda _,s:disk.write_text(s))
 page.add_init_script('''window.showSaveFilePicker=async()=>({name:'演讲标注_隔离.json',queryPermission:async()=>'granted',requestPermission:async()=>'granted',getFile:async()=>new File([await window.inlineRead()],'演讲标注_隔离.json'),createWritable:async()=>{let pending='';return {write:async text=>pending=text,close:async()=>window.inlineWrite(pending),abort:async()=>{}}}})''')
 page.goto(PAGE.resolve().as_uri(),wait_until='domcontentloaded')
 assert page.locator('#view-data .table th').all_text_contents()==['编号','场景','作品 / 演讲者','受众','情境','逐字稿']
 assert page.locator('#videoBody tr').first.locator('[data-inline-metadata]').count()==4
 assert page.locator('[data-inline-metadata="purpose"]').count()==0 and page.locator('[data-inline-metadata="duration"]').count()==0
 assert page.locator('#videoBody [data-video-summary="A01"]').inner_text()=='isolated researcher summary'
 assert page.evaluate('(key)=>JSON.parse(localStorage.getItem(key))',META)==legacy,'render must not create decisions'
 notes=page.evaluate('(key)=>JSON.parse(localStorage.getItem(key))',KEY);assert sum(len(v.get('segmentAnnotations',[])) for v in notes.values())==746
 page.locator('#annotationMenu summary').click();page.locator('#annotationConnect').click();page.wait_for_function("document.getElementById('annotationSaveStatus').dataset.state==='saved'");page.locator('#annotationMenu summary').click()
 expected={'audience_type':['普通听众','有一定专业知识的非专家','同领域同行','同细分领域同行'],'audience_size':['单人','小规模','大规模'],'context':['非正式','半正式','正式','竞赛'],'format':['线下','线上实时','预录视频']}
 values={'audience_type':'同领域同行','audience_size':'小规模','context':'半正式','format':'线下'}
 for key,options in expected.items():
  el=page.locator('[data-video-id="A01"][data-inline-metadata="'+key+'"]');assert el.locator('option').all_text_contents()==['待确认']+options
  el.select_option(values[key]);stored=page.evaluate('(key)=>JSON.parse(localStorage.getItem(key))',META)
  assert stored['A01:'+key]['value']==values[key] and stored['A01:'+key]['status']=='decided'
  assert page.locator('[data-video-id="A01"][data-inline-metadata="'+key+'"]').input_value()==values[key]
  assert stored['A01:purpose']==legacy['A01:purpose']
 assert stored['A01:audience_type']['reason']=='keep existing researcher evidence'
 page.wait_for_function("document.getElementById('annotationSaveStatus').dataset.state==='saved'");packet=json.loads(disk.read_text());assert packet['records']['metadata_decisions']==stored
 assert page.locator('[data-video-id="A02"][data-inline-metadata="audience_type"]').input_value()==''
 page.locator('#videoBody [data-transcript="A01"]').click();page.locator('[data-channel="M"]').click();assert page.locator('[data-metadata-form]').count()==5 and page.locator('[data-metadata-form="purpose"]').count()==0
 assert page.locator('[data-metadata-form="format"] select').input_value()=='线下'
 with page.expect_download() as dl:page.locator('[data-metadata-export]').click()
 csvfile=TMP/'metadata.csv';dl.value.save_as(csvfile);assert len(list(csv.DictReader(csvfile.open(encoding='utf-8-sig'))))==5
 page.locator('#closeModal').click()
 # Explicit unknown is saved and remains blank rather than falling back to model inference.
 page.locator('[data-video-id="A01"][data-inline-metadata="context"]').select_option('')
 assert page.evaluate('(key)=>JSON.parse(localStorage.getItem(key))',META)['A01:context']['status']=='deferred'
 assert page.locator('[data-video-id="A01"][data-inline-metadata="context"]').input_value()==''
 page.wait_for_function("document.getElementById('annotationSaveStatus').dataset.state==='saved'")
 # Reload persisted values in an isolated page without the initial legacy injection.
 page2=page.context.new_page();page2.route('https://**/*',lambda r:r.abort());page2.goto(PAGE.resolve().as_uri(),wait_until='domcontentloaded')
 assert page2.locator('[data-video-id="A01"][data-inline-metadata="audience_size"]').input_value()=='小规模'
 assert page2.locator('[data-video-id="A01"][data-inline-metadata="context"]').input_value()==''
 # Local-storage write failure is shown and cannot leave the dropdown at an unsaved value.
 page2.evaluate('''()=>{const set=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k==='pitch-atlas-video-metadata-decisions-v1')throw Error('isolated quota');return set.call(this,k,v)}}''')
 page2.locator('[data-video-id="A01"][data-inline-metadata="format"]').select_option('预录视频')
 assert page2.locator('[data-video-id="A01"][data-inline-metadata="format"]').input_value()=='线下'
 assert '保存失败' in page2.locator('[data-metadata-summary="format"]').first.locator('[role="status"]').inner_text()
 page.locator('#annotationMenu summary').click()
 with page.expect_download() as dl:page.locator('#annotationDownload').click()
 full=TMP/'完整备份.json';dl.value.save_as(full);restored=json.loads(full.read_text());assert restored['records']['metadata_decisions']['A01:purpose']==legacy['A01:purpose'];assert restored['records']['metadata_decisions']['A01:audience_type']['reason']=='keep existing researcher evidence'
 page.locator('#annotationMenu summary').click();assert page.evaluate('(key)=>JSON.parse(localStorage.getItem(key))',KEY)==notes
 assert not errors,errors
 page.screenshot(path='temp/元数据下拉_桌面.png')
 mobile=browser.new_page(viewport={'width':390,'height':844});mobile.route('https://**/*',lambda r:r.abort());mobile.goto(PAGE.resolve().as_uri(),wait_until='domcontentloaded');assert mobile.evaluate('document.documentElement.scrollWidth<=innerWidth+2');mobile.screenshot(path='temp/元数据下拉_移动端.png')
 # All source metadata remains intact; every enum has its original options, no fabricated duration bins.
 assert current['videos']['A01']['fields']['duration']['value']==127.781
 browser.close()
 print('PASS four enum dropdowns in list, exact options, auto-save+file write+refresh, explicit unknown, form/list sync, notes and retired-purpose retained, failed writes rollback visibly, five-field CSV, full JSON,old746/source/studio preserved,390px')
before=hashlib.sha256(PAGE.read_bytes()).hexdigest();subprocess.run(['python',str(BASE/'嵌入视频级元数据.py')],check=True);assert before==hashlib.sha256(PAGE.read_bytes()).hexdigest();print('PASS repeat build stable')
