"""Transport contracts: soft JSON still validates downstream; no paid-model or quota bypass."""
import json
import pytest
import requests
from history_of_countries.media_api import MediaAPI
from history_of_countries.gemini import QuotaDeferred

class Session:
    def __init__(self):self.bodies=[]
    def post(self,url,**kwargs):
        self.bodies.append(kwargs['json'])
        response=requests.Response();response.status_code=200
        response._content=json.dumps({'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'{"ok":true}'}]}}]}).encode()
        return response

def gateway(tmp_path,monkeypatch):
    monkeypatch.setenv('GEMINI_MEDIA_LEDGER',str(tmp_path/'ledger.json'))
    now=[1000.]
    def sleep(seconds):now[0]+=seconds
    session=Session()
    return MediaAPI(tmp_path/'api',session=session,clock=lambda:now[0],sleeper=sleep),session

def test_soft_mode_moves_bounds_to_prompt_without_mutating_caller(tmp_path,monkeypatch):
    api,session=gateway(tmp_path,monkeypatch);monkeypatch.setenv('GEMINI_SCHEMA_MODE','prompt')
    shape={'type':'object','properties':{'ok':{'type':'string','minLength':6}}}
    body={'contents':[{'role':'user','parts':[{'text':'Return JSON.'}]}],'generationConfig':{'responseJsonSchema':shape}}
    api.request('gemini-3.5-flash-lite','models/test:generateContent',body,'text')
    sent=session.bodies[0]
    assert 'responseJsonSchema' not in sent['generationConfig']
    assert sent['generationConfig']['responseMimeType']=='application/json'
    assert '"minLength": 6' in sent['contents'][0]['parts'][0]['text']
    assert body['generationConfig']['responseJsonSchema']==shape
    assert body['contents'][0]['parts'][0]['text']=='Return JSON.'

def test_model_budgets_do_not_exhaust_another_free_model(tmp_path,monkeypatch):
    api,session=gateway(tmp_path,monkeypatch);monkeypatch.setenv('GEMINI_TEXT_REQUEST_BUDGET','1')
    body={'contents':[{'role':'user','parts':[{'text':'First request'}]}],'generationConfig':{}}
    api.request('gemini-3.5-flash-lite','models/test:generateContent',body,'text')
    api.request('gemini-3.8-flash','models/test:generateContent',body,'text')
    with pytest.raises(QuotaDeferred):
        api.request('gemini-3.8-flash','models/test:generateContent',{**body,'extra':'uncached'},'text')
    assert len(session.bodies)==2

def test_schema_modes_use_distinct_response_cache_entries(tmp_path,monkeypatch):
    api,session=gateway(tmp_path,monkeypatch)
    body={'contents':[{'role':'user','parts':[{'text':'Return JSON.'}]}],'generationConfig':{'responseJsonSchema':{'type':'object'}}}
    monkeypatch.setenv('GEMINI_SCHEMA_MODE','native')
    api.request('gemini-3.5-flash-lite','models/test:generateContent',body,'text')
    monkeypatch.setenv('GEMINI_SCHEMA_MODE','prompt')
    api.request('gemini-3.5-flash-lite','models/test:generateContent',body,'text')
    api.request('gemini-3.5-flash-lite','models/test:generateContent',body,'text')
    assert len(session.bodies)==2


def test_gemma_uses_plain_text_schema_and_supported_generation_controls(tmp_path,monkeypatch):
    api,session=gateway(tmp_path,monkeypatch)
    monkeypatch.setenv('GEMINI_SCHEMA_MODE','native')
    shape={'type':'object','required':['ok'],'properties':{'ok':{'type':'boolean'}}}
    assert api.text('Return JSON.',{},shape,model='gemma-4-26b-a4b-it')=={'ok':True}
    sent=session.bodies[0]
    assert 'responseJsonSchema' not in sent['generationConfig']
    assert 'responseMimeType' not in sent['generationConfig']
    assert sent['generationConfig']['thinkingConfig']=={'thinkingLevel':'MINIMAL'}
    assert '"required": ["ok"]' in sent['contents'][0]['parts'][0]['text']

def test_plain_text_gemma_accepts_only_a_complete_json_fence():
    from history_of_countries.media_api import json_text
    fence=chr(96)*3
    assert json_text(fence+'json\n{"ok":true}\n'+fence,'gemma-4-31b-it')=='{"ok":true}'
    assert json_text('Here is some text {"ok":true}','gemma-4-31b-it').startswith('Here is')

def test_gemma_invalid_json_is_not_saved_as_an_accepted_response(tmp_path,monkeypatch):
    from history_of_countries.core import PipelineError
    class InvalidSession(Session):
        def post(self,url,**kwargs):
            response=super().post(url,**kwargs)
            response._content=json.dumps({'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'not JSON'}]}}]}).encode()
            return response
    monkeypatch.setenv('GEMINI_MEDIA_LEDGER',str(tmp_path/'ledger.json'))
    api=MediaAPI(tmp_path/'api',session=InvalidSession())
    with pytest.raises(PipelineError,match='not cached'):
        api.text('Return JSON.',{}, {'type':'object'},model='gemma-4-26b-a4b-it')
    assert not list((tmp_path/'api').glob('*.json'))

def test_gemma_is_not_used_for_video_or_image_review(tmp_path,monkeypatch):
    from history_of_countries.core import PipelineError
    api,session=gateway(tmp_path,monkeypatch)
    body={'contents':[{'parts':[{'inlineData':{'mimeType':'video/mp4','data':'AA=='}}]}],'generationConfig':{}}
    with pytest.raises(PipelineError,match='text-only'):
        api.request('gemma-4-31b-it','models/test:generateContent',body,'text')
    assert session.bodies==[]


def test_incomplete_output_retains_finish_and_usage_without_thought_content(tmp_path,monkeypatch):
    from history_of_countries.core import PipelineError
    class Incomplete(Session):
        def post(self,url,**kwargs):
            response=super().post(url,**kwargs)
            response._content=json.dumps({
             'candidates':[{'finishReason':'MAX_TOKENS','content':{'parts':[
              {'thought':True,'text':'private intermediate reasoning'},
              {'text':'{"nodes":['}]}}],
             'usageMetadata':{'thoughtsTokenCount':3400}}).encode()
            return response
    monkeypatch.setenv('GEMINI_MEDIA_LEDGER',str(tmp_path/'ledger.json'))
    api=MediaAPI(tmp_path/'api',session=Incomplete())
    with pytest.raises(PipelineError,match='finishReason=MAX_TOKENS'):
        api.text('Return JSON.',{}, {'type':'object'},max_output=3500,model='gemma-4-26b-a4b-it')
    assert not list((tmp_path/'api').glob('*.json'))
    diagnostic=json.loads(next((tmp_path/'api/diagnostics').glob('*.json')).read_text())
    assert diagnostic['requested_max_output']==3500
    assert diagnostic['response']['usageMetadata']['thoughtsTokenCount']==3400
    assert 'private intermediate' not in json.dumps(diagnostic)


def test_hydrogen_keeps_native_json_and_uses_its_documented_thinking_budget(tmp_path,monkeypatch):
    api,session=gateway(tmp_path,monkeypatch)
    monkeypatch.setenv('GEMINI_SCHEMA_MODE','prompt')
    shape={'type':'object','required':['ok'],'properties':{'ok':{'type':'boolean'}}}
    body={'contents':[{'role':'user','parts':[{'text':'Return JSON.'}]}],
          'generationConfig':{'responseJsonSchema':shape,'responseMimeType':'application/json',
                              'maxOutputTokens':3500,'temperature':.65,'topP':.9,'topK':32}}
    api.request('gemini-4-hydrogen','models/gemini-4-hydrogen:generateContent',body,'text')
    sent=session.bodies[0]['generationConfig']
    assert sent['responseJsonSchema']==shape
    assert sent['responseMimeType']=='application/json'
    assert sent['maxOutputTokens']==65536
    assert sent['thinkingConfig']=={'thinkingLevel':'LOW'}
    assert not {'temperature','topP','topK'} & set(sent)
    assert body['generationConfig']['maxOutputTokens']==3500

@pytest.mark.parametrize('model',['gemini-4-carbon','gemini-4-argon','gemini-4-neon'])
def test_paid_only_gemini4_models_remain_outside_the_free_router(model,tmp_path,monkeypatch):
    from history_of_countries.core import PipelineError
    api,session=gateway(tmp_path,monkeypatch)
    with pytest.raises(PipelineError,match='Unverified free-tier'):
        api.request(model,'models/test:generateContent',{},'text')
    assert not session.bodies


def test_daily_primary_quota_uses_free_gemini_and_remembers_the_actual_provider_day(tmp_path,monkeypatch):
    from datetime import datetime,timezone
    monkeypatch.setenv("GEMINI_MEDIA_LEDGER",str(tmp_path/"ledger.json"))
    now=[datetime(2026,12,7,3,tzinfo=timezone.utc).timestamp()]
    class DailySession(Session):
        def __init__(self):super().__init__();self.urls=[];self.primary_attempts=0
        def post(self,url,**kwargs):
            self.urls.append(url)
            response=super().post(url,**kwargs)
            if "gemini-3.6-flash:" in url:
                self.primary_attempts+=1
                if self.primary_attempts==1:
                    response.status_code=429
                    response._content=json.dumps({"error":{"message":"PerDay free-tier requests exhausted"}}).encode()
            return response
    session=DailySession()
    def sleep(seconds):now[0]+=seconds
    api=MediaAPI(tmp_path/"api",session=session,clock=lambda:now[0],sleeper=sleep)
    body={"contents":[{"parts":[{"text":"Return JSON."},{"inlineData":{"mimeType":"image/jpeg","data":"AA=="}}]}],"generationConfig":{}}
    result=api.request("gemini-3.6-flash","models/gemini-3.6-flash:generateContent",body,"text")
    assert result["_effective_model"]=="gemini-3.5-flash-lite"
    assert session.primary_attempts==1 and len(session.urls)==2
    assert session.bodies[-1]==body
    api2=MediaAPI(tmp_path/"api",session=session,clock=lambda:now[0],sleeper=sleep)
    api2.request("gemini-3.6-flash","models/gemini-3.6-flash:generateContent",{**body,"new":"uncached"},"text")
    assert session.primary_attempts==1 and len(session.urls)==3
    # Midnight Pacific, not midnight UTC, starts the next provider quota day.
    now[0]=datetime(2026,12,7,8,1,tzinfo=timezone.utc).timestamp()
    result=api2.request("gemini-3.6-flash","models/gemini-3.6-flash:generateContent",{**body,"new":"next day"},"text")
    assert result["_effective_model"]=="gemini-3.6-flash" and session.primary_attempts==2
    assert api2.last_model=="gemini-3.6-flash"


def test_provider_fallback_never_bypasses_a_local_run_budget(tmp_path,monkeypatch):
    api,session=gateway(tmp_path,monkeypatch)
    monkeypatch.setenv("GEMINI_TEXT_REQUEST_BUDGET","1")
    body={"contents":[{"parts":[{"text":"First request"}]}],"generationConfig":{}}
    api.request("gemini-3.6-flash","models/gemini-3.6-flash:generateContent",body,"text")
    with pytest.raises(QuotaDeferred) as blocked:
        api.request("gemini-3.6-flash","models/gemini-3.6-flash:generateContent",{**body,"new":1},"text")
    assert blocked.value.source=="local_budget" and len(session.bodies)==1


def test_an_accepted_primary_cache_remains_usable_after_its_daily_quota_is_exhausted(tmp_path,monkeypatch):
    api,session=gateway(tmp_path,monkeypatch)
    body={"contents":[{"parts":[{"text":"Saved writing"}]}],"generationConfig":{}}
    accepted=api.request("gemini-3.6-flash","models/gemini-3.6-flash:generateContent",body,"text")
    api._remember_daily_quota("gemini-3.6-flash")
    assert api.request("gemini-3.6-flash","models/gemini-3.6-flash:generateContent",body,"text")==accepted
    assert len(session.bodies)==1


def test_optional_review_uses_free_backup_after_a_temporary_outage_and_stops_repeating_the_failed_model(tmp_path,monkeypatch):
    monkeypatch.setenv("GEMINI_MEDIA_LEDGER",str(tmp_path/"ledger.json"))
    monkeypatch.setenv("GITHUB_RUN_ID","first-run")
    now=[1000.]
    class Outage(Session):
        def __init__(self):super().__init__();self.urls=[];self.fail_primary=True
        def post(self,url,**kwargs):
            self.urls.append(url);response=super().post(url,**kwargs)
            if self.fail_primary and "gemini-3.6-flash:" in url:
                response.status_code=503
                response._content=b"Temporarily unavailable"
            return response
    session=Outage()
    def sleep(seconds):now[0]+=seconds
    body={"contents":[{"parts":[{"text":"Review the finished film."}]}],"generationConfig":{}}
    api=MediaAPI(tmp_path/"api",session=session,clock=lambda:now[0],sleeper=sleep)
    first=api.optional_request("gemini-3.6-flash","models/gemini-3.6-flash:generateContent",body,"text")
    assert first["_effective_model"]=="gemini-3.5-flash-lite"
    assert sum("gemini-3.6-flash:" in url for url in session.urls)==1
    second=MediaAPI(tmp_path/"api",session=session,clock=lambda:now[0],sleeper=sleep)
    result=second.request("gemini-3.6-flash","models/gemini-3.6-flash:generateContent",{**body,"new":1},"text")
    assert result["_effective_model"]=="gemini-3.5-flash-lite"
    assert sum("gemini-3.6-flash:" in url for url in session.urls)==1
    # Another production can try the recovered preferred model again.
    monkeypatch.setenv("GITHUB_RUN_ID","next-run");session.fail_primary=False
    resumed=MediaAPI(tmp_path/"api",session=session,clock=lambda:now[0],sleeper=sleep)
    recovered=resumed.request("gemini-3.6-flash","models/gemini-3.6-flash:generateContent",{**body,"new":2},"text")
    assert recovered["_effective_model"]=="gemini-3.6-flash"
    assert sum("gemini-3.6-flash:" in url for url in session.urls)==2


def test_both_newer_free_models_unavailable_recover_with_older_multimodal_gemini(tmp_path,monkeypatch):
    monkeypatch.setenv("GEMINI_MEDIA_LEDGER",str(tmp_path/"ledger.json"))
    monkeypatch.setenv("GITHUB_RUN_ID","current-run")
    now=[1000.]
    class Recovery(Session):
        def __init__(self):super().__init__();self.urls=[]
        def post(self,url,**kwargs):
            self.urls.append(url);response=super().post(url,**kwargs)
            if "gemini-3.6-flash:" in url:
                response.status_code=429;response._content=b"PerDay free quota exhausted"
            elif "gemini-3.5-flash-lite:" in url:
                response.status_code=503;response._content=b"Temporary high demand"
            return response
    session=Recovery()
    def sleep(seconds):now[0]+=seconds
    api=MediaAPI(tmp_path/"api",session=session,clock=lambda:now[0],sleeper=sleep)
    body={"contents":[{"parts":[{"text":"Review the actual finished frames."},
        {"inlineData":{"mimeType":"image/jpeg","data":"AA=="}}]}],"generationConfig":{}}
    first=api.optional_request("gemini-3.6-flash","models/gemini-3.6-flash:generateContent",body,"text")
    assert first["_effective_model"]=="gemini-3.1-flash-lite"
    assert len(session.urls)==3 and session.bodies[-1]==body
    later=MediaAPI(tmp_path/"api",session=session,clock=lambda:now[0],sleeper=sleep)
    second=later.optional_request("gemini-3.6-flash","models/gemini-3.6-flash:generateContent",{**body,"new":1},"text")
    assert second["_effective_model"]=="gemini-3.1-flash-lite"
    assert len(session.urls)==4 and api.last_model=="gemini-3.1-flash-lite"
    assert sum("gemini-3.5-flash-lite:" in url for url in session.urls)==1

def test_bulk_free_model_fallback_still_does_not_bypass_local_budgets(tmp_path,monkeypatch):
    api,session=gateway(tmp_path,monkeypatch)
    monkeypatch.setenv("GEMINI_TEXT_REQUEST_BUDGET","1")
    body={"contents":[{"parts":[{"text":"Accepted bulk plan"}]}],"generationConfig":{}}
    api.request("gemini-3.5-flash-lite","models/gemini-3.5-flash-lite:generateContent",body,"text")
    with pytest.raises(QuotaDeferred) as blocked:
        api.request("gemini-3.5-flash-lite","models/gemini-3.5-flash-lite:generateContent",{**body,"new":1},"text")
    assert blocked.value.source=="local_budget" and len(session.bodies)==1

def test_cached_bulk_response_remains_usable_after_its_run_outage(tmp_path,monkeypatch):
    api,session=gateway(tmp_path,monkeypatch)
    body={"contents":[{"parts":[{"text":"Saved bulk plan"}]}],"generationConfig":{}}
    accepted=api.request("gemini-3.5-flash-lite","models/gemini-3.5-flash-lite:generateContent",body,"text")
    api._remember_run_outage("gemini-3.5-flash-lite")
    assert api.request("gemini-3.5-flash-lite","models/gemini-3.5-flash-lite:generateContent",body,"text")==accepted
    assert len(session.bodies)==1
    result=api.optional_request("gemini-3.5-flash-lite","models/gemini-3.5-flash-lite:generateContent",{**body,"new":1},"text")
    assert result["_effective_model"]=="gemini-3.1-flash-lite" and len(session.bodies)==2
