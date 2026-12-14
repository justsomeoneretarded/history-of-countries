"""Separate Actions runner: original narrated doodle explainers from a title and brief."""
from __future__ import annotations
import argparse
import base64
import bisect
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import wave
import numpy as np
from PIL import Image, ImageDraw
from .core import ROOT, PipelineError, duration, ffmpeg, key, probe, read_json, run, save_json
from . import doodle_art as art, doodle_story as story
from .voices import canonical_voice, needs_custom
from .gemini import QuotaDeferred

WORK = ROOT / "work" / "explainer"
OUTPUT = ROOT / "output" / "explainer"
FPS = 30

def validate_request(raw):
    if not isinstance(raw, dict):
        raise PipelineError("Explainer request must be a JSON object")
    title = str(raw.get("title", "")).strip()
    brief = str(raw.get("brief", "")).strip()
    if not 3 <= len(title) <= 220 or not 10 <= len(brief) <= 16000:
        raise PipelineError("Supply a title and a short, useful brief")
    try:
        minutes = float(raw.get("minutes", 8.75))
    except (TypeError, ValueError):
        raise PipelineError("Runtime must be a number from 0.5 to 10 minutes") from None
    if not math.isfinite(minutes) or not .5 <= minutes <= 10:
        raise PipelineError("Runtime must be from 0.5 to 10 minutes")
    voice = canonical_voice(raw.get("voice", "auto"))
    captions = raw.get("captions", "phrases")
    if captions not in {"phrases", "off"}:
        raise PipelineError("Choose phrase captions or off")
    music = raw.get("music", True)
    if isinstance(music, str):
        if music.lower() not in {"true", "false"}:
            raise PipelineError("Music must be true or false")
        music = music.lower() == "true"
    if not isinstance(music, bool):
        raise PipelineError("Music must be a boolean")
    resume = str(raw.get("resume_run", "")).strip()
    if resume and not re.fullmatch(r"[0-9]+", resume):
        raise PipelineError("Use a numeric workflow run ID to resume")
    return {"title": title, "brief": brief, "minutes": minutes, "voice": voice,
            "captions": captions, "music": music, "resume_run": resume,
            "mode": "doodle_explainer"}

def configure():
    event = read_json(os.environ["GITHUB_EVENT_PATH"])
    if os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch":
        raw = event.get("inputs", {})
    else:
        paths = subprocess.check_output(["git", "diff-tree", "--no-commit-id",
            "--name-only", "-r", "HEAD"], text=True).splitlines()
        paths = [p for p in paths if re.fullmatch(r"production/explainers/[A-Za-z0-9_.-]+\.json", p)]
        if len(paths) != 1:
            raise PipelineError("Change exactly one production/explainers JSON to start a run")
        raw = read_json(ROOT / paths[0])
    request = validate_request(raw)
    save_json(ROOT / "work" / "explainer-request.json", request)
    with open(os.environ["GITHUB_ENV"], "a") as stream:
        stream.write("EXPLAINER_NEEDS_CUSTOM=" + str(needs_custom(request["voice"])).lower() + "\n")
        stream.write("EXPLAINER_RESUME_RUN=" + request["resume_run"] + "\n")
    print("EXPLAINER_REQUEST " + json.dumps(request), flush=True)

def prepare_font(directory):
    """Optional open font; a local system font always remains available."""
    path = Path(directory) / "PatrickHand-Regular.ttf"
    if not path.exists():
        try:
            import requests
            response = requests.get("https://raw.githubusercontent.com/google/fonts/main/ofl/"
                                    "patrickhand/PatrickHand-Regular.ttf", timeout=(10, 30))
            response.raise_for_status()
            if len(response.content) > 1000000:
                raise ValueError("Oversized font")
            from PIL import ImageFont
            ImageFont.truetype(io.BytesIO(response.content), 24)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(response.content)
        except (requests.RequestException, OSError, ValueError):
            print("Optional handwritten font unavailable; using installed DejaVu.", flush=True)
    if path.exists():
        os.environ["DOODLE_FONT"] = str(path)
        art.font.cache_clear()
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else "system-dejavu"

def captions_for(speech):
    from .speech import caption_groups
    words = []
    offset = 0.
    for row in speech["scenes"]:
        for word in row["words"]:
            start = offset + max(0., word["start"])
            end = offset + min(row["duration"], word["end"])
            if end > start:
                words.append({"word": word["word"], "start": start, "end": end})
        offset += row["duration"]
    return caption_groups(words, maximum=6)

def srt(captions):
    def stamp(value):
        milliseconds = max(0, round(value * 1000))
        seconds, ms = divmod(milliseconds, 1000)
        minutes, sec = divmod(seconds, 60)
        hour, minute = divmod(minutes, 60)
        return f"{hour:02}:{minute:02}:{sec:02},{ms:03}"
    return "\n\n".join(str(i) + "\n" + stamp(c["start"]) + " --> " + stamp(c["end"]) +
                       "\n" + c["text"] for i,c in enumerate(captions, 1)) + "\n"

def render_shot(shot, captions, directory, width=1920, height=1080, font_identity="system"):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    selected = [c for c in captions if c["end"] > shot["start_frame"] / FPS and
                c["start"] < (shot["start_frame"] + shot["frames"]) / FPS]
    identity = key(art.VERSION, shot, selected, width, height, font_identity)
    target = directory / (identity + ".mp4")
    index = directory / (identity + ".json")
    if target.exists() and index.exists():
        try:
            streams = probe(target)["streams"]
            if any(s.get("codec_type") == "video" and int(s.get("nb_frames", 0)) == shot["frames"] for s in streams):
                return target
        except (PipelineError, ValueError, KeyError):
            pass
    partial = directory / (identity + ".partial.mp4")
    error_log = directory / (identity + ".ffmpeg.log")
    scene = art.Scene(shot, width, height)
    starts = [c["start"] for c in selected]
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}",
               "-r", str(FPS), "-i", "pipe:0", "-an",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
               "-threads", "2", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(partial)]
    started = time.monotonic()
    with error_log.open("w") as errors:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=errors)
        try:
            for frame_index in range(shot["frames"]):
                if time.monotonic() - started > 240:
                    raise PipelineError("A doodle shot exceeded its four-minute rendering deadline")
                timestamp = (shot["start_frame"] + frame_index) / FPS
                current = bisect.bisect_right(starts, timestamp) - 1
                text = selected[current]["text"] if current >= 0 and timestamp < selected[current]["end"] else None
                image = scene.render(frame_index / FPS, text)
                process.stdin.write(image.tobytes())
            process.stdin.close()
            result = process.wait(timeout=60)
            if result:
                raise PipelineError("Doodle encoder failed: " + error_log.read_text()[-1600:])
        except (BrokenPipeError, subprocess.TimeoutExpired) as exc:
            raise PipelineError("Doodle encoder interrupted: " + error_log.read_text()[-1600:]) from exc
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            if process.stdin and not process.stdin.closed:
                process.stdin.close()
    partial.replace(target)
    save_json(index, {"frames": shot["frames"], "seconds": shot["frames"] / FPS,
        "fingerprint": identity, "render_seconds": round(time.monotonic() - started, 2)})
    return target

def original_bed(path):
    """Quiet original instrumental texture; no borrowed melody."""
    sample_rate = 24000
    seconds = 32
    t = np.arange(sample_rate * seconds, dtype=np.float64) / sample_rate
    values = np.zeros_like(t)
    chords = ((146.83, 220., 293.66), (130.81, 196., 261.63),
              (164.81, 220., 329.63), (130.81, 196., 293.66))
    for index, chord in enumerate(chords):
        start = index * 8.
        local = t - start
        envelope = np.clip(local / 2, 0, 1) * np.clip((8-local)/2, 0, 1)
        for frequency in chord:
            values += .025 * envelope * (np.sin(2*math.pi*frequency*t) +
                .12*np.sin(2*math.pi*frequency*2*t))
    # The endpoints reach zero, so looping does not click.
    values = np.clip(values, -.95, .95)
    with wave.open(str(path), "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(sample_rate)
        stream.writeframes((values * 32767).astype("<i2").tobytes())

def assemble_audio(speech, speech_root, directory, music):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    identity = key("explainer-audio-v1", speech["fingerprint"], music)
    final = directory / (identity + ".wav")
    report = directory / (identity + ".json")
    if final.exists() and report.exists():
        return final, read_json(report)
    raw = directory / (identity + "-voice.wav")
    paths = []
    root = Path(speech_root).resolve()
    for row in speech["scenes"]:
        path = (root / row["audio"]).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise PipelineError("Narration checkpoint has an invalid audio path")
        paths.append(path)
    inputs = [x for path in paths for x in ("-i", path)]
    graph = "".join(f"[{i}:a]" for i in range(len(paths))) + \
            f"concat=n={len(paths)}:v=0:a=1[voice]"
    ffmpeg(*inputs, "-filter_complex", graph, "-map", "[voice]", "-ar", "48000", "-ac", "2", raw)
    source = raw
    if music:
        bed = directory / "original-bed.wav"
        original_bed(bed)
        mixed = directory / (identity + "-mix.wav")
        seconds = duration(raw)
        graph = ("[0:a]asplit=2[voice][side];"
                 "[1:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=0.30,"
                 f"afade=t=in:d=2,afade=t=out:st={max(0,seconds-2):.4f}:d=2[music];"
                 "[music][side]sidechaincompress=threshold=0.025:ratio=6:attack=15:release=350[ducked];"
                 "[voice][ducked]amix=inputs=2:duration=first:normalize=0[mix]")
        ffmpeg("-i", raw, "-stream_loop", "-1", "-i", bed, "-filter_complex", graph,
               "-map", "[mix]", "-t", str(seconds), "-ar", "48000", "-ac", "2", mixed)
        source = mixed
    result = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(source),
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=9:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, timeout=300)
    matches = re.findall(r'\{\s*"input_i".*?\}', result.stderr, re.S)
    if result.returncode or not matches:
        raise PipelineError("Could not measure the explainer soundtrack")
    measured = json.loads(matches[-1])
    norm = ("loudnorm=I=-16:TP=-1.5:LRA=9:linear=true:"
            f'measured_I={measured["input_i"]}:measured_TP={measured["input_tp"]}:'
            f'measured_LRA={measured["input_lra"]}:measured_thresh={measured["input_thresh"]}:'
            f'offset={measured["target_offset"]}')
    ffmpeg("-i", source, "-af", norm, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", final)
    data = {"seconds": duration(final), "target_lufs": -16, "target_true_peak_dbfs": -1.5,
            "music": "Original locally synthesized, narration-ducked ambient bed" if music else "Off",
            "time_stretch_applied": False, "input_measurement": measured}
    save_json(report, data)
    return final, data

def concatenate(parts, audio, target, directory):
    listing = Path(directory) / "picture-concat.txt"
    listing.write_text("\n".join("file '" + str(p.resolve()).replace("'", "'\\''") + "'" for p in parts) + "\n")
    temporary = Path(target).with_name("final.partial.mp4")
    ffmpeg("-f", "concat", "-safe", "0", "-i", listing, "-i", audio,
           "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
           "-b:a", "192k", "-ar", "48000", "-ac", "2",
           "-movflags", "+faststart", temporary, timeout=900)
    temporary.replace(target)

def technical_review(video, board, speech, audio_report):
    media = probe(video)
    pictures = next(s for s in media["streams"] if s["codec_type"] == "video")
    sound = next(s for s in media["streams"] if s["codec_type"] == "audio")
    video_seconds = float(pictures["duration"])
    audio_seconds = float(sound["duration"])
    expected = sum(s["duration"] for s in speech["scenes"])
    checks = {"h264": pictures["codec_name"] == "h264",
              "aac": sound["codec_name"] == "aac",
              "compatible_pixel_format": pictures["pix_fmt"] == "yuv420p",
              "stereo_48khz": sound["channels"] == 2 and sound["sample_rate"] == "48000",
              "whole_frame_count": int(pictures.get("nb_frames", 0)) == board["frames"],
              "narration_timing": abs(audio_seconds-expected) < .12 and abs(video_seconds-expected) < .12}
    result = {"complete": all(checks.values()), "checks": checks,
              "width": pictures["width"], "height": pictures["height"],
              "fps": pictures["avg_frame_rate"], "video_seconds": video_seconds,
              "audio_seconds": audio_seconds, "narration_seconds": expected,
              "shots": len(board["shots"]), "voice": speech["voice"],
              "provider": speech["provider"], "tts_models": speech["models_used"],
              "audio_mastering": audio_report,
              "limits": "Technical checks do not measure audience retention or certify factual accuracy."}
    if not result["complete"]:
        raise PipelineError("Explainer technical checks failed: " + json.dumps(checks))
    return result

def picture_evidence(board, output, log=False):
    """Review composed frames, not another source-screening step."""
    output = Path(output)
    folder = output / "picture-review"
    folder.mkdir(parents=True, exist_ok=True)
    shots = board["shots"]
    manifest = []
    for start in range(0,len(shots),12):
        batch = shots[start:start+12]
        sheet = Image.new("RGB",(1280,math.ceil(len(batch)/4)*210),art.PAPER)
        draw = ImageDraw.Draw(sheet)
        for index,shot in enumerate(batch):
            scene = art.Scene(shot,640,360)
            image = scene.render(min(1.8,shot["frames"]/FPS*.65))
            image.thumbnail((320,180),Image.Resampling.LANCZOS)
            x,y=(index%4)*320,(index//4)*210
            sheet.paste(image,(x,y))
            draw.text((x+8,y+183),shot["beat_id"]+"  "+str(round(shot["start_frame"]/FPS,1))+"s",
                      font=art.font(17),fill=art.INK)
        name="sheet-"+str(start//12+1).zfill(2)+".jpg"
        sheet.save(folder/name,"JPEG",quality=88)
        manifest.append({"file":name,"beats":[s["beat_id"] for s in batch]})
    save_json(folder/"manifest.json",manifest)
    if log and shots:
        chosen = [shots[0],shots[len(shots)//3],shots[2*len(shots)//3],shots[-1]]
        sheet = Image.new("RGB",(960,600),art.PAPER)
        draw=ImageDraw.Draw(sheet)
        for index,shot in enumerate(chosen):
            image=art.Scene(shot,960,540).render(1.8).resize((480,270),Image.Resampling.LANCZOS)
            x,y=(index%2)*480,(index//2)*300
            sheet.paste(image,(x,y))
            draw.text((x+8,y+274),shot["beat_id"],font=art.font(18),fill=art.INK)
        buffer=io.BytesIO()
        sheet.save(buffer,"JPEG",quality=80)
        print("DOODLE_REVIEW_SHEET "+json.dumps({"mime":"image/jpeg",
              "base64":base64.b64encode(buffer.getvalue()).decode(),
              "beats":[s["beat_id"] for s in chosen]}),flush=True)

def export_text(request, script, output):
    output=Path(output)
    output.mkdir(parents=True,exist_ok=True)
    text="\n\n".join(s["narration"] for s in script["scenes"])
    (output/"script.txt").write_text(text+"\n")
    (output/"title.txt").write_text(script["outline"]["youtube_title"].strip()+"\n")
    description=script["outline"]["description"].strip()
    description += "\n\nVisuals: original animated doodles and explanatory diagrams.\n"
    (output/"description.txt").write_text(description)
    save_json(output/"request.json",request)
    save_json(output/"script.json",script)

def produce(request, work=WORK, output=OUTPUT, api=None, stop_after=None):
    request=validate_request(request)
    work,output=Path(work),Path(output)
    work.mkdir(parents=True,exist_ok=True)
    output.mkdir(parents=True,exist_ok=True)
    save_json(work/"request.json",request)
    status={"complete":False,"stage":"writing","request":request}
    save_json(output/"progress.json",status)
    if api is None:
        from .media_api import MediaAPI
        api=MediaAPI(work/"gemini")
    script=story.write(api,request,work)
    export_text(request,script,output)
    if stop_after=="writing":
        status.update(stage="writing complete",words=script["word_count"])
        save_json(output/"progress.json",status)
        return status
    status["stage"]="narration";save_json(output/"progress.json",status)
    from .narration import produce as narrate
    speech=narrate(api,script,request["voice"],work/"speech")
    captions=captions_for(speech)
    (output/"captions.srt").write_text(srt(captions))
    if stop_after=="narration":
        status.update(stage="narration complete",voice=speech["voice"],
                      seconds=sum(row["duration"] for row in speech["scenes"]))
        save_json(output/"progress.json",status)
        return status
    status["stage"]="visual direction";save_json(output/"progress.json",status)
    board=story.direct(api,script,speech,work)
    save_json(output/"storyboard.json",board)
    font_identity=prepare_font(work/"fonts")
    art.thumbnail(board,script["outline"]["thumbnail_headline"],output/"thumbnail.jpg",script["title"])
    picture_evidence(board,output,log=True)
    if stop_after=="direction":
        status.update(stage="direction complete",shots=len(board["shots"]))
        save_json(output/"progress.json",status)
        return status
    status["stage"]="rendering";save_json(output/"progress.json",status)
    parts=[]
    started=time.monotonic()
    for index,shot in enumerate(board["shots"]):
        parts.append(render_shot(shot,captions if request["captions"]=="phrases" else [],
                                 work/"renders",font_identity=font_identity))
        print("EXPLAINER_RENDER "+json.dumps({"shot":index+1,"total":len(board["shots"]),
              "elapsed_seconds":round(time.monotonic()-started,1)}),flush=True)
    status["stage"]="soundtrack and export";save_json(output/"progress.json",status)
    audio,audio_report=assemble_audio(speech,work/"speech",work/"audio",request["music"])
    final=output/"final.mp4"
    concatenate(parts,audio,final,work)
    quality=technical_review(final,board,speech,audio_report)
    save_json(output/"quality.json",quality)
    print("EXPLAINER_TECHNICAL_REPORT "+json.dumps(quality),flush=True)
    save_json(output/"voice-selection.json",{"voice":speech["voice"],"provider":speech["provider"],
        "models_used":speech["models_used"],"selection":speech.get("selection")})
    ledger=Path(os.getenv("GEMINI_MEDIA_LEDGER",str(work/"gemini/usage.json")))
    if ledger.exists():
        shutil.copy2(ledger,output/"gemini-usage.json")
    status.update(stage="complete",complete=True,seconds=quality["video_seconds"],
                  shots=quality["shots"],voice=quality["voice"])
    save_json(output/"progress.json",status)
    print("EXPLAINER_COMPLETE "+json.dumps(status),flush=True)
    return quality

def demo(output, seconds=3.2):
    """Offline mechanical/render demonstration; the tone is explicitly not production narration."""
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    shot={"beat_id":"DEMO","scene_id":1,"chapter":"Hook","start_frame":0,
          "frames":round(seconds*FPS),"fps":FPS,"layout":"comparison","visual_reason":"Offline renderer exercise",
          "nodes":[{"id":"reader","kind":"person","label":"Reader","pose":"point","expression":"curious",
                    "adornment":"glasses","paths":[]},
                   {"id":"book","kind":"open_book","label":"Evidence","pose":"neutral","expression":"neutral",
                    "adornment":"none","paths":[]}],
          "links":[{"from":"reader","to":"book","style":"arrow"}]}
    font_identity=prepare_font(output/"fonts")
    part=render_shot(shot,[{"start":.1,"end":seconds-.1,"text":"A clear illustration explains a relationship."}],
                     output/"renders",640,360,font_identity)
    audio=output/"test-tone.wav"
    ffmpeg("-f","lavfi","-i",f"sine=frequency=220:sample_rate=48000:duration={seconds}",
           "-af","volume=0.02","-ac","2",audio)
    final=output/"renderer-demo.mp4"
    concatenate([part],audio,final,output)
    picture_evidence({"shots":[shot]},output,log=True)
    save_json(output/"demo.json",{"production_narration":False,"seconds":duration(final),
                                 "purpose":"Offline rendering, motion, encoding and muxing check"})
    return final

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["configure","run","demo"],nargs="?",default="run")
    parser.add_argument("--request",type=Path,default=ROOT/"work/explainer-request.json")
    parser.add_argument("--output",type=Path,default=OUTPUT)
    parser.add_argument("--work",type=Path,default=WORK)
    parser.add_argument("--stop-after",choices=["writing","narration","direction"])
    args=parser.parse_args(argv)
    try:
        if args.command=="configure":
            configure()
        elif args.command=="demo":
            demo(args.output)
        else:
            produce(read_json(args.request),args.work,args.output,stop_after=args.stop_after)
        return 0
    except (PipelineError,OSError,ValueError,KeyError,RuntimeError) as exc:
        args.output.mkdir(parents=True,exist_ok=True)
        save_json(args.output/"failure.json",{"complete":False,"error":str(exc),
                  "exception":type(exc).__name__,"checkpoint":"explainer-checkpoint"})
        print("EXPLAINER_STOPPED "+str(exc),flush=True)
        return 75 if isinstance(exc,QuotaDeferred) else 1

if __name__=="__main__":
    raise SystemExit(main())
