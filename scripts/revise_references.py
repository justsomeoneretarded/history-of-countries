"""Revise people/year language and render the same picture sequence."""
from pathlib import Path
import argparse,json,os,re,shutil,subprocess,sys
from history_of_countries.core import ROOT,PipelineError,key,read_json,save_json
from history_of_countries.voices import canonical_voice,needs_custom
from history_of_countries.presentation import display_date
from history_of_countries.speech_verify import spoken_form
from history_of_countries import reference_edit
from history_of_countries.gemini import QuotaDeferred

WORK=ROOT/"work/countries"
OUTPUT=ROOT/"output/countries"
REQUEST=ROOT/"work/text-revision-request.json"

def configure():
    event=read_json(Path(os.environ["GITHUB_EVENT_PATH"]))
    raw=(event.get("inputs",{}) if os.environ.get("GITHUB_EVENT_NAME")=="workflow_dispatch"
         else read_json(ROOT/"production/narration-edits/latest.json"))
    run=str(raw.get("resume_run",""))
    if not re.fullmatch(r"\d{1,20}",run):raise PipelineError("Supply the saved full-video run ID")
    picture_run=str(raw.get("picture_run") or run)
    if not re.fullmatch(r"\d{1,20}",picture_run):raise PipelineError("Supply a numeric completed-picture run ID")
    voice=raw.get("voice","keep")
    if voice!="keep":voice=canonical_voice(voice)
    save_json(REQUEST,{"resume_run":run,"picture_run":picture_run,"voice":voice})
    with open(os.environ["GITHUB_ENV"],"a") as env:env.write("RESUME_RUN="+run+"\nPICTURE_RUN="+picture_run+"\nRESUME_ARTIFACT=countries-checkpoint\n")

def prepare():
    request=read_json(REQUEST);source=ROOT/"work/restore"
    settings=read_json(source/"request.json")
    previous=read_json(source/"speech/speech.json")
    voice=previous["voice"] if request["voice"]=="keep" else request["voice"]
    voice=canonical_voice(voice)
    save_json(ROOT/"work/input.json",{**settings,"voice":voice,"phase":"full",
        "youtube":True,"youtube_urls":[],"review_cut":False,"reuse_catalogue":True,
        "retain_reviewed_media":True,"retained_script_for_narrator":True})
    environment={**os.environ,"RESUME_ARTIFACT":"countries-checkpoint"}
    subprocess.run([sys.executable,str(ROOT/"scripts/request.py"),"restore"],check=True,cwd=ROOT,env=environment)
    request["selected_voice"]=voice;save_json(REQUEST,request)
    with open(os.environ["GITHUB_ENV"],"a") as env:
        env.write("NARRATION_NEEDS_CUSTOM="+str(needs_custom(voice)).lower()+"\n")
    print("Narration/text revision keeps the saved story and source pictures; selected voice: "+voice,flush=True)

def run():
    from history_of_countries.media_api import MediaAPI
    from history_of_countries.narration import produce
    from history_of_countries.director_script import script_metrics
    from history_of_countries.runner import render
    from history_of_countries.listening import review as listen
    request=read_json(REQUEST);settings=read_json(ROOT/"work/input.json")
    api=MediaAPI(WORK/"gemini")
    base=WORK/"reference-base-script.json"
    if not base.exists():shutil.copy2(WORK/"script.json",base)
    original=read_json(base)
    from history_of_countries import bootstrap
    bootstrap.ensure(original["title"]+" "+original.get("summary",""))
    saved_timeline=WORK/"reference-picture-timeline.json"
    if not saved_timeline.exists():shutil.copy2(ROOT/"work/original-output/timeline.json",saved_timeline)
    original_timeline=read_json(saved_timeline)
    catalogue=read_json(WORK/"media/media.json");catalogue_identity=key(catalogue)
    edited,report=reference_edit.revise(api,original,WORK)
    print("REFERENCE_LANGUAGE_EDIT "+json.dumps(report,ensure_ascii=False),flush=True)
    save_json(WORK/"script.json",edited);save_json(WORK/"writing-metrics.json",script_metrics(edited))
    (WORK/"script.txt").write_text("\n\n".join(scene["narration"] for scene in edited["scenes"]))
    speech=produce(api,edited,request["selected_voice"],WORK/"speech")
    seconds=sum(row["duration"] for row in speech["scenes"])
    save_json(WORK/"narration-metrics.json",{"voice":speech["voice"],"provider":speech["provider"],
        "models_used":speech["models_used"],"selection":speech.get("selection"),
        "narration_seconds":seconds,"written_words":edited["word_count"],
        "words_per_minute":edited["word_count"]*60/seconds,"target_seconds":settings["minutes"]*60,
        "time_stretch_applied":False,"scope":"New complete narration for a language-only edit"})
    inputs=[{"scene_id":scene["scene_id"],"written":scene["narration"],
        "spoken":spoken_form(scene["narration"]),
        "date_label":display_date(scene["date_label"])} for scene in edited["scenes"]]
    save_json(WORK/"spoken-reference-inputs.json",inputs)
    print("REFERENCE_SPOKEN_INPUTS "+json.dumps(inputs,ensure_ascii=False),flush=True)
    pictures=reference_edit.retime(original_timeline,edited,speech,catalogue)
    # Scope and subject are unchanged. Retain the accepted packaging rather than
    # spending another model call on a new title or thumbnail.
    metadata=WORK/"directed-packaging.json"
    if metadata.exists():
        old=read_json(metadata)
        old["fingerprint"]=key("directed-packaging-v4-concrete-hook-and-portrait",edited["title"],
            [scene["narration"] for scene in edited["scenes"]])
        save_json(metadata,old)
    movie=render(edited,speech,catalogue,WORK,OUTPUT,"cinematic",api=None,
        request={**settings,"phase":"full","retained_script_for_narrator":True},picture_timeline=pictures)
    # Keep the accepted thumbnail exactly. Chapter timestamps in the newly
    # packaged description follow the revised speech.
    for name in ("thumbnail.jpg","thumbnail-plan.json"):
        source=ROOT/"work/original-output"/name
        if source.exists():shutil.copy2(source,OUTPUT/name)
    checks=read_json(OUTPUT/"package-checks.json");checks["thumbnail_bytes"]=(OUTPUT/"thumbnail.jpg").stat().st_size
    save_json(OUTPUT/"package-checks.json",checks)
    save_json(OUTPUT/"narrator-selection.json",{"requested":request["voice"],"selected":speech["voice"],
        "provider":speech["provider"],"models_used":speech["models_used"],"selection":speech.get("selection")})
    save_json(OUTPUT/"reference-edit.json",report);save_json(OUTPUT/"spoken-reference-inputs.json",inputs)
    save_json(OUTPUT/"original-picture-timeline.json",original_timeline)
    unchanged=key(read_json(WORK/"media/media.json"))==catalogue_identity
    if not unchanged:raise PipelineError("A text-only revision altered the source catalogue")
    def source_span(row):
        frames=int(row["frames"])-round(float(row.get("outro_hold_seconds",0))*30)
        return frames*float(row.get("source_playback_rate",1.))/30
    sequence=[row["asset_id"] for row in original_timeline]==[row["asset_id"] for row in pictures]
    windows=all(abs(source_span(a)-source_span(b))<1e-6 for a,b in zip(original_timeline,pictures))
    if not sequence or not windows:raise PipelineError("A text-only revision changed its source windows")
    audit={"source_run":request.get("picture_run",request["resume_run"]),"checkpoint_run":request["resume_run"],"scope":"Narration, canonical captions and date-label formatting",
        "picture_sequence_preserved":sequence,"source_time_windows_preserved":windows,"picture_count":len(pictures),
        "source_start_points_preserved":all(a.get("source_start",0)==b.get("source_start",0) for a,b in zip(original_timeline,pictures)),
        "catalogue_and_first_source_observations_unchanged":unchanged,
        "new_source_searches":0,"new_source_inspections":0,"picture_relevance_pass":False,
        "source_playback_retimed_to_new_speech":True,"narration_time_stretch":False}
    save_json(OUTPUT/"text-only-edit-checks.json",audit)
    print("REFERENCE_EDIT_CHECKS "+json.dumps(audit),flush=True)
    listen(api,movie,speech,edited,WORK,OUTPUT)
    print("REFERENCE_EDIT_VIDEO "+str(movie),flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=("configure","prepare","run"));args=parser.parse_args()
    try:
        {"configure":configure,"prepare":prepare,"run":run}[args.command]()
        return 0
    except (PipelineError,OSError,ValueError,KeyError,subprocess.CalledProcessError) as exc:
        OUTPUT.mkdir(parents=True,exist_ok=True)
        save_json(OUTPUT/"failure.json",{"error":str(exc),"scope":"Narration/text revision","upload_ready":False})
        print("Narration/text revision stopped: "+str(exc),flush=True)
        return 75 if isinstance(exc,QuotaDeferred) else 1

if __name__=="__main__":raise SystemExit(main())
