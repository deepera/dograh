"""A quiet caller is prompted a configurable number of times before the call ends.

Upstream asked once and hung up on the second silence. Callers recalling an
address were being cut off, so the count is a workflow setting
(``user_idle_max_prompts``, default 1 as upstream; the taxi agents use 2): the first N idle events append the
"are you still there?" instruction, the next one appends the goodbye and ends
the call.
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pipecat.frames.frames import LLMMessagesAppendFrame

from api.schemas.workflow_configurations import (
    DEFAULT_USER_IDLE_MAX_PROMPTS,
    WorkflowConfigurationDefaults,
)
from api.services.workflow.pipecat_engine_callbacks import UserIdleHandler


def _handler(max_prompts):
    engine = SimpleNamespace(llm=SimpleNamespace(), end_call_with_reason=AsyncMock())
    aggregator = SimpleNamespace(push_frame=AsyncMock())
    return UserIdleHandler(engine, max_prompts=max_prompts), engine, aggregator


def _contents(aggregator):
    return [
        c.args[0].messages[0]["content"].split(".")[1].strip()
        for c in aggregator.push_frame.await_args_list
    ]


@pytest.mark.asyncio
async def test_two_prompts_then_the_third_silence_ends_the_call():
    handler, engine, aggregator = _handler(max_prompts=2)
    await handler.handle_idle(aggregator)
    await handler.handle_idle(aggregator)
    engine.end_call_with_reason.assert_not_awaited()
    await handler.handle_idle(aggregator)
    engine.end_call_with_reason.assert_awaited_once()
    assert _contents(aggregator) == [
        "Politely and briefly ask if they're still there in the language that the user has been speaking so far",
        "Politely and briefly ask if they're still there in the language that the user has been speaking so far",
        "We will be disconnecting the call now",
    ]
    assert all(isinstance(c.args[0], LLMMessagesAppendFrame) for c in aggregator.push_frame.await_args_list)


@pytest.mark.asyncio
async def test_one_prompt_is_upstream_behaviour():
    handler, engine, aggregator = _handler(max_prompts=1)
    await handler.handle_idle(aggregator)
    engine.end_call_with_reason.assert_not_awaited()
    await handler.handle_idle(aggregator)
    engine.end_call_with_reason.assert_awaited_once()


@pytest.mark.asyncio
async def test_activity_resets_the_count():
    handler, engine, aggregator = _handler(max_prompts=2)
    await handler.handle_idle(aggregator)
    await handler.handle_idle(aggregator)
    handler.reset()
    await handler.handle_idle(aggregator)
    engine.end_call_with_reason.assert_not_awaited()


def test_the_setting_defaults_to_one_and_is_bounded():
    assert WorkflowConfigurationDefaults().user_idle_max_prompts == DEFAULT_USER_IDLE_MAX_PROMPTS == 1
    with pytest.raises(Exception):
        WorkflowConfigurationDefaults(user_idle_max_prompts=0)
    with pytest.raises(Exception):
        WorkflowConfigurationDefaults(user_idle_max_prompts=6)
    assert WorkflowConfigurationDefaults(user_idle_max_prompts=None).user_idle_max_prompts == 1
