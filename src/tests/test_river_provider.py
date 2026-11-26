from types import SimpleNamespace
import pytest
import httpx
from unittest.mock import AsyncMock
from config import Config
from src.key_manager import ServiceType
from src.chat_engine import ChatEngine
from src.ai.openai_compatible import OpenAICompatibleProvider
from src.ai.router import AIProviderRouter
from src.ai.provider_base import CompletionRequest,CompletionResponse


def test_river_is_fixed_primary_and_preserves_existing_tail(monkeypatch):
    monkeypatch.setattr(Config,'OPENAI_CHATGPT_ENABLED',True)
    monkeypatch.setattr(Config,'OPENAI_CHATGPT_MODE','cli')
    monkeypatch.setattr(Config,'AI_ROTATION_ENABLED',True)
    monkeypatch.setattr(Config,'AI_PROVIDER_ROUTES',{'chat':['openai','evren','nvidia','cloudflare'],'vision':['nvidia']})
    engine=ChatEngine.__new__(ChatEngine)
    engine.key_manager=SimpleNamespace(keys={service:['fixture'] for service in (ServiceType.RIVER,ServiceType.HRMN,ServiceType.EVREN,ServiceType.NVIDIA,ServiceType.CLOUDFLARE)})
    engine.http_client=SimpleNamespace()
    router=engine._build_ai_router()
    for _ in range(3):assert router._ordered_names('chat')==['river','openai','hrmn','evren','nvidia','cloudflare']
    assert router.routes['vision']==['river','nvidia']
    assert router.providers['river'].model=='deepseek-ai/DeepSeek-V4.1-Flash-1017'
    engine._roast_provider_names=lambda:['hrmn','evren','cloudflare','nvidia','openai','river']
    assert engine._selected_chat_provider_names()==['river','hrmn','evren','cloudflare','nvidia','openai']


@pytest.mark.asyncio
@pytest.mark.parametrize('status',[401,429,500])
async def test_river_errors_fall_through_without_repeating(status):
    async def handle(request):return httpx.Response(status,json={'error':'fixture'})
    keys=SimpleNamespace(keys={ServiceType.RIVER:['fixture-key']},get_key=lambda service:'fixture-key',report_success=lambda *a:None,report_error=lambda *a:None)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        river=OpenAICompatibleProvider(service=ServiceType.RIVER,base_url='https://api.river.ai/v1',model=Config.RIVER_CHAT_MODEL,key_manager=keys,http_client=client,retry_attempts=0)
        fallback=SimpleNamespace(name='openai',complete=AsyncMock(return_value=CompletionResponse('yanıt','openai','existing')))
        router=AIProviderRouter([river,fallback],routes={'chat':['river','openai']})
        assert (await router.complete(CompletionRequest([{'role':'user','content':'Merhaba'}]))).provider=='openai'
        fallback.complete.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("effort",[None,"low","high"])
async def test_river_sends_explicit_minimum_reasoning_without_touching_other_providers(effort):
    import json
    payloads=[]
    async def handle(request):
        payloads.append(json.loads(request.content))
        return httpx.Response(200,json={"choices":[{"message":{"content":"merhaba"}}]})
    keys=SimpleNamespace(keys={ServiceType.RIVER:["fixture"]},get_key=lambda service:"fixture",report_success=lambda *a:None,report_error=lambda *a:None)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        river=OpenAICompatibleProvider(service=ServiceType.RIVER,base_url="https://api.river.ai/v1",model=Config.RIVER_CHAT_MODEL,key_manager=keys,http_client=client)
        await river.complete(CompletionRequest([{"role":"user","content":"Merhaba"}],reasoning_effort=effort,thinking_enabled=True))
    assert payloads[0]["reasoning_effort"]=="none"
    assert "thinking" not in payloads[0]
    assert payloads[0]["model"]==Config.RIVER_CHAT_MODEL


@pytest.mark.asyncio
async def test_fast_river_is_not_timed_out_at_one_sixth_of_budget(monkeypatch):
    import asyncio
    river=SimpleNamespace(name="river",prefer_primary_fast_budget=True,fast_timeout_seconds=8,complete=AsyncMock(return_value=CompletionResponse("yanıt","river",Config.RIVER_CHAT_MODEL)))
    backups=[SimpleNamespace(name=name,complete=AsyncMock()) for name in ("openai","hrmn","cloudflare","evren","nvidia")]
    router=AIProviderRouter([river,*backups],routes={"fast":["river",*[p.name for p in backups]]},fast_timeout_seconds=8)
    budgets=[]
    async def measured_wait(call,timeout):
        budgets.append(timeout);return await call
    monkeypatch.setattr(asyncio,"wait_for",measured_wait)
    result=await router.complete(CompletionRequest([{"role":"user","content":"Selam"}],task="fast"))
    assert result.provider=="river" and 5.9<budgets[0]<=6.01
    for provider in backups:provider.complete.assert_not_awaited()


@pytest.mark.asyncio
async def test_roast_legacy_entry_never_hedges_away_from_healthy_river():
    engine=ChatEngine.__new__(ChatEngine)
    engine._selected_chat_provider_names=lambda:["river","hrmn","evren"]
    engine._request_with_failover=AsyncMock(return_value={"provider":"river","message":{"content":"yanıt"}})
    result=await engine._request_roast_hedged([{"role":"user","content":"Yine erteledim"}],max_tokens=160)
    assert result["provider"]=="river"
    engine._request_with_failover.assert_awaited_once()
    assert engine._request_with_failover.call_args.kwargs["provider_names"]==["river","hrmn","evren"]
    assert engine._request_with_failover.call_args.kwargs["reasoning_effort"]=="none"


@pytest.mark.asyncio
async def test_roast_rewrite_uses_river_instead_of_forcing_evren():
    river=SimpleNamespace(name="river",complete=AsyncMock(return_value=CompletionResponse("bahaneler iş başı yapmış sen hâlâ uyuyorsun amk","river",Config.RIVER_CHAT_MODEL)))
    backup=SimpleNamespace(name="evren",complete=AsyncMock())
    engine=ChatEngine.__new__(ChatEngine);engine.ai_router=AIProviderRouter([river,backup],routes={"chat":["river","evren"]})
    result=await engine._repair_roast_reply("Anladım daha sakin konuşayım. Yetişir.","böyle konuşma yine son güne bıraktım","Seçili roast modu")
    assert "amk" in result
    river.complete.assert_awaited_once();backup.complete.assert_not_awaited()

