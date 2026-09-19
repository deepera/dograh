"""The line stays open for a moment after the agent's last words.

Hanging up the instant the farewell ends reads, to the caller, as being cut off.
``end_call_with_reason`` therefore queues a run of silence ahead of the
``EndFrame`` -- audio rather than a sleep, because a timer started when the end
is decided would run *during* the farewell (the transition speech is still
playing) and add nothing. The transport plays the silence at real-time pace,
so the EndFrame lands that long after the speech ends. Aborts and text chat
(no audio configuration) are unchanged.
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pipecat.frames.frames import CancelFrame, EndFrame, OutputAudioRawFrame

from api.schemas.workflow_configurations import (
    DEFAULT_END_CALL_DELAY_SECS,
    MAX_END_CALL_DELAY_SECS,
    WorkflowConfigurationDefaults,
)
from api.services.workflow.call_ending import CallEndingPolicy
from api.services.workflow.pipecat_engine import PipecatEngine
from api.tests.pipecat_test_utils import stub_agent_runtime


def _bare_engine(delay: float, sample_rate: int | None):
    """An engine object with only what end_call_with_reason touches."""
    engine = PipecatEngine.__new__(PipecatEngine)
    engine._shutdown_task = None                      # F-8: end_call_with_reason reads it first
    engine._call_disposed = False
    engine.speech_playback = SimpleNamespace(cancel_all=lambda *a, **k: None)  # merged line 1273
    engine._mute_pipeline = False
    engine._gathered_context = {}
    engine._disposition_extraction_service = None
    engine._audio_config = (
        SimpleNamespace(pipeline_sample_rate=sample_rate) if sample_rate else None
    )
    engine._call_ending_policy = CallEndingPolicy(grace_secs=delay)
    engine.map_disposition = lambda d: d
    engine.record_call_tags = lambda tags=(): None
    engine.perform_final_variable_extraction = AsyncMock()
    engine.refine_call_disposition = lambda *a, **k: None
    engine.retire_agents = AsyncMock()                # merged line 1355
    engine._active_agent = stub_agent_runtime()       # merged line 1361 reads active_agent.is_child
    queued = []
    engine._call_worker = SimpleNamespace(queue_frame=AsyncMock(side_effect=queued.append))
    return engine, queued


@pytest.mark.asyncio
async def test_silence_of_the_configured_length_precedes_the_end_frame():
    engine, queued = _bare_engine(delay=5.0, sample_rate=16000)
    await engine.end_call_with_reason("end_call")
    assert [type(f) for f in queued] == [OutputAudioRawFrame, EndFrame]
    silence = queued[0]
    assert silence.sample_rate == 16000 and silence.num_channels == 1
    assert len(silence.audio) == 16000 * 2 * 5  # PCM-16 mono, five seconds
    assert silence.audio == bytes(len(silence.audio))


@pytest.mark.asyncio
async def test_zero_delay_hangs_up_at_once():
    engine, queued = _bare_engine(delay=0, sample_rate=16000)
    await engine.end_call_with_reason("end_call")
    assert [type(f) for f in queued] == [EndFrame]


@pytest.mark.asyncio
async def test_an_abort_is_never_delayed():
    engine, queued = _bare_engine(delay=5.0, sample_rate=16000)
    await engine.end_call_with_reason("pipeline_error", abort_immediately=True)
    assert [type(f) for f in queued] == [CancelFrame]


@pytest.mark.asyncio
async def test_no_audio_means_no_silence():
    # Text chat has no audio configuration; a silence frame there would be noise.
    engine, queued = _bare_engine(delay=5.0, sample_rate=None)
    await engine.end_call_with_reason("end_call")
    assert [type(f) for f in queued] == [EndFrame]


def test_the_setting_defaults_to_five_seconds_and_is_bounded():
    assert WorkflowConfigurationDefaults().end_call_delay_secs == DEFAULT_END_CALL_DELAY_SECS == 5.0
    assert WorkflowConfigurationDefaults(end_call_delay_secs=0).end_call_delay_secs == 0
    assert WorkflowConfigurationDefaults(end_call_delay_secs=MAX_END_CALL_DELAY_SECS).end_call_delay_secs == 30
    with pytest.raises(Exception):
        WorkflowConfigurationDefaults(end_call_delay_secs=-1)
    with pytest.raises(Exception):
        WorkflowConfigurationDefaults(end_call_delay_secs=31)
    # Older stored configs carry an explicit null: the default applies.
    assert WorkflowConfigurationDefaults(end_call_delay_secs=None).end_call_delay_secs == 5.0
