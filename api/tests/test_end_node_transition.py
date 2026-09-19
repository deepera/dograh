"""A call that is ending takes no further transition.

The end node keeps the previous node's functions callable, so the completion
run there can still call an end-call transition and replay its speech over the
farewell. A transition function called after the call has been disposed is
ignored, and asks for no completion.

The happy path -- a transition before the call ends, with its farewell speech
and the completion that follows -- is not covered here by a stub: on 1.47 it runs
through queue_text_message, set_node with the agent's visit, speech_playback and
agent_can_act, which a bare engine cannot fake honestly. It is covered by a
follow-up round (FR-6) on run_engine_test_pipeline, upstream's own harness.
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from api.services.workflow.pipecat_engine import PipecatEngine
from api.tests.pipecat_test_utils import stub_agent_runtime


def _engine(*, disposed: bool):
    engine = PipecatEngine.__new__(PipecatEngine)
    engine._call_disposed = disposed
    recorder = AsyncMock()
    engine._active_agent = stub_agent_runtime(queue_frame=recorder)   # F-9, F-10
    engine._perform_variable_extraction_if_needed = AsyncMock()
    return engine, recorder


async def _transition(engine, name):
    func = await engine._create_transition_func(name, "6", transition_speech="失礼いたします。")
    params = SimpleNamespace(arguments={}, result_callback=AsyncMock())
    await func(params)
    params.result_callback.assert_awaited_once()
    call = params.result_callback.await_args
    return call.args[0], call.kwargs["properties"]


@pytest.mark.asyncio
async def test_a_transition_after_the_call_is_ending_is_ignored():
    engine, recorder = _engine(disposed=True)
    result, properties = await _transition(engine, "end_call")
    assert result["status"] == "ignored"
    assert properties.run_llm is False
    recorder.assert_not_awaited()  # no second farewell
    engine._perform_variable_extraction_if_needed.assert_not_awaited()
