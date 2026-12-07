"""Embed the rehearsal room, revision flow and recording demo in the research HTML."""
from pathlib import Path
from base64 import b64encode
import json

here = Path(__file__).resolve().parent
page = here.parent / "03_演讲数据库" / "Pitch_Atlas_真实演讲视频库_v2.html"
html = page.read_text(encoding="utf-8")
start = html.index('<section id="view-studio"')
end = html.index("</main>", start)
section = """<section id="view-studio" class="view"><div id="cabin"><header class="hut-head"><button id="hut-home" aria-label="返回材料">✦　演讲练习</button><button id="hut-library">研究资料 ↗</button></header><div id="hut-stage"></div><div id="hut-island"></div></div></section>"""
html = html[:start] + section + html[end:]
css_start = html.index('<style id="pitch-studio-styles">')
css_end = html.index('</style>',css_start)+8
css = (here/'studio.css').read_text(encoding='utf-8-sig')
html = html[:css_start]+'<style id="pitch-studio-styles">'+css+'</style>'+html[css_end:]
presets = {k:b64encode((here/'预设材料'/v).read_bytes()).decode() for k,v in [('resume','简历.pdf')]}
academic=json.loads((here/'预设材料'/'paper.json').read_text(encoding='utf-8-sig'))
scripts = ['window.cabinAcademic='+json.dumps(academic,ensure_ascii=False).replace('<',r'\u003c')+';', 'window.cabinPresets='+json.dumps(presets)+';']+[(here/f).read_text('utf-8-sig') for f in ['practice.js','compose.js','dialog.js','revision.js','performance.js','studio.js']]
assert all('</script' not in part.lower() for part in scripts)
out = html[:html.index('<script id="pitch-training">')] + '<script id="pitch-training">' + '\n'.join(scripts) + '</script></body></html>'
tmp = page.with_suffix('.building')
tmp.write_text(out,encoding='utf-8')
tmp.replace(page)
