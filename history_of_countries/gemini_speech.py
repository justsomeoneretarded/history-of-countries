"""Chapter-sized Gemini TTS, checked locally and split at aligned scene boundaries."""
from __future__ import annotations
import os,time,re
from pathlib import Path
from .core import PipelineError,duration,ffmpeg,key,read_json,save_json
from .script import CHAPTERS
from .speech import transcript,align_written,caption_groups
from .speech_verify import speech_check,spoken_form

def name_vocabulary(scenes):
 terms=[]
 for scene in scenes:
  # Supply proper-name vocabulary, never the expected narration, to the ASR.
  text=scene.get("asset_search_term","")+" "+scene.get("location","")
  terms.extend(re.findall(r"\b[A-Z][A-Za-zÀ-ÿ’'-]+\b",text))
  names=re.findall(r"\b[A-Z][A-Za-zÀ-ÿ’'-]+\b",scene.get("narration",""))
  terms.extend(name for name in names if name not in {"The","In","By","When","Then","His","Her","Their","After","Before","But","And","This","That","It","He","She","They"})
 return ", ".join(dict.fromkeys(terms))[:500]

def bounded_speech(api,text,voice,audio,attempt=0):
 # Expanding a written year/ordinal must not overflow the existing 450-word
 # request limit. Split at sentence boundaries and keep one narrator.
 if len(text.split())<=450:return api.speech(text,voice,audio,attempt=attempt)
 parts=[];pending=[]
 for sentence in re.split(r"(?<=[.!?])\s+",text):
  words=sentence.split()
  if pending and len(pending)+len(words)>450:
   parts.append(" ".join(pending));pending=[]
  while len(words)>450:
   parts.append(" ".join(words[:450]));words=words[450:]
  pending.extend(words)
 if pending:parts.append(" ".join(pending))
 if " ".join(parts)!=" ".join(text.split()):raise PipelineError("Bounded speech preparation lost text")
 paths=[];metadata=[]
 for index,part in enumerate(parts):
  path=audio.with_name(audio.stem+f"-part-{index}-take-{attempt}.wav")
  metadata.append(api.speech(part,voice,path,attempt=attempt));paths.append(path)
 if len({(row.get("provider"),row.get("model"),row.get("voice",voice)) for row in metadata})!=1:
  raise PipelineError("A bounded chapter changed its narrator or provider")
 inputs=[value for path in paths for value in ("-i",str(path))]
 graph="".join(f"[{index}:a]" for index in range(len(paths)))+f"concat=n={len(paths)}:v=0:a=1[speech]"
 ffmpeg(*inputs,"-filter_complex",graph,"-map","[speech]","-ar","24000","-ac","1","-c:a","pcm_s16le",audio)
 return {**metadata[0],"tts_parts":[{"input_words":len(part.split()),"model":row["model"]} for part,row in zip(parts,metadata)]}

def produce(api,script,voice,directory):
 directory.mkdir(parents=True,exist_ok=True)
 identity=key('chapter-speech-v5-spoken-reference-projection',script,voice,getattr(api,'cache_identity',{
  'provider':'Gemini','model':os.getenv('GEMINI_TTS_MODEL','gemini-3.8-flash-tts'),
  'style':os.getenv('GEMINI_SPEECH_STYLE','default')}))
 index=directory/'speech.json'
 if index.exists():
  old=read_json(index)
  if old.get('fingerprint')==identity and all((directory/s['audio']).exists() for s in old['scenes']):return old
 from faster_whisper import WhisperModel
 recognizer=WhisperModel(os.getenv('WHISPER_MODEL','base.en'),device='cpu',compute_type='int8',cpu_threads=2,download_root=os.getenv('HF_HOME',str(directory.parent/'models'))+'/whisper')
 results=[];backup_recognizer=None
 for chapter in CHAPTERS:
  scenes=[s for s in script['scenes'] if s['chapter']==chapter]
  if not scenes:continue
  text=' '.join(s['narration'] for s in scenes)
  if len(text.split())>450:raise PipelineError('Chapter exceeds bounded TTS intake (450 words); reduce runtime')
  synthesis_text=spoken_form(text)
  vocabulary=name_vocabulary(scenes)
  signature=key(identity,chapter,text);audio=directory/(signature+'.wav');checkpoint=directory/(signature+'.json')
  if checkpoint.exists() and audio.exists():record=read_json(checkpoint)
  else:
   print('Gemini narration: '+chapter,flush=True);started=time.monotonic()
   for attempt in range(2):
    meta=bounded_speech(api,synthesis_text,voice,audio,attempt=attempt)
    cues,heard=transcript(audio,recognizer,vocabulary);check=speech_check(text,cues)
    base_check=dict(check)
    if not check["accepted"]:
     if backup_recognizer is None:
      backup_recognizer=WhisperModel("small.en",device="cpu",compute_type="int8",cpu_threads=2,download_root=os.getenv("HF_HOME",str(directory.parent/"models"))+"/whisper")
     cues,heard=transcript(audio,backup_recognizer,vocabulary);check=speech_check(text,cues)
     check["recognizer"]="small.en_with_name_vocabulary"
     check["first_recognizer_reason"]=base_check["reason"]
    save_json(directory/(signature+f'-asr-{attempt}.json'),{'cues':cues,'words':heard,'verification':check})
    if check['accepted']:break
    print(f'Gemini speech completeness retry: {chapter}: {check["reason"]}',flush=True)
   else:raise PipelineError(f'Gemini {chapter} speech failed verification after two takes. Checkpoint retained for inspection.')
   aligned=align_written(text,heard)
   record={'written_text':text,'spoken_text':synthesis_text,'words':aligned,'duration':duration(audio),'verification':check,'generation_seconds':round(time.monotonic()-started,2),**meta}
   save_json(checkpoint,record)
  from .narration_audio import master
  mastered,mastering=master(audio,directory/"masters")
  # Split only at natural inter-word boundaries; keep the original recording too.
  cursor=0;start=0
  for i,scene in enumerate(scenes):
   count=len(scene['narration'].split());endword=cursor+count
   end=(record['words'][endword-1]['end']+record['words'][endword]['start'])/2 if i<len(scenes)-1 else record['duration']
   target=directory/f'scene-{scene["scene_id"]}-{signature}.wav'
   if not target.exists():ffmpeg('-ss',str(start),'-i',mastered,'-t',str(end-start),'-ar','24000','-ac','1','-c:a','pcm_s16le',target)
   words=[{**w,'start':max(0,w['start']-start),'end':min(end-start,max(.02,w['end']-start))} for w in record['words'][cursor:endword]]
   results.append({'scene_id':scene['scene_id'],'audio':target.name,'duration':duration(target),'words':words,'captions':caption_groups(words),'verification':record['verification'],'generation_seconds':record['generation_seconds'],'provider':record.get('provider','Gemini'),'model':record['model']})
   start=end;cursor=endword
 models=sorted({s["model"] for s in results})
 providers=sorted({s['provider'] for s in results})
 final={'fingerprint':identity,'voice':voice,'provider':providers[0] if len(providers)==1 else 'mixed_providers','model':models[0] if len(models)==1 else 'mixed_Gemini_TTS','models_used':models,'scenes':results}
 save_json(index,final);return final
