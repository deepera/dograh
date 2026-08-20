"""Live check for Round 0007 — workflow 13's own configuration, a multi-sentence turn.

Runs the real factory-built service against the real API, and runs pipecat's
unpatched class beside it as a control. The control is the point: it shows the
`previous_text` defect is real on this account and this model, and that the
subclass is what fixes it.

A single-sentence test cannot distinguish the two.
"""

import asyncio
import json
import sys

import aiohttp
from loguru import logger

from api.schemas.ai_model_configuration import (
    OrganizationAIModelConfigurationV2,
    compile_ai_model_configuration_v2,
)
from api.services.pipecat.audio_config import AudioConfig
from api.services.pipecat.service_factory import create_tts_service

from pipecat.frames.frames import ErrorFrame, TextFrame, TTSAudioRawFrame, TTSTextFrame
from pipecat.services.elevenlabs.tts import ElevenLabsHttpTTSService
from pipecat.tests.utils import run_test

MODEL = "eleven_v3_conversational"
# Four sentences: the defect only appears from the second one onward.
LINE = (
    "はい、大嶌屋でございます。"
    "本日のご注文をお伺いします。"
    "いちごを三箱でよろしいでしょうか。"
    "ありがとうございます。"
)


def _config():
    override = json.load(open("/work/wf13.json"))["model_configuration_v2_override"]
    effective = compile_ai_model_configuration_v2(
        OrganizationAIModelConfigurationV2.model_validate(override)
    )
    effective.tts.model = MODEL  # the stored value carries the typo
    return effective


async def _report(label: str, service) -> None:
    received, upstream = await run_test(
        service, frames_to_send=[TextFrame(LINE)], expected_down_frames=None
    )
    audio = [f for f in received if isinstance(f, TTSAudioRawFrame)]
    texts = [f for f in received if isinstance(f, TTSTextFrame)]
    errors = [f for f in list(received) + list(upstream) if isinstance(f, ErrorFrame)]
    total = sum(len(f.audio) for f in audio)
    print(
        f"  {label:<34} audio={total / 16000:.2f}s  frames={len(audio):<3} "
        f"text_frames={len(texts):<3} errors={len(errors)}"
    )
    if texts:
        print(f"      spoken text: {''.join(f.text for f in texts)[:70]}")
    for e in errors[:2]:
        print(f"      ERROR {str(e.error)[:150]}")


async def main() -> None:
    cfg = _config()
    audio_cfg = AudioConfig(transport_in_sample_rate=8000, transport_out_sample_rate=8000)

    service = create_tts_service(cfg, audio_cfg)
    print(f"  factory built: {type(service).__name__}")
    await _report("ours (v3, multi-sentence)", service)

    # Control: pipecat's class unmodified, same key, same model.
    async with aiohttp.ClientSession() as session:
        control = ElevenLabsHttpTTSService(
            api_key=cfg.tts.api_key,
            aiohttp_session=session,
            settings=ElevenLabsHttpTTSService.Settings(
                voice=cfg.tts.voice, model=MODEL, stability=1.0
            ),
            sample_rate=16000,
        )
        await _report("control: pipecat unpatched", control)

    # And the model that already worked, to show it is untouched.
    cfg.tts.model = "eleven_flash_v2_5"
    await _report("flash (websocket path)", create_tts_service(cfg, audio_cfg))


if __name__ == "__main__":
    logger.remove()
    logger.add(sys.stderr, level="ERROR")
    asyncio.run(main())
