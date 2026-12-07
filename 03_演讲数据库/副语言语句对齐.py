"""把原字幕、ASR机器断句及词时刻关联；不把字幕/机器时刻宣称人工词界。"""
import difflib,re,unicodedata
TOKEN=re.compile(r"[\u3400-\u9fff]|[A-Za-zÀ-ÖØ-öø-ÿ0-9]+(?:['’\-][A-Za-zÀ-ÖØ-öø-ÿ0-9]+)*")
def units(text):
 return [(unicodedata.normalize('NFKC',m[0]).lower().replace('’',"'"),m.start(),m.end()) for m in TOKEN.finditer(text)]
def jslen(text):return len(text.encode('utf-16-le'))//2
def sentence_units(video_id,segments,wordpack,duration):
 source=[]
 for cue,s in enumerate(segments):
  if re.fullmatch(r'\s*(?:>>\s*)?\[[^\]]+\]\s*',s['text']):continue
  tokens=units(s['text']);skip=0
  if source and cue>0 and s['start']<segments[cue-1]['end']:
   prev=[t['token'] for t in source[-35:]];current=[t[0] for t in tokens]
   for k in range(min(len(prev),len(current)),1,-1):
    if prev[-k:]==current[:k]:skip=k;break
  for token,l,r in tokens[skip:]:
   source.append({'token':token,'cue':cue,'left':l,'right':r})
 machine=[]
 for wi,w in enumerate((wordpack or {}).get('words',[])):
  for token,l,r in units(w['word']):machine.append({'token':token,'word':wi,**w})
 mapping={}
 for block in difflib.SequenceMatcher(None,[t['token'] for t in source],[t['token'] for t in machine],autojunk=False).get_matching_blocks():
  for k in range(block.size):
   src=source[block.a+k]
   word=machine[block.b+k];cue=segments[src['cue']]
   if word['end']<cue['start']-1.5 or word['start']>cue['end']+1.5:continue
   mapping[block.a+k]={**machine[block.b+k],'source_cue':src['cue'],
      'source_startOffset':jslen(segments[src['cue']]['text'][:src['left']]),
      'source_endOffset':jslen(segments[src['cue']]['text'][:src['right']])}
 native=[];asr=[]
 for i,t in enumerate(source):
  cue=t['cue'];text=segments[cue]['text'];tail=text[t['right']:source[i+1]['left'] if i+1<len(source) and source[i+1]['cue']==cue else None]
  prefix=text[max(0,t['left']-4):t['right']]
  abbreviation=bool(re.search(r'(?:\b(?:mr|ms|dr|prof|st|vs)|(?:[A-Za-z]\.)+[A-Za-z])$',prefix,re.I))
  nxt=source[i+1] if i+1<len(source) else None
  adjacent=bool(nxt and nxt['cue']==cue and nxt['left']==t['right']+1 and text[t['right']:nxt['left']]=='.')
  decimal_or_url=adjacent and (t['token'].isdigit() and nxt['token'].isdigit() or nxt['token'] in ['com','org','edu','net','uk','gov','co','io','space','ai'])
  initial=bool(nxt and len(t['token'])==1 and t['token'].isalpha() and len(nxt['token'])==1 and nxt['token'].isalpha())
  if re.search(r'[.!?。！？]',tail) and not (abbreviation or decimal_or_url or initial):native.append(i)
  w=mapping.get(i)
  if w and (i+1 not in mapping or mapping.get(i+1,{}).get('word')!=w['word']):
   if re.search(r'[.!?。！？]["\'”’]?\s*$',w['word'] if isinstance(w.get('word'),str) else ''):asr.append(i)
 # Exact source punctuation wins when present throughout; sparse unpunctuated captions use aligned ASR boundaries.
 boundaries=set(native if len(native)>=3 else native+asr)
 if source:boundaries.add(len(source)-1)
 # Chinese ASR often omits full stops. Use observed inter-word gaps to propose
 # sentence/utterance boundaries; explicitly retain their machine-only status.
 gap_boundaries=set()
 for i in range(len(source)-1):
  left,right=mapping.get(i),mapping.get(i+1)
  if left and right and right['start']-left['end']>=.60:gap_boundaries.add(i)
 if len(boundaries)<3:boundaries.update(gap_boundaries)
 # These two Chinese transcripts lack usable sentence punctuation. Their clause
 # groups were read in context; preserve source text and call boundaries provisional.
 manual_groups={
  'C08':[(0,0),(1,1),(2,3),(4,4),(5,6),(7,9),(10,16),(17,19),(20,30),(31,32),(33,35),(36,39),(40,49),(50,54),(55,59),(60,60),(61,61),(62,63),(64,64)],
  'C09':[(0,0),(1,1),(2,2),(3,3),(4,5),(6,6),(7,7),(8,8),(9,9)]
 }
 if video_id in manual_groups:
  boundaries=set()
  for fc,lc in manual_groups[video_id]:
   selected=[i for i,t in enumerate(source) if fc<=t['cue']<=lc]
   if selected:boundaries.add(selected[-1])
 # Audio gaps >1.5s avoid spanning clearly separated utterances without inventing word times.
 for i,t in enumerate(source[:-1]):
  nxt=source[i+1]
  if nxt['cue']!=t['cue'] and segments[nxt['cue']]['start']-segments[t['cue']]['end']>1.5:boundaries.add(i)
 result=[];begin=0
 for end in sorted(boundaries):
  if end<begin:continue
  ts=source[begin:end+1];first,last=ts[0],ts[-1];fc,lc=first['cue'],last['cue']
  left=first['left'];right=last['right'];text=segments[lc]['text'];following=source[end+1] if end+1<len(source) else None
  tail_limit=following['left'] if following and following['cue']==lc else len(text)
  while right<tail_limit and not text[right].isalnum():right+=1
  quote=' '.join(s['text'][left if j==0 else 0:right if j==lc-fc else None] for j,s in enumerate(segments[fc:lc+1]))
  matched=[mapping[i] for i in range(begin,end+1) if i in mapping]
  start=segments[fc]['start'];finish=min(duration,max(s['end'] for s in segments[fc:lc+1]))
  if begin in mapping:start=max(0,mapping[begin]['start'])
  if end in mapping:finish=min(duration,mapping[end]['end'])
  if finish<=start:start=segments[fc]['start'];finish=min(duration,segments[lc]['end'])
  if finish<=start:begin=end+1;continue
  ranges=[]
  for cue in sorted({t['cue'] for t in ts}):
   selected=[t for t in ts if t['cue']==cue];l=min(t['left'] for t in selected);r=max(t['right'] for t in selected)
   if cue==lc:r=right
   ranges.append({'segmentIndex':cue,'startOffset':jslen(segments[cue]['text'][:l]),'endOffset':jslen(segments[cue]['text'][:r])})
  han=sum(bool(re.fullmatch(r'[\u3400-\u9fff]',t['token'])) for t in ts)
  result.append({'id':f'{video_id}-sentence-{len(result)+1:03}','start':round(start,3),'end':round(finish,3),
   'firstSegment':fc,'lastSegment':lc,'text_ranges':ranges,'quote':quote,'token_count':han if han>len(ts)*.4 else len(ts),
   'count_unit':'汉字' if han>len(ts)*.4 else '正字词','aligned_words':matched,'matched_ratio':round(len(matched)/len(ts),4),
   'boundary_source':'中文无句末标点，按逐字稿语义合并为语句（未校听，边界待核）' if video_id in manual_groups else '原字幕句末标点' if end in native else '同音轨ASR断句与原文词序匹配（机器句界）' if end in asr else '同音轨词间隔≥0.60秒（机器语句边界，待校对）' if end in gap_boundaries else '音频间隔或末尾（句界待核）',
   'timing_status':'机器估计句界/词时刻，未经人工校听或强制对齐'})
  begin=end+1
 return result
