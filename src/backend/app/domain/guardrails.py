"""Guardrails of the advisor (DIP-49): when the advisor must refuse, and how an answer is checked.
Pure Python: no database, no web framework, no network, no clock.

A response is either an answer that passed `validate_answer`, or a refusal with one of these
reasons (`REASONS`); nothing the model wrote is shown with a refusal.

| reason                    | when                                                                 |
|---------------------------|----------------------------------------------------------------------|
| off_topic                 | the question is not about admission (`is_admission_topic`)           |
| programme_not_in_catalogue| it names a university or programme the catalogue does not have       |
| no_verified_sources       | no Verified record inside its window answers it                      |
| record_stale              | the matching record exists but is Stale (stated in the refusal)      |
| record_conflict           | the matching record is in Conflict (stated in the refusal)           |
| not_answerable            | the model, given the passages, replied NO_ANSWER                     |
| invalid_citation          | the answer cites no passage or one that was not retrieved, writes    |
|                           | a citation wrongly, or states a number or date without citing        |
| unsupported_figure        | a number or date in a sentence is not in the passage(s) it cites     |
| incomplete_answer         | the answer was cut off                                               |

The checks of an answer are on the text only, so they hold whatever model wrote it.
"""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

NO_VERIFIED_SOURCES = "no_verified_sources"
PROGRAMME_NOT_IN_CATALOGUE = "programme_not_in_catalogue"
OFF_TOPIC = "off_topic"
RECORD_STALE = "record_stale"
RECORD_CONFLICT = "record_conflict"
NOT_ANSWERABLE = "not_answerable"
INVALID_CITATION = "invalid_citation"
UNSUPPORTED_FIGURE = "unsupported_figure"
INCOMPLETE_ANSWER = "incomplete_answer"

REASONS: Tuple[str, ...] = (
    OFF_TOPIC,
    PROGRAMME_NOT_IN_CATALOGUE,
    NO_VERIFIED_SOURCES,
    RECORD_STALE,
    RECORD_CONFLICT,
    NOT_ANSWERABLE,
    INVALID_CITATION,
    UNSUPPORTED_FIGURE,
    INCOMPLETE_ANSWER,
)

NO_ANSWER = "NO_ANSWER"

# --- topic ---------------------------------------------------------------------------------------

_TOPIC = re.compile(
    r"\b(admission|admissions|admit|admitted|apply|applying|applied|application|applications|"
    r"applicant|requirements?|required|requires?|eligib\w*|entry|enrol\w*|intake|semester|"
    r"programmes?|programs?|course|degree|diploma|bachelor'?s?|master'?s?|phd|doctorate|msc|bsc|"
    r"mba|university|universities|college|faculty|campus|study|studying|"
    r"gpa|grades?|cgpa|ielts|toefl|duolingo|pte|language|english|gre|gmat|exam|exams|test|tests|"
    r"deadlines?|due|documents?|transcripts?|certificates?|letters?|recommendations?|cv|"
    r"resume|motivation|statement|interview|scholarships?|tuition|fees?|funding|pathway|"
    r"experience|prerequisites?|accepted|acceptance|rejected|waitlist)\b",
    re.IGNORECASE,
)


def is_admission_topic(question: str) -> bool:
    """True when the question uses the vocabulary of admission. Deliberately broad: it only turns
    away what is plainly something else; whether verified records answer it is decided later."""
    return bool(_TOPIC.search(question))


# --- programmes outside the catalogue -----------------------------------------------------------

_STOP = {
    "a", "an", "the", "this", "that", "these", "those", "my", "your", "our", "their", "his",
    "her", "its", "any", "another", "each", "every", "some", "which", "what", "who", "whose",
    "at", "in", "on", "of", "for", "to", "from", "with", "by", "and", "or", "but", "if",
    "is", "are", "was", "were", "be", "do", "does", "did", "can", "could", "should", "would",
    "will", "i", "me", "we", "you", "need", "needs", "needed", "want", "require", "requires",
    "required", "requirement", "requirements", "apply", "applying", "application", "admission",
    "gpa", "ielts", "toefl", "deadline", "deadlines", "score", "minimum", "when", "how", "much",
    "many", "there", "here", "about", "tell", "please", "also", "then", "than", "not", "no",
    "degree", "programme", "program", "course", "entry", "study", "studying",
}  # fmt: skip
_GENERIC = {"university", "universities", "institute", "college", "academy", "of", "the", "and"}
_DEGREE = re.compile(
    r"^(msc|bsc|ma|ba|mba|meng|beng|mphil|phd|m\.sc\.?|b\.sc\.?|master|masters|master's|"
    r"bachelor|bachelors|bachelor's|doctorate)$"
)
_LEVEL = {
    "msc": "master", "ma": "master", "mba": "master", "meng": "master", "mphil": "master",
    "m.sc": "master", "master": "master", "masters": "master", "master's": "master",
    "bsc": "bachelor", "ba": "bachelor", "beng": "bachelor", "b.sc": "bachelor",
    "bachelor": "bachelor", "bachelors": "bachelor", "bachelor's": "bachelor",
    "phd": "phd", "doctorate": "phd",
}  # fmt: skip
_INSTITUTION = {"university", "institute", "college", "academy"}
_TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9'.&-]*")


def _tokens(text: str) -> List[str]:
    return [t.strip(".'").lower() for t in _TOKEN.findall(text) if t.strip(".'")]


def named_entities(question: str) -> List[Tuple[str, str, Optional[str]]]:
    """('university' | 'programme', name, level) for each university and degree programme the
    question names (`level` is master, bachelor or phd for a programme, else None):
    "Oxford University", "University of Oxford", "MSc Robotics", "Master's in Data Science".
    Generic mentions ("my university", "the programme") are not names."""
    words = _tokens(question)
    found: List[Tuple[str, str, Optional[str]]] = []
    for i, word in enumerate(words):
        if word in _INSTITUTION:
            before: List[str] = []
            j = i - 1
            while j >= 0 and len(before) < 3 and words[j] not in _STOP:
                before.insert(0, words[j])
                j -= 1
            after: List[str] = []
            if i + 1 < len(words) and words[i + 1] == "of":
                k = i + 2
                while k < len(words) and len(after) < 3 and words[k] not in _STOP:
                    after.append(words[k])
                    k += 1
            name = before if before and not after else after or before
            if name:
                found.append(("university", " ".join(name + [word]), None))
        elif _DEGREE.match(word):
            k = i + 1
            if k < len(words) and words[k] in ("of", "in"):
                k += 1
            field: List[str] = []
            while k < len(words) and len(field) < 4 and words[k] not in _STOP:
                if _DEGREE.match(words[k]) or words[k] in _INSTITUTION:
                    break
                field.append(words[k])
                k += 1
            if field:
                found.append(("programme", " ".join(field), _LEVEL.get(word.rstrip("."))))
    return found


def _content(name: str) -> Set[str]:
    return {t for t in _tokens(name) if t not in _GENERIC}


def outside_catalogue(
    question: str, programmes: Iterable[Tuple[str, str, str, str, str]]
) -> List[str]:
    """The university and programme names in the question that the catalogue does not have.

    `programmes` are (programme name, slug, field, university name, level). A university is known
    when all its content words (without "university", "of", ...) are in one catalogue
    university's name. A programme is known when all its content words are in one programme's
    name, slug and field, and, if the question gives a degree (MSc, Bachelor's, ...), that
    programme has the same level."""
    rows = list(programmes)
    universities = [_content(row[3]) for row in rows]
    programme_words = [_content(" ".join((n, s.replace("-", " "), f))) for n, s, f, _, _ in rows]
    unknown = []
    for kind, name, level in named_entities(question):
        words = _content(name)
        if not words:
            continue
        if kind == "university":
            known = any(words <= have for have in universities)
        else:
            known = any(
                words <= have and (level is None or level == row[4])
                for have, row in zip(programme_words, rows)
            )
        if not known:
            unknown.append(name)
    return unknown


# --- the status of the data -----------------------------------------------------------------------


@dataclass(frozen=True)
class Notice:
    """A record of the programme that cannot be used, and why: Stale or Conflict."""

    kind: str  # requirement or deadline
    record_kind: str
    label: str
    status: str  # stale or conflict
    verified_at: Optional[date]
    valid_until: Optional[date]
    conflict_note: Optional[str]
    source_url: str
    source_title: str


def _day(value: date) -> str:
    return "%d %s" % (value.day, value.strftime("%B %Y"))


def refusal_reason_for(notices: Sequence[Notice]) -> str:
    """Conflict is stated before Stale; with neither, there is simply nothing verified."""
    statuses = {n.status for n in notices}
    if "conflict" in statuses:
        return RECORD_CONFLICT
    return RECORD_STALE if "stale" in statuses else NO_VERIFIED_SOURCES


def describe_notice(notice: Notice) -> str:
    """One sentence that states the status of the record and what is known about it."""
    if notice.status == "conflict":
        note = (notice.conflict_note or "").strip().rstrip(".")
        return "%s is in Conflict: two sources disagree%s." % (
            notice.label,
            " (%s)" % note if note else "",
        )
    parts = []
    if notice.verified_at:
        parts.append("last verified on %s" % _day(notice.verified_at))
    if notice.valid_until:
        parts.append("valid until %s" % _day(notice.valid_until))
    return "%s is Stale%s: it was not verified again in time." % (
        notice.label,
        " (%s)" % ", ".join(parts) if parts else "",
    )


_REFUSALS = {
    OFF_TOPIC: "I can only answer questions about admission to the programmes in the Pathly "
    "catalogue: requirements, deadlines and documents.",
    PROGRAMME_NOT_IN_CATALOGUE: "I can only answer about programmes in the Pathly catalogue, "
    "and %(names)s is not in it.",
    NO_VERIFIED_SOURCES: "I can't answer this from verified records: none of the programme "
    "data I hold on it is verified for this question today.",
    RECORD_STALE: "I can't answer this: the record that would answer it is Stale, so I do "
    "not treat it as a fact.",
    RECORD_CONFLICT: "I can't answer this: the record that would answer it is in Conflict, "
    "so I do not treat it as a fact.",
    NOT_ANSWERABLE: "The verified records I found do not answer this question.",
    INVALID_CITATION: "I could not produce an answer that is backed by the verified records.",
    UNSUPPORTED_FIGURE: "I could not produce an answer whose numbers and dates match the "
    "verified records.",
    INCOMPLETE_ANSWER: "I could not produce a complete answer. Please try again.",
}


def refusal_text(
    reason: str,
    official_url: Optional[str] = None,
    notices: Sequence[Notice] = (),
    names: Sequence[str] = (),
) -> str:
    """The fixed text of a refusal. For Stale and Conflict it states each record's status."""
    text = _REFUSALS[reason]
    if reason == PROGRAMME_NOT_IN_CATALOGUE:
        text = text % {"names": " and ".join(n.title() for n in names) or "that programme"}
    if reason in (RECORD_STALE, RECORD_CONFLICT):
        wanted = "conflict" if reason == RECORD_CONFLICT else "stale"
        text += " " + " ".join(describe_notice(n) for n in notices if n.status == wanted)
    if reason in (OFF_TOPIC, PROGRAMME_NOT_IN_CATALOGUE):
        return text
    where = (
        "Please check the official page: %s" % official_url
        if official_url
        else "Please check the official page of the programme."
    )
    return "%s %s" % (text, where)


# --- checking an answer ---------------------------------------------------------------------------

_CITATION = re.compile(r"\[C(\d+)\]")
_ANY_BRACKET = re.compile(r"\[[^\[\]]*C\d*[^\[\]]*\]")
_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")

_MONTHS = {
    m: i + 1
    for i, names in enumerate(
        [
            ("january", "jan"),
            ("february", "feb"),
            ("march", "mar"),
            ("april", "apr"),
            ("may",),
            ("june", "jun"),
            ("july", "jul"),
            ("august", "aug"),
            ("september", "sept", "sep"),
            ("october", "oct"),
            ("november", "nov"),
            ("december", "dec"),
        ]
    )  # fmt: skip
    for m in names
}
_MONTH = "(?P<mo>%s)" % "|".join(sorted(_MONTHS, key=len, reverse=True))
_ORD = r"(?:st|nd|rd|th)?"
# Partial dates are (year, month, day) with None for what the text does not say.
_DATE_PATTERNS: Tuple[Tuple["re.Pattern[str]", str], ...] = (
    (re.compile(r"\b(?P<y>\d{4})-(?P<m>\d{2})-(?P<d>\d{2})\b"), "iso"),
    (re.compile(r"\b(?P<d>\d{1,2})%s\s+(?:of\s+)?%s\.?,?\s+(?P<y>\d{4})\b" % (_ORD, _MONTH),
                re.I), "dmy"),
    (re.compile(r"\b%s\.?\s+(?P<d>\d{1,2})%s,?\s+(?P<y>\d{4})\b" % (_MONTH, _ORD), re.I), "mdy"),
    (re.compile(r"\b(?P<d>\d{1,2})%s\s+(?:of\s+)?%s\b" % (_ORD, _MONTH), re.I), "dm"),
    (re.compile(r"\b%s\.?\s+(?P<d>\d{1,2})%s\b(?!\s*[.,]?\s*\d)" % (_MONTH, _ORD), re.I), "md"),
    (re.compile(r"\b%s\.?,?\s+(?P<y>\d{4})\b" % _MONTH, re.I), "my"),
)  # fmt: skip
_NUMBER = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)*(?![\w])")

PartialDate = Tuple[Optional[int], Optional[int], Optional[int]]


@dataclass(frozen=True)
class Figures:
    dates: Tuple[PartialDate, ...]
    numbers: Tuple[Decimal, ...]


def _number(token: str) -> Optional[Decimal]:
    if re.fullmatch(r"\d{1,3}(,\d{3})+", token):
        token = token.replace(",", "")
    else:
        token = token.replace(",", ".")
    try:
        return Decimal(token).normalize()
    except InvalidOperation:
        return None


def figures(text: str) -> Figures:
    """Every date and number a text states. Dates are read in the forms 2027-02-01,
    1 February 2027, February 1, 2027, 1 February and February 2027; they are removed before
    numbers are read, so "2027" in a date is not also a number."""
    text = _CITATION.sub(" ", text)
    dates: List[PartialDate] = []
    for pattern, shape in _DATE_PATTERNS:

        def take(match: "re.Match[str]") -> str:
            groups = match.groupdict()
            month = (
                int(groups["m"])
                if shape == "iso"
                else _MONTHS.get((groups.get("mo") or "").lower())
            )
            year = int(groups["y"]) if groups.get("y") else None
            day = int(groups["d"]) if groups.get("d") else None
            dates.append((year, month, day))
            return " "

        text = pattern.sub(take, text)
    numbers = [n for n in (_number(t) for t in _NUMBER.findall(text)) if n is not None]
    return Figures(tuple(dates), tuple(numbers))


def _date_supported(asked: PartialDate, known: Iterable[PartialDate]) -> bool:
    return any(all(a is None or a == k for a, k in zip(asked, have)) for have in known)


def unsupported_figures(answer_part: str, passage_texts: Iterable[str]) -> List[str]:
    """The numbers and dates in `answer_part` that none of the passages states."""
    stated = [figures(t) for t in passage_texts]
    known_dates = [d for f in stated for d in f.dates]
    known_numbers = {n for f in stated for n in f.numbers}
    known_years = {Decimal(d[0]) for d in known_dates if d[0]}
    wrong: List[str] = []
    asked = figures(answer_part)
    for d in asked.dates:
        if not _date_supported(d, known_dates):
            wrong.append("-".join(str(part) if part else "?" for part in d))
    for n in asked.numbers:
        if n in known_numbers:
            continue
        if n in known_years and 1900 <= n <= 2100:  # a bare year of a date in the passage
            continue
        wrong.append(format(n, "f"))
    return wrong


@dataclass(frozen=True)
class Verdict:
    """The result of `validate_answer`. `ok` answers may be shown; otherwise `reason` is the
    refusal reason and `problems` says what is wrong (for the retry note and the log, never for
    the applicant)."""

    ok: bool
    reason: Optional[str]
    text: str
    cited: Tuple[int, ...]  # chunk ids in order of first citation
    problems: Tuple[str, ...] = ()


def validate_answer(reply: str, passages: Mapping[int, str], truncated: bool = False) -> Verdict:
    """Accept `reply` only if every citation is one of the retrieved `passages` (chunk id -> text),
    and every sentence with a number or a date cites a passage that states it."""
    text = reply.strip()
    if text.strip(" .\n") == NO_ANSWER:
        return Verdict(False, NOT_ANSWERABLE, "", ())
    cited: Dict[int, None] = {}
    citation_problems: List[str] = []
    for match in _CITATION.finditer(text):
        chunk_id = int(match.group(1))
        if chunk_id not in passages:
            citation_problems.append("[C%d] is not one of the passages" % chunk_id)
        cited.setdefault(chunk_id)
    if [m for m in _ANY_BRACKET.findall(text) if not _CITATION.fullmatch(m)]:
        citation_problems.append("a citation is not written as [C<number>]")
    if not cited:
        citation_problems.append("the answer cites no passage")
    figure_problems: List[str] = []
    for sentence in _SENTENCE.split(text):
        ids = [int(i) for i in _CITATION.findall(sentence)]
        stated = figures(sentence)
        if (stated.dates or stated.numbers) and not ids:
            citation_problems.append("a sentence with a number or date has no citation")
            continue
        known = [passages[i] for i in ids if i in passages]
        wrong = unsupported_figures(sentence, known) if known else []
        figure_problems += ["%s is not in the cited passage" % w for w in wrong]
    citation_problems = list(dict.fromkeys(citation_problems))
    figure_problems = list(dict.fromkeys(figure_problems))
    if citation_problems:
        return Verdict(False, INVALID_CITATION, text, tuple(cited), tuple(citation_problems))
    if figure_problems:
        return Verdict(False, UNSUPPORTED_FIGURE, text, tuple(cited), tuple(figure_problems))
    if truncated:
        return Verdict(False, INCOMPLETE_ANSWER, text, tuple(cited), ("the answer was cut off",))
    return Verdict(True, None, text, tuple(cited))
