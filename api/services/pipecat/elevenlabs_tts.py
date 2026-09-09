"""ElevenLabs HTTP TTS wrapper for the v3 model family.

Two departures from Pipecat's ``ElevenLabsHttpTTSService``, both required for
``eleven_v3*`` models, which the realtime TTS WebSocket does not serve at all:

1. It closes the ``aiohttp`` session it was given. Our factory creates a fresh
   session per service instance, so we own its disposal to avoid leaking
   sockets/FDs per call. Same arrangement as ``minimax_tts.py``.

2. It never sends ``previous_text``. The parent sends it on every request after
   the first one *within a turn*, suppressing it only for models listed in
   ``ELEVENLABS_CONTEXT_UNSUPPORTED_MODELS``. When Round 0007 found this, that
   set held only ``"eleven_v3"`` and the conversational variant broke; pipecat
   1.8 added ``"eleven_v3_conversational"``, so upstream now covers both ids we
   ship. The set is still an **exact match**, though, while our routing rule is
   an ``eleven_v3`` prefix -- so any future ``eleven_v3_*`` model would arrive
   here unprotected. This override keeps that gap closed. The API rejects the
   parameter::

       400 validation_error / unsupported_model
       "Providing previous_text or next_text is not yet supported
        with the 'eleven_v3_conversational' model."

   The resulting ErrorFrame is non-fatal, so without this the agent would speak
   the first sentence of each turn and silently truncate the rest.

This class is only ever constructed for ``eleven_v3*`` models -- see
``_is_elevenlabs_v3_model`` in ``service_factory.py``. That invariant is what
makes the unconditional suppression in (2) correct rather than merely safe.

Retire this class if ElevenLabs starts serving v3 on the realtime WebSocket.
The check: a ``multi-stream-input`` handshake with
``model_id=eleven_v3_conversational`` returning 101 instead of 403.
"""

from typing import AsyncGenerator

import aiohttp

from pipecat.frames.frames import Frame
from pipecat.services.elevenlabs.tts import ElevenLabsHttpTTSService


class ElevenLabsOwnedSessionHttpTTSService(ElevenLabsHttpTTSService):
    """ElevenLabs HTTP TTS that owns its aiohttp session and omits previous_text."""

    def __init__(self, *args, aiohttp_session: aiohttp.ClientSession, **kwargs):
        super().__init__(*args, aiohttp_session=aiohttp_session, **kwargs)
        self._owned_session = aiohttp_session

    async def run_tts(
        self, text: str, context_id: str
    ) -> AsyncGenerator[Frame | None, None]:
        """Synthesize ``text``, never carrying context from the previous sentence.

        Delegates to the parent so its tracing and metrics still apply.
        """
        self._previous_text = ""
        async for frame in super().run_tts(text, context_id):
            yield frame

    async def cleanup(self):
        await super().cleanup()
        if not self._owned_session.closed:
            await self._owned_session.close()
