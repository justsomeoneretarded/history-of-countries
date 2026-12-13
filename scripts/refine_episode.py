"""Refine the finished picture edit using saved sources and accepted narration."""
from pathlib import Path
import argparse,json,shutil,signal
from contextlib import contextmanager
from history_of_countries import frame_review,runner
from history_of_countries.core import ROOT,PipelineError,read_json,save_json,key
from history_of_countries.media_api import MediaAPI

class RefinementDeadline(BaseException):
    """Stop optional work even through provider wrappers that catch Exception."""

@contextmanager
def review_time_budget(seconds):
    if seconds<=0:raise ValueError("The optional review time budget must be positive")
    previous_handler=signal.getsignal(signal.SIGALRM)
    def expired(signum,frame):
        raise RefinementDeadline("Optional picture refinement reached its time budget")
    signal.signal(signal.SIGALRM,expired)
    previous_timer=signal.setitimer(signal.ITIMER_REAL,seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        signal.signal(signal.SIGALRM,previous_handler)
        if previous_timer[0]>0:signal.setitimer(signal.ITIMER_REAL,*previous_timer)

def render_candidate(script,speech,catalogue,work,output,api,request,picture_timeline=None):
    """Publish a complete package together; interrupted candidates stay private."""
    work=Path(work);output=Path(output)
    staging=work/"visual-refinement";staging.mkdir(parents=True,exist_ok=True)
    candidate=staging/"candidate-output";backup=staging/"previous-output"
    if candidate.exists():shutil.rmtree(candidate)
    shutil.copytree(output,candidate)
    try:
        runner.render(script,speech,catalogue,work,candidate,"cinematic" if request.get("phase")=="full" else "preview",api=api,request=request,picture_timeline=picture_timeline)
        if backup.exists():shutil.rmtree(backup)
        try:
            output.replace(backup)
            candidate.replace(output)
        except BaseException:
            if not output.exists() and backup.exists():backup.replace(output)
            raise
        progress=work/"progress.json"
        if progress.exists():
            value=read_json(progress)
            if value.get("complete"):
                value["output"]=str(output);save_json(progress,value)
    finally:
        if candidate.exists():shutil.rmtree(candidate)
        if output.exists() and backup.exists():shutil.rmtree(backup)

def record_deferred(output,message,status):
    output=Path(output);preserved=(output/"final.mp4").is_file()
    path=output/"finished-frame-review.json"
    summary=read_json(path) if path.exists() else {"passes":[]}
    summary.update(status=status,assessed=False,complete_export_preserved=preserved,
        deferred_reason=message,scope="Optional finished-film advice; no source eligibility or historical certification")
    save_json(path,summary)
    save_json(output/"finished-frame-review-error.json",{"error":message,"complete_export_preserved":preserved,
        "scope":"Optional refinement deferred; the last complete export remains available"})
    delivery=output/"delivery.json"
    if delivery.exists():
        value=read_json(delivery)
        value["finished_frame_review"]={"assessed":False,"status":status,"complete_export_preserved":preserved}
        save_json(delivery,value)
    print("COUNTRIES_FINISHED_FRAME_REVIEW "+json.dumps(summary,ensure_ascii=False),flush=True)

def refine(request,work,output,api=None,passes=2):
    work=Path(work);output=Path(output);movie=output/"final.mp4"
    if request.get("phase")!="full" or request.get("review_cut") or not movie.exists():
        return {"status":"not_a_full_export","passes":[]}
    script=read_json(work/"script.json");speech=read_json(work/"speech/speech.json")
    catalogue=read_json(work/"media/media.json")
    catalogue=runner.apply_visual_notes(catalogue,request.get("visual_notes",[]))
    catalogue["visual_mode"]=request.get("visual_mode","footage_first")
    api=api or MediaAPI(work/"gemini")
    deliberate=bool(request.get("scene_asset_orders") or request.get("shot_replacements"))
    history=[];summary={"scope":"Finished-film appearance refinement only. Saved source observations and accepted narration are reused; no source discovery, clip reinspection, script fact review or new TTS.",
                       "passes":history,"status":"reviewed","automatic_refinement":not deliberate}
    for index in range(passes+1):
        timeline=read_json(output/"timeline.json")
        report=frame_review.review(api,movie,script,timeline,catalogue,work,pass_index=index)
        save_json(work/"finished-frame-review-latest.json",{"script_fingerprint":key(script),"review":report})
        history.append({"pass":index,"assessed":report["assessed"],"sample_count":report["sample_count"],"models_used":report.get("models_used",[]),
                        "notes":report["notes"],"errors":report["errors"],"style_fallback":report.get("style_fallback")})
        save_json(output/"finished-frame-review.json",summary)
        updated,changed=frame_review.apply_notes(catalogue,report)
        if not deliberate:save_json(work/"media/media.json",updated)
        if index>=passes or deliberate:break
        if not report.get("notes"):break
        from history_of_countries import targeted_pictures
        pictures,picture_repairs=targeted_pictures.revise(api,script,updated,timeline,report,work)
        history[-1]["picture_repairs"]=picture_repairs
        if not picture_repairs["changes"]:break
        archive=work/"visual-refinement"/("pass-"+str(index));archive.mkdir(parents=True,exist_ok=True)
        for name in ("timeline.json","sourcing.json","quality.json","storyboard.json"):
            path=output/name
            if path.exists():shutil.copy2(path,archive/name)
        save_json(archive/"appearance-review.json",report)
        catalogue=updated
        save_json(work/"media/media.json",catalogue)
        print("FINISHED_FRAME_REFINEMENT "+json.dumps({"pass":index+1,"appearance_notes":len(report["notes"]),
            "assets_with_new_preferences":len(changed),"scope":"Replace flagged cuts only; retain other cuts, exact timing and encoded soundtrack"}),flush=True)
        render_candidate(script,speech,catalogue,work,output,api,
            {**request,"targeted_picture_repair":True,"preserve_encoded_audio":str(movie)},picture_timeline=pictures)
    summary["remaining_notes"]=len(history[-1]["notes"]) if history else 0
    summary["assessed"]=bool(history) and history[-1]["assessed"]
    summary["models_used"]=sorted({model for row in history for model in row.get("models_used",[])+row.get("picture_repairs",{}).get("models_used",[])})
    save_json(output/"finished-frame-review.json",summary)
    delivery=output/"delivery.json"
    if delivery.exists():
        value=read_json(delivery)
        value["finished_frame_review"]={"assessed":summary["assessed"],"passes":len(history),
            "remaining_notes":summary["remaining_notes"],"scope":"Appearance advice, not historical certification or source eligibility"}
        save_json(delivery,value)
    print("COUNTRIES_FINISHED_FRAME_REVIEW "+json.dumps(summary,ensure_ascii=False),flush=True)
    return summary

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request",type=Path,default=ROOT/"work/input.json")
    parser.add_argument("--work",type=Path,default=ROOT/"work/countries")
    parser.add_argument("--output",type=Path,default=ROOT/"output/countries")
    parser.add_argument("--passes",type=int,choices=(1,2),default=2)
    parser.add_argument("--time-budget-seconds",type=float,default=55*60)
    args=parser.parse_args(argv)
    try:
        with review_time_budget(args.time_budget_seconds):
            refine(read_json(args.request),args.work,args.output,passes=args.passes)
        return 0
    except RefinementDeadline as exc:
        record_deferred(args.output,str(exc),"budget_deferred")
        return 0
    except (PipelineError,ValueError,KeyError,OSError) as exc:
        record_deferred(args.output,str(exc),"deferred")
        return 0

if __name__=="__main__":raise SystemExit(main())
