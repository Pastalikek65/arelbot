import pytest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from src.orchestrator import Orchestrator

@pytest.mark.asyncio
async def test_owner_status_survives_failed_queue():
    app = Orchestrator.__new__(Orchestrator)
    app.sudo_manager = SimpleNamespace(is_owner=lambda user_id: user_id == 1)
    app._observability_health = AsyncMock(return_value={'status':'healthy','dependencies':{'mongodb':'healthy','redis':'healthy'}})
    app.media_service = SimpleNamespace(get_metrics=AsyncMock(return_value={'queue_depth':3}))
    app.document_service = SimpleNamespace(get_metrics=AsyncMock(side_effect=RuntimeError('offline')))
    app.attachment_service = SimpleNamespace(get_metrics=AsyncMock(return_value={'queue_depth':0}))
    app.image_generation_service = SimpleNamespace(get_metrics=AsyncMock(return_value={'queue_depth':1}))
    msg = SimpleNamespace(reply_text=AsyncMock())
    update = SimpleNamespace(effective_user=SimpleNamespace(id=1), effective_message=msg)
    await app.handle_health_command(update, SimpleNamespace())
    body=msg.reply_text.await_args.args[0]
    assert 'Medya: 3' in body and 'Belge: bilinmiyor' in body
    app.sudo_manager.is_owner=lambda user_id: False
    msg.reply_text.reset_mock()
    await app.handle_health_command(update, SimpleNamespace())
    msg.reply_text.assert_not_awaited()
