"""One object for the two settings that decide how a call ends."""

from dataclasses import dataclass
from typing import Any, Mapping, Optional

from pipecat.frames.frames import OutputAudioRawFrame

from api.schemas.workflow_configurations import (
    DEFAULT_END_CALL_DELAY_SECS,
    DEFAULT_USER_IDLE_MAX_PROMPTS,
)


@dataclass(frozen=True)
class CallEndingPolicy:
    """How long the line stays open after the last words, and how often a quiet
    caller is prompted first.

    The defaults are the *engine's* unset values, not the workflow schema's: an
    engine that nobody configures behaves exactly as it did before this object
    existed (no grace period, one prompt). The schema defaults belong to
    `from_run_configs`, which is the only place a workflow's configuration is read.
    """

    grace_secs: float = 0.0
    max_idle_prompts: int = 1

    @classmethod
    def from_run_configs(cls, run_configs: Mapping[str, Any]) -> "CallEndingPolicy":
        return cls(
            grace_secs=max(
                0.0,
                float(
                    run_configs.get("end_call_delay_secs", DEFAULT_END_CALL_DELAY_SECS)
                    or 0.0
                ),
            ),
            max_idle_prompts=max(
                1,
                int(
                    run_configs.get(
                        "user_idle_max_prompts", DEFAULT_USER_IDLE_MAX_PROMPTS
                    )
                    or 1
                ),
            ),
        )

    def grace_silence_frame(self, audio_config: Any) -> Optional[OutputAudioRawFrame]:
        """The run of silence that keeps the line open, or None when it does not apply."""
        if self.grace_secs <= 0 or audio_config is None:
            return None
        rate = audio_config.pipeline_sample_rate
        return OutputAudioRawFrame(
            audio=bytes(int(rate * 2 * self.grace_secs)),  # PCM-16 mono
            sample_rate=rate,
            num_channels=1,
        )
