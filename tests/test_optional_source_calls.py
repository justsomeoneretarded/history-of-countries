"""One unavailable optional source must not spend three long provider attempts."""
import pytest,requests
from history_of_countries.media_api import MediaAPI,TransientAPIUnavailable
from history_of_countries.core import read_json

def test_optional_source_attempt_is_bounded_but_later_ordinary_calls_keep_retries(tmp_path,monkeypatch):
    monkeypatch.setenv("GEMINI_MEDIA_LEDGER",str(tmp_path/"ledger.json"))
    monkeypatch.setenv("GEMINI_SCHEMA_MODE","prompt")
    now=[1000.]
    def sleep(seconds):now[0]+=seconds
    class Session:
        calls=[]
        def post(self,url,**kwargs):
            self.calls.append(kwargs)
            response=requests.Response();response.status_code=503;response._content=b'{"error":{"message":"Unavailable"}}'
            return response
    session=Session();api=MediaAPI(tmp_path/"api",session=session,clock=lambda:now[0],sleeper=sleep)
    body={"contents":[{"role":"user","parts":[{"text":"Watch this source."}]}],
          "generationConfig":{"responseJsonSchema":{"type":"object"}}}
    with pytest.raises(TransientAPIUnavailable,match="one optional source attempt"):
        api.optional_request("gemini-3.8-flash","models/test:generateContent",body,"text")
    assert len(session.calls)==1 and session.calls[0]["timeout"]==(15,120)
    assert "responseJsonSchema" in session.calls[0]["json"]["generationConfig"]
    assert api._optional_source_call is False
    with pytest.raises(TransientAPIUnavailable,match="three attempts"):
        api.request("gemini-3.8-flash","models/test:generateContent",body,"text")
    assert len(session.calls)==4
    assert all(call["timeout"]==(15,180) for call in session.calls[1:])
    ledger=read_json(tmp_path/"ledger.json")
    assert len(ledger["calls"])==4 and now[0]>=1000+3*65


def test_optional_picture_text_tries_each_free_route_once_and_restores_normal_mode(tmp_path,monkeypatch):
    monkeypatch.setenv("GEMINI_MEDIA_LEDGER",str(tmp_path/"ledger.json"))
    now=[1000.]
    def sleep(seconds):now[0]+=seconds
    class Outage:
        def __init__(self):self.calls=[]
        def post(self,url,**kwargs):
            self.calls.append((url,kwargs))
            response=requests.Response();response.status_code=503;response._content=b"Temporary service outage"
            return response
    service=Outage();api=MediaAPI(tmp_path/"api",session=service,clock=lambda:now[0],sleeper=sleep)
    with pytest.raises(TransientAPIUnavailable):
        api.optional_text("Choose pictures.",{},{"type":"object"},model="gemini-3.5-flash-lite")
    assert len(service.calls)==2
    assert all(call[1]["timeout"]==(15,120) for call in service.calls)
    assert all("responseJsonSchema" in call[1]["json"]["generationConfig"] for call in service.calls)
    assert not api._optional_source_call and now[0]>=1065
