"""Refine the finished picture edit using saved sources and accepted narration."""
from pathlib import Path
import argparse,json,shutil
from history_of_countries import frame_review,runner
from history_of_countries.core import ROOT,PipelineError,read_json,save_json,key
from history_of_countries.media_api import MediaAPI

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
                        "notes":report["notes"],"errors":report["errors"]})
        save_json(output/"finished-frame-review.json",summary)
        updated,changed=frame_review.apply_notes(catalogue,report)
        if not deliberate:save_json(work/"media/media.json",updated)
        if index>=passes or deliberate:break
        if not changed:break
        archive=work/"visual-refinement"/("pass-"+str(index));archive.mkdir(parents=True,exist_ok=True)
        for name in ("timeline.json","sourcing.json","quality.json","storyboard.json"):
            path=output/name
            if path.exists():shutil.copy2(path,archive/name)
        save_json(archive/"appearance-review.json",report)
        catalogue=updated
        save_json(work/"media/media.json",catalogue)
        print("FINISHED_FRAME_REFINEMENT "+json.dumps({"pass":index+1,"appearance_notes":len(report["notes"]),
            "assets_with_new_preferences":len(changed),"scope":"Rerender with accepted speech and the same retained source library"}),flush=True)
        runner.render(script,speech,catalogue,work,output,"cinematic",api=api,request=request)
    summary["remaining_notes"]=len(history[-1]["notes"]) if history else 0
    summary["assessed"]=bool(history) and history[-1]["assessed"]
    summary["models_used"]=sorted({model for row in history for model in row.get("models_used",[])})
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
    args=parser.parse_args(argv)
    try:
        refine(read_json(args.request),args.work,args.output,passes=args.passes)
        return 0
    except (PipelineError,ValueError,KeyError,OSError) as exc:
        # Preserve the playable export and diagnostics if an optional provider is unavailable.
        save_json(args.output/"finished-frame-review-error.json",{"error":str(exc),"scope":"Optional finished-film refinement; saved narration and sources retained"})
        print("Finished-film refinement saved diagnostics: "+str(exc),flush=True)
        return 0

if __name__=="__main__":raise SystemExit(main())
