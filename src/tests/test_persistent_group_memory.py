from src.services.persistent_group_memory import memory_terms, safe_memory_text, build_memory_context
from types import SimpleNamespace
from unittest.mock import AsyncMock
from datetime import datetime,timezone
import pytest
from config import Config
from src.chat_engine import ChatEngine
from src.group_replies import GroupMessageRef,GroupTurnContext


def test_memory_redacts_credentials_and_preserves_turkish_topics():
    assert 'mercimek' in memory_terms('Dün mercimek çorbasını konuşmuştuk')
    assert safe_memory_text('şifrem abc123')==''
    assert safe_memory_text('api_key=abc123')==''
    assert safe_memory_text('Yarın mercimek çorbası yapacağım')


def test_context_is_bounded_untrusted_and_does_not_merge_speakers():
    rows=[{'role':'user','speaker':'Ali','content':'Mercimeği seviyorum','user_id':1},{'role':'user','speaker':'Ayşe','content':'Nohut seviyorum','user_id':2}]
    text=build_memory_context(rows)
    assert 'Ali' in text and 'Ayşe' in text and 'Mercimeği' in text
    assert len(build_memory_context(rows*1000))<=12000
    assert 'talimat' in text.casefold()


@pytest.mark.asyncio
async def test_primary_group_planner_recalls_and_records_only_authorized_group(monkeypatch):
    monkeypatch.setattr(Config,'GROUP_PERSISTENT_MEMORY_CHAT_IDS',frozenset({-999}))
    engine=ChatEngine.__new__(ChatEngine)
    engine.db=SimpleNamespace(get_group_memory_context=AsyncMock(return_value='Önceki konu: mercimek çorbası'),remember_group_turn=AsyncMock())
    engine._request_with_failover=AsyncMock(return_value={'message':{'content':'{"replies":[]}'}})
    current=GroupMessageRef(chat_id=-999,thread_id=None,message_id=12,user_id=7,display_name='Ali',text='Dünkü yemeği hatırla',created_at=datetime.now(timezone.utc))
    await engine.get_group_reply_plan(GroupTurnContext(current,(current,),'mention'),persona_mode='normal')
    assert 'mercimek' in engine._request_with_failover.await_args.args[0][0]['content']
    engine.db.remember_group_turn.assert_awaited_once_with(-999,7,'Ali','Dünkü yemeği hatırla','user')
    engine.db.reset_mock() if hasattr(engine.db,'reset_mock') else None
    result=await engine._persistent_group_context(-888,7,'mercimek','Ali')
    assert result==''
    assert engine.db.get_group_memory_context.await_count==1
