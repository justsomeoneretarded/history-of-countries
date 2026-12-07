"""Keep the last complete video package when optional refinement is interrupted."""
from pathlib import Path
import signal
import pytest
from scripts import refine_episode
from history_of_countries.core import PipelineError,save_json,read_json

def package(root):
    root.mkdir()
    (root/"final.mp4").write_bytes(b"complete accepted movie")
    save_json(root/"timeline.json",[{"version":"accepted"}])
    save_json(root/"quality.json",{"passed":True,"version":"accepted"})
    (root/"description.txt").write_text("Accepted description")
    return root

@pytest.mark.parametrize("error",[PipelineError,refine_episode.RefinementDeadline])
def test_interrupted_candidate_preserves_movie_and_matching_metadata(tmp_path,monkeypatch,error):
    output=package(tmp_path/"output");work=tmp_path/"work"
    def interrupted(script,speech,catalogue,work,candidate,*args,**kwargs):
        (candidate/"final.mp4").write_bytes(b"incomplete candidate")
        save_json(candidate/"timeline.json",[{"version":"partial"}])
        raise error("Interrupted optional work")
    monkeypatch.setattr(refine_episode.runner,"render",interrupted)
    with pytest.raises(error):
        refine_episode.render_candidate({}, {}, {},work,output,object(),{})
    assert (output/"final.mp4").read_bytes()==b"complete accepted movie"
    assert read_json(output/"timeline.json")==[{"version":"accepted"}]
    assert read_json(output/"quality.json")=={"passed":True,"version":"accepted"}
    assert not (work/"visual-refinement/candidate-output").exists()

def test_completed_candidate_publishes_movie_and_metadata_together(tmp_path,monkeypatch):
    output=package(tmp_path/"output");work=tmp_path/"work"
    def completed(script,speech,catalogue,work,candidate,*args,**kwargs):
        (candidate/"final.mp4").write_bytes(b"complete refined movie")
        save_json(candidate/"timeline.json",[{"version":"refined"}])
        save_json(candidate/"quality.json",{"passed":True,"version":"refined"})
        save_json(work/"progress.json",{"complete":True,"output":str(candidate)})
    monkeypatch.setattr(refine_episode.runner,"render",completed)
    refine_episode.render_candidate({}, {}, {},work,output,object(),{})
    assert (output/"final.mp4").read_bytes()==b"complete refined movie"
    assert read_json(output/"timeline.json")==[{"version":"refined"}]
    assert read_json(output/"quality.json")["version"]=="refined"
    assert (output/"description.txt").read_text()=="Accepted description"
    assert read_json(work/"progress.json")["output"]==str(output)
    assert not (work/"visual-refinement/previous-output").exists()

def test_cli_deadline_bypasses_provider_exception_wrappers_and_defers_cleanly(tmp_path,monkeypatch):
    output=package(tmp_path/"output");source=tmp_path/"request.json"
    save_json(source,{"phase":"full"})
    save_json(output/"delivery.json",{"upload_ready":True})
    timers=[];previous=signal.getsignal(signal.SIGALRM)
    def timer(kind,seconds,*args):
        timers.append(seconds);return (0.,0.)
    monkeypatch.setattr(signal,"setitimer",timer)
    def stalled(*args,**kwargs):
        try:
            signal.getsignal(signal.SIGALRM)(signal.SIGALRM,None)
        except Exception:
            pytest.fail("A provider wrapper swallowed the refinement deadline")
    monkeypatch.setattr(refine_episode,"refine",stalled)
    result=refine_episode.main(["--request",str(source),"--work",str(tmp_path/"work"),"--output",str(output)])
    assert result==0 and timers==[3300,0]
    assert signal.getsignal(signal.SIGALRM)==previous
    assert (output/"final.mp4").read_bytes()==b"complete accepted movie"
    report=read_json(output/"finished-frame-review.json")
    assert report["status"]=="budget_deferred" and report["complete_export_preserved"]
    assert not report["assessed"]
    assert read_json(output/"delivery.json")["upload_ready"]
