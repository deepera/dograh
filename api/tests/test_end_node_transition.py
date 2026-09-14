"""A call that is ending takes no further transition.

The end node keeps the previous node's functions callable, so the completion
run there can still call an end-call transition and replay its speech over the
farewell. A transition function called after the call has been disposed is
ignored, and asks for no completion.
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from api.services.workflow.pipecat_engine import PipecatEngine


def _engine(*, disposed: bool):
    engine = PipecatEngine.__new__(PipecatEngine)
    engine._call_disposed = disposed
    engine._current_node = SimpleNamespace(is_end=False, name="最終確認")
    engine._run_transition_variable_extraction_in_background = True
    engine._fetch_recording_audio = None
    engine._queued_speech_mute_state = "idle"
    engine._perform_variable_extraction_if_needed = AsyncMock()
    engine.task = SimpleNamespace(queue_frame=AsyncMock())
    engine.end_call_with_reason = AsyncMock()

    async def set_node(node_id, emit_transition_event=True):
        engine._current_node = SimpleNamespace(is_end=True, name=node_id)

    engine.set_node = set_node
    return engine


async def _transition(engine, name):
    func = await engine._create_transition_func(name, "6", transition_speech="失礼いたします。")
    params = SimpleNamespace(arguments={}, result_callback=AsyncMock())
    await func(params)
    params.result_callback.assert_awaited_once()
    call = params.result_callback.await_args
    return call.args[0], call.kwargs["properties"]


@pytest.mark.asyncio
async def test_a_transition_after_the_call_is_ending_is_ignored():
    engine = _engine(disposed=True)
    result, properties = await _transition(engine, "end_call")
    assert result["status"] == "ignored"
    assert properties.run_llm is False
    engine.task.queue_frame.assert_not_awaited()  # no second farewell
    engine._perform_variable_extraction_if_needed.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_transition_before_the_call_ends_is_unchanged():
    engine = _engine(disposed=False)
    result, properties = await _transition(engine, "move_to_farewell")
    assert result == {"status": "done"}
    assert properties.run_llm is None  # the end node's own completion still runs
    engine.task.queue_frame.assert_awaited_once()  # the farewell speech
    await properties.on_context_updated()
    engine.end_call_with_reason.assert_awaited_once()
