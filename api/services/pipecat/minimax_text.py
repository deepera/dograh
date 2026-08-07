"""Text helpers for MiniMax TTS configuration.

Deliberately free of pipecat and aiohttp imports: `check_validity` needs the same parsing
the service factory uses, and validation should not pull in the runtime pipeline.
"""

# MiniMax only accepts the ASCII solidus, but a Japanese keyboard produces the full-width
# form, so accept both and normalise.
_SEPARATORS = ("/", "／")

# Values MiniMax accepts, keyed by their lowercase form. The API is case-sensitive
# ("japanese" is rejected with 2013 invalid params) while the configuration field is free
# text, so a known value is corrected rather than sent to fail mid-call.
_LANGUAGE_BOOST_CANONICAL = {
    value.lower(): value
    for value in (
        "Chinese",
        "Chinese,Yue",
        "English",
        "Arabic",
        "Russian",
        "Spanish",
        "French",
        "Portuguese",
        "German",
        "Turkish",
        "Dutch",
        "Ukrainian",
        "Vietnamese",
        "Indonesian",
        "Japanese",
        "Italian",
        "Korean",
        "Thai",
        "Polish",
        "Romanian",
        "Greek",
        "Czech",
        "Finnish",
        "Hindi",
        "auto",
    )
}


def parse_pronunciation_dict(text: str) -> tuple[list[str], list[str]]:
    """Split configured dictionary text into (entries, rejected lines).

    One ``表記/読み`` pair per line. Blank lines are ignored; a line with no separator is
    returned as rejected rather than dropped, because a silently ignored entry is
    indistinguishable from a dictionary that does not work.
    """
    entries: list[str] = []
    rejected: list[str] = []
    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        for separator in _SEPARATORS:
            if separator in line:
                entries.append(line.replace("／", "/"))
                break
        else:
            rejected.append(line)
    return entries, rejected


def normalize_language_boost(value: str) -> str:
    """Return MiniMax's canonical casing for a known value, else the value unchanged.

    Unknown values pass through so a token MiniMax adds later keeps working.
    """
    stripped = (value or "").strip()
    return _LANGUAGE_BOOST_CANONICAL.get(stripped.lower(), stripped)
