"""Provider overload can use another supported Gemini model; quotas remain explicit."""
import json
import requests
import pytest
from history_of_countries.media_api import MediaAPI
from history_of_countries.gemini import QuotaDeferred

class Clock:
    now=0.
    def time(self):return self.now
    def sleep(self,seconds):self.now+=seconds

class Service:
    def __init__(self,quota=False):self.models=[];self.quota=quota
    def post(self,url,**kwargs):
        self.models.append(url.split("/models/")[-1].split(":")[0])
        response=requests.Response()
        if self.quota:
            response.status_code=429;response._content=b'{"error":{"message":"quota per day exhausted"}}'
        elif "gemini-3.1-flash-lite" in url:
            response.status_code=503;response._content=b'{"error":{"message":"model is overloaded"}}'
        else:
            response.status_code=200
            response._content=json.dumps({"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":'{"ok":true}'}]}}]}).encode()
        return response

def test_repeated_503_uses_the_supported_gemini_text_fallback(tmp_path,monkeypatch):
    monkeypatch.delenv("GEMINI_MEDIA_LEDGER",raising=False)
    service=Service();clock=Clock()
    api=MediaAPI(tmp_path,session=service,clock=clock.time,sleeper=clock.sleep)
    result=api.text("Return JSON.",{},{"type":"object"},model="gemini-3.1-flash-lite")
    assert result=={"ok":True}
    assert service.models==["gemini-3.1-flash-lite"]*3+["gemini-3.5-flash-lite"]

def test_daily_quota_does_not_trigger_a_service_outage_fallback(tmp_path,monkeypatch):
    monkeypatch.delenv("GEMINI_MEDIA_LEDGER",raising=False)
    service=Service(quota=True);clock=Clock()
    api=MediaAPI(tmp_path,session=service,clock=clock.time,sleeper=clock.sleep)
    with pytest.raises(QuotaDeferred):
        api.text("Return JSON.",{},{"type":"object"},model="gemini-3.1-flash-lite")
    assert service.models==["gemini-3.1-flash-lite"]
