"""Redaction of personal data from free text before it reaches a language model (DIP-45).

Pure Python. Used by onboarding (the applicant's own words) and the advisor (their question):
nothing that identifies the person is put into a prompt.
"""

import re
from typing import Iterable

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# A run of digits with spaces, dots, dashes or brackets between them.
_DIGITS = re.compile(r"\+?\d[\d\s().\-]*\d")
_DOCUMENT = re.compile(r"\b[A-Za-z]{1,3}\d{6,}\b")
_NAME_INTRO = re.compile(
    r"(?i)\b(my name is|my name's|i am called|i'm called|call me|i am|i'm|"
    r"меня зовут|мое имя|моё имя|менің атым)\s+((?:[^\W\d_][\w'-]*\s*){1,3})"
)
# After these introductions the next word is a name, whatever its case.
_ALWAYS_A_NAME = {
    "my name is",
    "my name's",
    "i am called",
    "i'm called",
    "call me",
    "меня зовут",
    "мое имя",
    "моё имя",
    "менің атым",
}
# After "I am" / "I'm", a capitalised word is taken as a name unless it is one of these.
_NOT_NAMES = {
    "a",
    "an",
    "the",
    "from",
    "in",
    "not",
    "bachelor",
    "master",
    "phd",
    "doctoral",
    "student",
    "graduate",
    "undergraduate",
    "interested",
    "planning",
    "looking",
    "currently",
    "applying",
    "working",
    "studying",
    "going",
    "ready",
}


def _digits(match: "re.Match[str]") -> str:
    text = match.group(0)
    if sum(c.isdigit() for c in text) < 9:
        return text  # a score, a year, a budget: kept
    return "[phone]" if text.startswith("+") else "[id]"


def _name(match: "re.Match[str]") -> str:
    intro, words = match.group(1), match.group(2)
    tokens = words.split()
    always = intro.lower() in _ALWAYS_A_NAME
    taken = 0
    for index, token in enumerate(tokens):
        looks_like_a_name = (
            token[0].isupper() and not token.isupper() and token.lower() not in _NOT_NAMES
        )
        if not (looks_like_a_name or (always and index == 0)):
            break
        taken += 1
    if taken == 0:
        return match.group(0)
    trailing = words[len(words.rstrip()) :]
    return " ".join([intro, "[name]", *tokens[taken:]]) + trailing


def redact(text: str, known: Iterable[str] = ()) -> str:
    """The text without e-mails, phone and identity numbers, document numbers and introduced
    names. `known` are exact strings to remove as well (the account's e-mail and its local part)."""
    for value in sorted({k for k in known if k and len(k) >= 3}, key=len, reverse=True):
        marker = "[email]" if "@" in value else "[name]"
        text = re.sub(r"(?i)(?<![\w.])%s(?![\w])" % re.escape(value), marker, text)
    text = _EMAIL.sub("[email]", text)
    text = _DOCUMENT.sub("[id]", text)
    text = _DIGITS.sub(_digits, text)
    text = _NAME_INTRO.sub(_name, text)
    return re.sub(r"[ \t]{2,}", " ", text).strip()
