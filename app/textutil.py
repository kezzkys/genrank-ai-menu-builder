"""Small Korean text helpers."""
from __future__ import annotations


def has_batchim(word: str) -> bool:
    """True when the last Hangul syllable of ``word`` ends with a final consonant."""
    for ch in reversed(word or ""):
        code = ord(ch)
        if 0xAC00 <= code <= 0xD7A3:
            return (code - 0xAC00) % 28 != 0
        if ch.isalnum():
            return False
    return False


def josa(word: str, with_batchim: str, without_batchim: str) -> str:
    """Pick the right Korean particle for a word: josa('하이볼','을','를') -> '를'."""
    return with_batchim if has_batchim(word) else without_batchim
