"""Uniform-format audio assembly; validate duration before any final -t can hide a splice error."""
import json,re,subprocess
from pathlib import Path
from .core import PipelineError,ffmpeg,duration,key,save_json

def assemble(speech,source,directory,interludes):
 source=Path(source);directory=Path(directory);directory.mkdir(parents=True,exist_ok=True);parts=[]
 for spoken in speech['scenes']:
  for i,gap in enumerate(interludes):
   if gap.get('before_scene_id')==spoken['scene_id']:
    silence=directory/f'gap-{i}-48k.wav';ffmpeg('-f','lavfi','-i','anullsrc=r=48000:cl=mono','-t',str(gap['seconds']),'-c:a','pcm_s16le',silence);parts.append(silence)
  original=source/spoken['audio'];normalized=directory/(key('uniform-48k-v1',original.name,original.stat().st_size)+'.wav')
  if not normalized.exists():ffmpeg('-i',original,'-ar','48000','-ac','1','-c:a','pcm_s16le',normalized)
  parts.append(normalized)
 for i,gap in enumerate(interludes):
  if gap.get('before_scene_id') is None:
   silence=directory/f'tail-{i}-48k.wav';ffmpeg('-f','lavfi','-i','anullsrc=r=48000:cl=mono','-t',str(gap['seconds']),'-c:a','pcm_s16le',silence);parts.append(silence)
 listing=directory/'voice.concat.txt';listing.write_text('\n'.join("file '"+str(p.resolve()).replace("'","'\\''")+"'" for p in parts))
 narration=directory/'narration.wav';ffmpeg('-f','concat','-safe','0','-i',listing,'-c:a','pcm_s16le',narration)
 expected=sum(s['duration'] for s in speech['scenes'])+sum(g['seconds'] for g in interludes);actual=duration(narration)
 timing={'expected_seconds':expected,'assembled_seconds':actual,'sample_rate':48000,'channels':1,'passed':abs(expected-actual)<.05}
 save_json(directory/'audio-timing.json',timing)
 if not timing['passed']:raise PipelineError('Assembled narration duration is wrong; refusing a truncated final export')
 return narration,timing

def mix(speech,shots,source,directory,interludes,output,soundtrack_builder=None):
 from .director_sound import compose
 directory=Path(directory);output=Path(output);directory.mkdir(parents=True,exist_ok=True);output.mkdir(parents=True,exist_ok=True)
 narration,timing=assemble(speech,source,directory,interludes);(soundtrack_builder or compose)(speech,shots,directory)
 mixed=directory/'mixed.wav';chain='[0:a]asplit=2[v][side];[1:a][side]sidechaincompress=threshold=0.015:ratio=6:attack=15:release=250[m];[v][m][2:a]amix=inputs=3:duration=first:normalize=0,alimiter=limit=0.9[out]'
 ffmpeg('-i',narration,'-i',directory/'music.wav','-i',directory/'sfx.wav','-filter_complex',chain,'-map','[out]','-ar','48000','-ac','2',mixed)
 filters,_=loudness_filter(mixed,output/'loudness.json');save_json(output/'audio-timing.json',timing)
 return mixed,filters,timing

def loudness_filter(audio,report):
 result=subprocess.run(['ffmpeg','-hide_banner','-nostdin','-i',str(audio),'-af','loudnorm=I=-16:TP=-1.5:LRA=9:print_format=json','-f','null','-'],capture_output=True,text=True,timeout=300)
 matches=re.findall(r'\{\s*"input_i".*?\}',result.stderr,re.S)
 if result.returncode or not matches:raise PipelineError('Cannot measure audio loudness')
 loud=json.loads(matches[-1]);save_json(report,loud)
 for field in ('input_i','input_tp','input_lra','input_thresh','target_offset'):
  if not __import__('math').isfinite(float(loud[field])):raise PipelineError('Audio loudness measurement is not finite')
 af=f'loudnorm=I=-16:TP=-1.5:LRA=9:measured_I={loud["input_i"]}:measured_TP={loud["input_tp"]}:measured_LRA={loud["input_lra"]}:measured_thresh={loud["input_thresh"]}:offset={loud["target_offset"]}:linear=true'
 return af,loud

def export_narration(speech,source,directory,output):
 """Export the same verified chapter takes used by the film as a listenable AAC master."""
 from .core import probe
 output=Path(output);output.mkdir(parents=True,exist_ok=True)
 narration,timing=assemble(speech,source,directory,[])
 filters,_=loudness_filter(narration,output/'narration-input-loudness.json')
 target=output/'narration.m4a'
 ffmpeg('-i',narration,'-af',filters,'-c:a','aac','-b:a','192k','-ar','48000','-ac','2','-movflags','+faststart',target)
 measured=probe(target);stream=next(s for s in measured['streams'] if s['codec_type']=='audio')
 _,loud=loudness_filter(target,output/'narration-loudness.json')
 report={**timing,'encoded_seconds':duration(target),'codec':stream['codec_name'],
   'sample_rate':int(stream['sample_rate']),'channels':int(stream['channels']),
   'integrated_lufs':float(loud['input_i']),'true_peak_dbfs':float(loud['input_tp']),
   'voice':speech['voice'],'provider':speech.get('provider','Gemini'),'models_used':speech.get('models_used',[]),
   'verified_scenes':len(speech['scenes']),'time_stretch_applied':False}
 report['passed']=(timing['passed'] and abs(report['encoded_seconds']-timing['expected_seconds'])<.08
   and report['codec']=='aac' and report['sample_rate']==48000 and report['channels']==2
   and abs(report['integrated_lufs']+16)<=1 and report['true_peak_dbfs']<=-.9)
 save_json(output/'narration-quality.json',report)
 if not report['passed']:raise PipelineError('Narration master failed duration, codec or loudness checks')
 return target,report
