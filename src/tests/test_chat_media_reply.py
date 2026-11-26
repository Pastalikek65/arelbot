from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from src.handlers.media_handler import MediaHandler
from src.handlers.message_handler import MessageHandler

@pytest.mark.asyncio
async def test_unaddressed_group_voice_is_passive():
    h = MediaHandler(None, SimpleNamespace(is_blacklisted=lambda *_: False), None, attachment_service=SimpleNamespace(submit=AsyncMock()))
    m = SimpleNamespace(voice=SimpleNamespace(file_id='v'), text=None, caption=None, reply_to_message=SimpleNamespace(from_user=None), reply_text=AsyncMock())
    u = SimpleNamespace(message=m, effective_message=m, effective_chat=SimpleNamespace(id=-1,type='group'), effective_user=SimpleNamespace(id=2))
    await h.handle_voice(u, SimpleNamespace(bot_info=SimpleNamespace(id=99,username='arel')), skip_moderation=True)
    m.reply_text.assert_not_awaited()

@pytest.mark.asyncio
async def test_photo_reply_queues_current_question_and_original_caption():
    h = MediaHandler(None, SimpleNamespace(is_blacklisted=lambda *_: False), None, attachment_service=SimpleNamespace(submit=AsyncMock(return_value=('job',False))))
    status = SimpleNamespace(message_id=4,edit_text=AsyncMock())
    original = SimpleNamespace(photo=[SimpleNamespace(file_id='p',file_unique_id='u',file_size=10)],caption='önceki açıklama')
    m = SimpleNamespace(text='arel bunu açıkla',reply_to_message=original,message_id=5,reply_text=AsyncMock(return_value=status))
    u = SimpleNamespace(message=m,effective_message=m,effective_chat=SimpleNamespace(id=-1,type='group'),effective_user=SimpleNamespace(id=2,full_name='Ada',username=None))
    assert await h.handle_replied_photo(u, SimpleNamespace())
    args=h.attachment_service.submit.await_args.kwargs
    assert 'önceki açıklama' in args['caption'] and 'arel bunu açıkla' in args['caption']
    assert args['reply_to_message_id']==5

def test_reply_context_preserves_both_messages():
    m=SimpleNamespace(reply_to_message=SimpleNamespace(text='ilk mesaj',caption=None))
    result=MessageHandler._with_reply_context(m,'arel ne demiş')
    assert 'ilk mesaj' in result and 'arel ne demiş' in result

@pytest.mark.asyncio
async def test_unrelated_mention_does_not_trigger_media_without_bot_username():
    handler = MediaHandler(None, SimpleNamespace(is_blacklisted=lambda *_: False), None)
    message = SimpleNamespace(text=None, caption='@arkadas merhaba', reply_to_message=None)
    update = SimpleNamespace(effective_message=message, effective_chat=SimpleNamespace(id=-1, type='group'), effective_user=SimpleNamespace(id=2))
    context = SimpleNamespace(bot_info=SimpleNamespace(id=99, username=None))
    assert await handler._should_respond(update, context) is False

@pytest.mark.asyncio
async def test_photo_caption_solve_without_context_bot_info():
    handler = MediaHandler(None, SimpleNamespace(is_blacklisted=lambda *_: False), None, attachment_service=SimpleNamespace(submit=AsyncMock(return_value=('job',False))))
    handler.user_states = {}
    status = SimpleNamespace(message_id=6,edit_text=AsyncMock())
    msg = SimpleNamespace(photo=[SimpleNamespace(file_id='p',file_unique_id='u',file_size=20)], caption='arel bunu çöz', text=None, reply_to_message=None, message_id=8,reply_text=AsyncMock(return_value=status))
    update = SimpleNamespace(message=msg,effective_message=msg,effective_chat=SimpleNamespace(id=-1,type='group'),effective_user=SimpleNamespace(id=2,full_name='Ada',username=None))
    await handler.handle_photo(update, SimpleNamespace(bot=SimpleNamespace(get_me=AsyncMock(return_value=SimpleNamespace(username='arelbot',id=99)))), skip_moderation=True)
    assert handler.attachment_service.submit.await_args.kwargs['caption'] == 'arel bunu çöz'
    assert handler.attachment_service.submit.await_args.kwargs['job_type'] == 'vision'
