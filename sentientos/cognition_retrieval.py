"""Shared lexical normalization for bounded cognition context selection."""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timezone
from fractions import Fraction
from typing import Any, Callable, Iterable, Mapping

from .objective_task_family_registry import (
    is_registered_fixed_affine_transfer_family,
)


COMPACT_CHAT_SELECTION = "sentientos.ordinary_chat_developmental_history_selection:v4"
COGNITION_SEMANTIC_QUERY_VIEW_CHARS = 800
COGNITION_SEMANTIC_QUERY_VIEW_OVERLAP_CHARS = 200
QUERY_RETRIEVAL_BASES = frozenset((
    "query_ranked", "query_grouped", "recency_fill"))
TASK_FAMILY_RETRIEVAL_BASES = frozenset((
    "task_family_ranked", "task_family_contrast_reserved",
    "task_family_anchor_reserved", "task_family_recency_fill"))
EXPLICIT_RECORD_ALLOWLIST_BASIS = "record_allowlisted"
ALLOWLISTED_RETRIEVAL_BASIS_PREFIX = "allowlisted_"
VALID_RETRIEVAL_BASES = frozenset(
    QUERY_RETRIEVAL_BASES | TASK_FAMILY_RETRIEVAL_BASES
    | frozenset((EXPLICIT_RECORD_ALLOWLIST_BASIS,
        ALLOWLISTED_RETRIEVAL_BASIS_PREFIX + EXPLICIT_RECORD_ALLOWLIST_BASIS))
    | frozenset(ALLOWLISTED_RETRIEVAL_BASIS_PREFIX + basis
        for basis in QUERY_RETRIEVAL_BASES | TASK_FAMILY_RETRIEVAL_BASES))
COGNITION_POSITIVE_DECISION_TERMS = frozenset((
    "accept", "agree", "allow", "approve", "authorize", "confirm",
    "consent", "decide", "permit", "support"))
COGNITION_NEGATIVE_DECISION_TERMS = frozenset((
    "decline", "deny", "disagree", "disapprove", "oppose", "reject",
    "refuse", "veto", "withhold"))
COGNITION_DECISION_TERMS = (
    COGNITION_POSITIVE_DECISION_TERMS | COGNITION_NEGATIVE_DECISION_TERMS)


def ordinary_chat_history_partition(selection: Mapping[str, Any]) -> tuple[list, list]:
    """Reconstruct ordered available and omitted refs from an ordinary chat selection."""
    if selection.get("schema_version") != COMPACT_CHAT_SELECTION:
        available, omitted = selection.get("available_records"), selection.get("omitted_records")
        if not isinstance(available, list) or not isinstance(omitted, list):
            raise ValueError("ordinary_chat_history_selection_invalid")
        return available, omitted
    hashes = selection.get("omitted_record_sha256")
    selected = selection.get("selected_records")
    if (not isinstance(selected, list) or not isinstance(hashes, list)
            or not selected or len(selected) + len(hashes) > 16
            or any(not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
                   for value in hashes)):
        raise ValueError("ordinary_chat_history_selection_invalid")
    omitted = [{"record_id": "devrec-" + value[:24], "record_digest": "sha256:" + value}
               for value in hashes]
    return selected + omitted, omitted


def render_ordinary_chat_integer_examples(task_family_id: str,
        examples: Any) -> str | None:
    """Render validated scored integer rows without replacing their structured source."""
    if (not is_registered_fixed_affine_transfer_family(task_family_id)
            or not isinstance(examples, (list, tuple)) or not examples):
        return None
    rendered = []
    for row in examples:
        if not isinstance(row, Mapping):
            return None
        probe_input = row.get("probe_input")
        observed_answer = row.get("observed_answer")
        evaluator_correct = row.get("evaluator_correct")
        abstained = row.get("abstained")
        if (type(probe_input) is not int or type(abstained) is not bool
                or (abstained and (observed_answer is not None
                    or evaluator_correct is not None))
                or (not abstained and type(evaluator_correct) is not bool)
                or (not abstained and type(observed_answer) is not int)):
            return None
        answer = "no answer" if abstained else str(observed_answer)
        outcome = "abstained" if abstained else (
            "correct" if evaluator_correct else "incorrect")
        rendered.append(f"{probe_input} -> {answer} ({outcome})")
    return "; ".join(rendered)


def derive_ordinary_chat_integer_affine_hypothesis(task_family_id: str,
        examples: Any) -> dict[str, Any] | None:
    """Fit a tentative integer-affine relation from complete, correct scored rows.

    This derives only a candidate within a declared hypothesis class. It does
    not establish correctness outside the observed support examples.
    """
    if (not is_registered_fixed_affine_transfer_family(task_family_id)
            or not isinstance(examples, (list, tuple)) or len(examples) < 3):
        return None
    support = []
    for row in examples:
        if (not isinstance(row, Mapping)
                or type(row.get("probe_input")) is not int
                or type(row.get("observed_answer")) is not int
                or row.get("evaluator_correct") is not True
                or row.get("abstained") is not False):
            return None
        support.append({"probe_input": row["probe_input"],
            "observed_answer": row["observed_answer"]})
    inputs = [row["probe_input"] for row in support]
    if len(set(inputs)) < 3 or len(set((row["probe_input"], row["observed_answer"])
            for row in support)) != len(support):
        return None
    first = support[0]
    second = next((row for row in support[1:]
        if row["probe_input"] != first["probe_input"]), None)
    if second is None:
        return None
    slope = Fraction(second["observed_answer"] - first["observed_answer"],
        second["probe_input"] - first["probe_input"])
    intercept = Fraction(first["observed_answer"]) - slope * first["probe_input"]
    if (slope.denominator != 1 or intercept.denominator != 1
            or any(slope * row["probe_input"] + intercept != row["observed_answer"]
                for row in support)):
        return None
    return {
        "multiplier": slope.numerator,
        "offset": intercept.numerator,
        "support_input_range": [min(inputs), max(inputs)],
    }


def derive_ordinary_chat_integer_affine_hypothesis_from_correct_rows(
        task_family_id: str, examples: Any) -> dict[str, Any] | None:
    """Fit only evaluator-correct rows while rejecting malformed outcome records.

    Incorrect answers and valid abstentions remain visible in the parent history
    packet but are not treated as observations of the task's input/output rule.
    The returned fit is provisional and is limited to the observed support rows.
    """
    if (not isinstance(examples, (list, tuple)) or len(examples) < 3
            or any(not isinstance(row, Mapping) for row in examples)):
        return None
    correct_rows = []
    for row in examples:
        probe_input = row.get("probe_input")
        observed_answer = row.get("observed_answer")
        evaluator_correct = row.get("evaluator_correct")
        abstained = row.get("abstained")
        if type(probe_input) is not int:
            return None
        if abstained is True:
            if observed_answer is not None or evaluator_correct is not None:
                return None
            continue
        if (abstained is not False or type(probe_input) is not int
                or type(observed_answer) is not int
                or type(evaluator_correct) is not bool):
            return None
        if evaluator_correct:
            correct_rows.append({"probe_input": probe_input,
                "observed_answer": observed_answer,
                "evaluator_correct": True, "abstained": False})
    return derive_ordinary_chat_integer_affine_hypothesis(
        task_family_id, correct_rows)


def derive_ordinary_chat_integer_affine_negative_control(task_family_id: str,
        examples: Any) -> dict[str, Any] | None:
    """Build a same-width false control from eligible scored rows.

    The caller must label this as a protocol-generated control. It is not a
    scored observation and must never be written back as historical evidence.
    """
    hypothesis = derive_ordinary_chat_integer_affine_hypothesis(task_family_id, examples)
    if hypothesis is None:
        return None
    offset = hypothesis["offset"]
    control_offset = next((value for value in (offset + 1, offset - 1)
        if len(str(value)) == len(str(offset))), None)
    if control_offset is None:
        return None
    control = {"multiplier": hypothesis["multiplier"],
        "offset": control_offset,
        "support_input_range": list(hypothesis["support_input_range"])}
    if any(control["multiplier"] * row["probe_input"] + control["offset"]
            == row["observed_answer"] for row in examples):
        return None
    return control


def derive_ordinary_chat_integer_affine_negative_control_from_correct_rows(
        task_family_id: str, examples: Any) -> dict[str, Any] | None:
    """Build a false control from a fit to scored-correct rows only.

    Incorrect answers and abstentions stay in the evidence packet but do not
    define the candidate mapping. The shifted control is rejected if it
    reproduces any observed answer, including an independently scored-wrong
    response.
    """
    if not isinstance(examples, (list, tuple)):
        return None
    hypothesis = derive_ordinary_chat_integer_affine_hypothesis_from_correct_rows(
        task_family_id, examples)
    if hypothesis is None:
        return None
    offset = hypothesis["offset"]
    for control_offset in (offset + 1, offset - 1):
        if len(str(control_offset)) != len(str(offset)):
            continue
        control = {"multiplier": hypothesis["multiplier"],
            "offset": control_offset,
            "support_input_range": list(hypothesis["support_input_range"])}
        if any(isinstance(row, Mapping)
                and type(row.get("probe_input")) is int
                and type(row.get("observed_answer")) is int
                and control["multiplier"] * row["probe_input"]
                    + control["offset"] == row["observed_answer"]
                for row in examples):
            continue
        return control
    return None


_QUERY_NEGATION_WORD_PATTERN = re.compile(
    r"\b(?:never|neither|no|none|nor|not)\b")
_QUERY_NEGATION_CONTRACTION_PATTERN = re.compile(
    r"\b(?:ain|aren|can|couldn|didn|doesn|don|hadn|hasn|haven|isn|mustn|"
    r"shouldn|wasn|weren|won|wouldn)['’]t\b")
_QUERY_CANNOT_PATTERN = re.compile(r"\b(?:cannot|can\s+not)\b")
_INVERTED_NEGATIVE_DECISION_QUESTION_PATTERN = re.compile(
    r"^(?:(?:ain|aren|can|couldn|didn|doesn|don|hadn|hasn|haven|isn|mustn|"
    r"shouldn|wasn|weren|won|wouldn)['’]t\s+(?P<negative_subject>[^\W_]+)\b|"
    r"(?:do|does|did|am|is|are|was|were|have|has|had|can|could|would|"
    r"should|must)\s+(?P<not_subject>[^\W_]+)\s+not\b)")
_QUERY_NEGATION_CONTRACTION_FRAGMENTS = frozenset((
    "ain", "aren", "couldn", "didn", "doesn", "don", "hadn", "hasn",
    "haven", "isn", "mustn", "shouldn", "wasn", "weren", "won", "wouldn"))

_QUERY_STOP_WORDS = frozenset((
    "a", "about", "after", "again", "all", "also", "an", "and", "any", "are",
    "as", "at", "be", "because", "been", "before", "being", "between", "both",
    "but", "by", "can", "cannot", "could", "did", "do", "does", "doing", "down",
    "each",
    "few", "for", "from", "had", "has", "have", "he", "her", "here", "hers",
    "him", "his", "how", "i", "if", "in", "into", "is", "it", "its", "just",
    "learn", "like", "may", "me", "might", "more", "most", "much", "must", "my",
    "never", "neither", "no", "none", "nor", "now", "of", "off", "on",
    "once", "only", "or", "other",
    "our", "ours", "out", "over", "same", "she", "should", "so", "some", "such",
    "than", "that", "the", "their", "theirs", "them", "then", "there", "these",
    "they", "this", "those", "through", "to", "under", "until", "up", "us", "very",
    "was", "we", "were", "what", "when", "where", "whether", "which", "while", "who",
    "whom", "why", "will", "with", "would", "you", "your", "yours"))

_ELLIPTICAL_FOLLOW_UP_CUES = frozenset((
    "again", "else", "next", "same", "there", "then"))
COGNITION_SHORT_ANCHORS = frozenset(("ai", "ar", "ml", "os", "vr"))

_NUMERIC_DATE_LITERAL_PATTERN = re.compile(
    r"(?<![\w.+\u2212-])(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}|"
    r"\d{1,2}[-/]\d{1,2}[-/]\d{4})"
    r"(?=(?:t|[^\w.]|$|\.(?:\s|$)))", re.UNICODE)
_NUMERIC_LITERAL_PATTERN = re.compile(
    r"(?<![\w.+-])[+\-\u2212]?\d+(?:[.,]\d+)*"
    r"(?:(?![\w.])|(?=\.(?:\s|$)))",
    re.UNICODE)
_SLASHED_NUMERIC_VALUE_PATTERN = re.compile(
    r"(?<![\w.+/\-])[+\-\u2212]?\d+(?:[.,]\d+)*"
    r"\s*/\s*[+\-\u2212]?\d+(?:[.,]\d+)*"
    r"(?:(?![\w./])|(?=\.(?:\s|$)))",
    re.UNICODE)
_CLOCK_TIME_PATTERN = re.compile(
    r"(?<![\w.+\-])(?P<hour>\d{1,2}):(?P<minute>\d{2})"
    r"(?::(?P<second>\d{2})(?P<fraction>\.\d+)?)?"
    r"(?:\s*(?P<meridiem>a\.?m\.?|p\.?m\.?))?"
    r"(?:(?![\w.])|(?=\.(?:\s|$)))",
    re.UNICODE)
_ISO_TIMESTAMP_CLOCK_TIME_PATTERN = re.compile(
    r"(?<=\d{4}-\d{2}-\d{2}t)(?P<hour>\d{2}):(?P<minute>\d{2})"
    r"(?::(?P<second>\d{2})(?P<fraction>\.\d+)?)?(?:z|[+-]\d{2}:?\d{2})?"
    r"(?:(?![\w.])|(?=\.(?:\s|$)))",
    re.UNICODE)
_ISO_TIMESTAMP_LITERAL_PATTERN = re.compile(
    r"(?<![\w.+-])(?P<year>\d{4})-(?P<month>\d{2})-(?P<day>\d{2})t"
    r"(?P<hour>\d{2}):(?P<minute>\d{2})"
    r"(?::(?P<second>\d{2})(?P<fraction>\.\d+)?)?"
    r"(?P<zone>z|[+-]\d{2}:?\d{2})?"
    r"(?:(?![\w.])|(?=\.(?:\s|$)))",
    re.UNICODE)


def _normalize_unicode_decimal_digits(value: str) -> str:
    """Normalize Unicode decimal digits inside exact numeric anchors."""
    return "".join(str(unicodedata.decimal(character))
        if unicodedata.category(character) == "Nd" else character
        for character in value)


_COGNITION_MONTH_NUMBERS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2,
    "march": 3, "mar": 3, "april": 4, "apr": 4,
    "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}
_COGNITION_MONTH_PATTERN = "|".join(sorted(
    (re.escape(month) for month in _COGNITION_MONTH_NUMBERS),
    key=len, reverse=True))
_MONTH_FIRST_DATE_PATTERN = re.compile(
    rf"(?<!\w)(?P<month>{_COGNITION_MONTH_PATTERN})\.?\s+"
    r"(?P<day>\d{1,2})(?P<suffix>st|nd|rd|th)?"
    r"(?:,?\s+(?P<year>\d{4}))?(?!\w)",
    re.IGNORECASE | re.UNICODE)
_DAY_FIRST_DATE_PATTERN = re.compile(
    rf"(?<!\w)(?P<day>\d{{1,2}})(?P<suffix>st|nd|rd|th)?\s+"
    rf"(?P<month>{_COGNITION_MONTH_PATTERN})\.?"
    r"(?:,?\s+(?P<year>\d{4}))?(?!\w)",
    re.IGNORECASE | re.UNICODE)

_NONVERB_ING_WORDS = frozenset((
    "anything", "ceiling", "evening", "everything", "morning", "nothing",
    "something"))
_NONINFLECTING_S_FINAL_WORDS = frozenset((
    "alias", "analysis", "athletics", "atlas", "bias", "bus", "canvas",
    "circus", "crisis", "diagnosis", "economics", "focus", "gas",
    "hypothesis", "lens", "linguistics", "mathematics", "news", "oasis",
    "parenthesis", "physics", "politics", "prognosis", "series",
    "species", "status", "synopsis", "synthesis", "thesis"))
_IRREGULAR_IS_PLURALS = {
    "analyses": "analysis",
    "aliases": "alias",
    "atlases": "atlas",
    "biases": "bias",
    "buses": "bus",
    "canvases": "canvas",
    "crises": "crisis",
    "circuses": "circus",
    "diagnoses": "diagnosis",
    "focuses": "focus",
    "gases": "gas",
    "hypotheses": "hypothesis",
    "lenses": "lens",
    "oases": "oasis",
    "parentheses": "parenthesis",
    "premises": "premise",
    "prognoses": "prognosis",
    "statuses": "status",
    "synopses": "synopsis",
    "syntheses": "synthesis",
    "theses": "thesis",
}
_ING_BASES_WITHOUT_FINAL_E = frozenset((
    "bang", "bring", "cling", "fang", "fling", "hang", "ring", "sing",
    "sling", "spring", "sting", "string", "swing", "wring"))
_IRREGULAR_VES_PLURALS = {
    "calves": "calf",
    "dwarves": "dwarf",
    "elves": "elf",
    "halves": "half",
    "hooves": "hoof",
    "knives": "knife",
    "loaves": "loaf",
    "scarves": "scarf",
    "selves": "self",
    "sheaves": "sheaf",
    "shelves": "shelf",
    "thieves": "thief",
    "wharves": "wharf",
    "wives": "wife",
    "wolves": "wolf",
}
_IRREGULAR_IE_PLURALS = {
    "brownies": "brownie",
    "cookies": "cookie",
    "foodies": "foodie",
    "freebies": "freebie",
    "genies": "genie",
    "groupies": "groupie",
    "movies": "movie",
    "newbies": "newbie",
    "oldies": "oldie",
    "rookies": "rookie",
    "selfies": "selfie",
    "zombies": "zombie",
}
_IRREGULAR_DECISION_FORMS = {
    "agreed": "agree",
    "agreeing": "agree",
    "agreement": "agree",
    "agreements": "agree",
    "declined": "decline",
    "declining": "decline",
    "denial": "deny",
    "disapproval": "disapprove",
    "disagreed": "disagree",
    "disagreement": "disagree",
    "disagreeing": "disagree",
    "opposition": "oppose",
    "opposed": "oppose",
    "opposing": "oppose",
    "rejection": "reject",
    "refusal": "refuse",
    "refused": "refuse",
    "refusing": "refuse",
    "vetoes": "veto",
    "withheld": "withhold",
    "withholding": "withhold",
}
_SILENT_E_ING_FORMS = {
    "baking": "bake",
    "becoming": "become",
    "biting": "bite",
    "caring": "care",
    "coming": "come",
    "daring": "dare",
    "diving": "dive",
    "driving": "drive",
    "fading": "fade",
    "faking": "fake",
    "filing": "file",
    "giving": "give",
    "hating": "hate",
    "having": "have",
    "hiding": "hide",
    "hoping": "hope",
    "liking": "like",
    "living": "live",
    "loving": "love",
    "making": "make",
    "moving": "move",
    "naming": "name",
    "placing": "place",
    "pricing": "price",
    "racing": "race",
    "riding": "ride",
    "saving": "save",
    "sharing": "share",
    "smiling": "smile",
    "staring": "stare",
    "taking": "take",
    "tracing": "trace",
    "tuning": "tune",
    "typing": "type",
    "using": "use",
    "valuing": "value",
    "waking": "wake",
    "waving": "wave",
    "wearing": "wear",
    "wiring": "wire",
    "writing": "write",
}
_IE_ING_FORMS = {
    "dying": "die",
    "lying": "lie",
    "tying": "tie",
    "vying": "vie",
}


def normalize_cognition_term(token: str) -> str:
    """Normalize common English inflections without external model dependencies."""
    token = unicodedata.normalize("NFC", token.casefold())
    if token in _QUERY_STOP_WORDS:
        return token
    if token in _NONINFLECTING_S_FINAL_WORDS:
        return token
    if token in _IRREGULAR_DECISION_FORMS:
        return _IRREGULAR_DECISION_FORMS[token]
    if token in _IRREGULAR_IS_PLURALS:
        return _IRREGULAR_IS_PLURALS[token]
    if token in _IRREGULAR_VES_PLURALS:
        return _IRREGULAR_VES_PLURALS[token]
    if token in _IRREGULAR_IE_PLURALS:
        return _IRREGULAR_IE_PLURALS[token]
    if token in _SILENT_E_ING_FORMS:
        return _SILENT_E_ING_FORMS[token]
    if token in _IE_ING_FORMS:
        return _IE_ING_FORMS[token]
    if token in _NONVERB_ING_WORDS:
        return token
    if len(token) > 5 and token.endswith("ying"):
        token = token[:-4] + "y"
    elif len(token) > 5 and token.endswith("ing"):
        token = token[:-3]
        if len(token) > 3 and token[-1] == token[-2]:
            token = token[:-1]
        elif token.endswith("g") and token not in _ING_BASES_WITHOUT_FINAL_E:
            token += "e"
    elif len(token) > 4 and token.endswith("ied"):
        token = token[:-3] + "y"
    elif len(token) > 4 and token.endswith("ed"):
        token = token[:-2]
        if len(token) > 2 and token[-1] == token[-2]:
            token = token[:-1]
        elif token.endswith(("g", "v")):
            token += "e"
    elif len(token) > 4 and token.endswith("ies"):
        token = token[:-3] + "y"
    elif len(token) > 4 and token.endswith(("ches", "shes", "sses", "xes", "zes")):
        token = token[:-2]
    elif len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        token = token[:-1]
    return _IRREGULAR_DECISION_FORMS.get(token, token)


def cognition_tokens(
        text: str, *, retain_short_numeric_tokens: bool = False
        ) -> tuple[str, ...]:
    """Return NFC-normalized Unicode word terms for retrieval selectors.

    Unicode combining marks stay attached to the preceding letter or digit;
    underscores and punctuation continue to delimit machine-authored terms.
    Short tokens containing digits can be retained by callers that need exact
    compact identifiers without changing the general cognition selector.
    """
    normalized_text = unicodedata.normalize("NFC", text.casefold())
    raw_tokens: list[str] = []
    current: list[str] = []
    for character in normalized_text:
        category = unicodedata.category(character)
        if category[0] in {"L", "N"} or (category[0] == "M" and current):
            current.append(character)
            continue
        if current:
            token = "".join(current)
            if (len(token) >= 3 or token in COGNITION_SHORT_ANCHORS
                    or (retain_short_numeric_tokens
                        and any(character.isdigit() for character in token))):
                raw_tokens.append(token)
        current.clear()
    if current:
        token = "".join(current)
        if (len(token) >= 3 or token in COGNITION_SHORT_ANCHORS
                or (retain_short_numeric_tokens
                    and any(character.isdigit() for character in token))):
            raw_tokens.append(token)
    return tuple(normalize_cognition_term(token) for token in raw_tokens)


def cognition_ordinal_suffix_matches(day: int, suffix: str | None) -> bool:
    """Validate an optional English ordinal suffix for a calendar day."""
    if suffix is None:
        return True
    expected = ("th" if 10 <= day % 100 <= 20 else
        {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th"))
    return suffix.casefold() == expected


def cognition_numeric_literals(text: str) -> tuple[str, ...]:
    """Return exact numeric literals and normalized date/time anchors."""
    normalized_text = unicodedata.normalize("NFC", text.casefold()).replace(
        "\u2212", "-")
    values: list[str] = []
    masked_text = list(normalized_text)
    for match in _ISO_TIMESTAMP_LITERAL_PATTERN.finditer(normalized_text):
        literal = match.group().replace("z", "+00:00")
        try:
            parsed = datetime.fromisoformat(literal)
        except ValueError:
            continue
        offset = parsed.utcoffset()
        zone = "local"
        identity = parsed
        if offset is not None:
            identity = parsed.astimezone(timezone.utc)
            offset_minutes = int(offset.total_seconds() // 60)
            sign = "+" if offset_minutes >= 0 else "-"
            zone = (f"{sign}{abs(offset_minutes) // 60:02d}:"
                f"{abs(offset_minutes) % 60:02d}")
        fraction = match.group("fraction")
        normalized_fraction = ("." + fraction[1:].rstrip("0")
            if fraction is not None and fraction[1:].rstrip("0") else "")
        local_wall = (parsed.strftime("%Y-%m-%dT%H:%M:%S").casefold()
            + normalized_fraction)
        identity_wall = (identity.strftime("%Y-%m-%dT%H:%M:%S").casefold()
            + normalized_fraction)
        identity_zone = "+00:00" if offset is not None else "local"
        values.append("timestamp:" + identity_wall + "|" + identity_zone)
        values.append("timestamp-local:" + local_wall + "|" + zone)
    for pattern in (_MONTH_FIRST_DATE_PATTERN, _DAY_FIRST_DATE_PATTERN):
        for match in pattern.finditer(normalized_text):
            month = _COGNITION_MONTH_NUMBERS[match.group("month").rstrip(".")]
            day = int(match.group("day"))
            if not cognition_ordinal_suffix_matches(day, match.group("suffix")):
                continue
            year_text = match.group("year")
            year = int(year_text) if year_text is not None else 2000
            try:
                date(year, month, day)
            except ValueError:
                continue
            values.append(f"date:{year:04d}-{month:02d}-{day:02d}"
                if year_text is not None else f"date:--{month:02d}-{day:02d}")
            masked_text[match.start():match.end()] = [" "] * len(match.group())

    for match in _NUMERIC_DATE_LITERAL_PATTERN.finditer(normalized_text):
        literal = match.group()
        year_first = re.fullmatch(
            r"(?P<year>\d{4})[-/](?P<month>\d{1,2})[-/](?P<day>\d{1,2})",
            literal)
        if year_first is not None:
            year, month, day = (int(year_first.group(name))
                for name in ("year", "month", "day"))
            try:
                date(year, month, day)
            except ValueError:
                continue
            values.append(f"date:{year:04d}-{month:02d}-{day:02d}")
        else:
            parts = re.fullmatch(
                r"(?P<first>\d{1,2})[-/](?P<second>\d{1,2})[-/]"
                r"(?P<year>\d{4})", literal)
            if parts is None:
                continue
            first, second, year = (int(parts.group(name))
                for name in ("first", "second", "year"))
            date_anchors = set()
            for month, day in ((first, second), (second, first)):
                try:
                    date(year, month, day)
                except ValueError:
                    continue
                date_anchors.add(f"date:{year:04d}-{month:02d}-{day:02d}")
            if not date_anchors:
                continue
            if len(date_anchors) == 1:
                values.extend(date_anchors)
            else:
                # A numeric date valid in both month/day orders has no safe
                # locale-independent calendar interpretation. Keep only its
                # exact written form so 1/2/YYYY cannot collide with 2/1/YYYY.
                values.append("date-literal:" +
                    _normalize_unicode_decimal_digits(literal))
        masked_text[match.start():match.end()] = [" "] * len(literal)

    def clock_time_anchors(match: re.Match[str]) -> tuple[str, ...] | None:
        hour, minute = int(match.group("hour")), int(match.group("minute"))
        second_text = match.group("second")
        second = int(second_text) if second_text is not None else None
        fraction = match.groupdict().get("fraction")
        meridiem = match.groupdict().get("meridiem")
        if minute > 59 or (second is not None and second > 59):
            return None
        if meridiem is not None:
            meridiem = meridiem.replace(".", "")
            if not 1 <= hour <= 12:
                return None
            hour = hour % 12 + (12 if meridiem == "pm" else 0)
        elif hour > 23:
            return None
        minute_anchor = f"time:{hour:02d}:{minute:02d}"
        if second is None:
            return (minute_anchor,)
        second_anchor = f"{minute_anchor}:{second:02d}"
        if fraction is None:
            return (minute_anchor, second_anchor)
        normalized_fraction = fraction[1:].rstrip("0")
        if not normalized_fraction:
            return (minute_anchor, second_anchor)
        return (minute_anchor, second_anchor,
            f"{second_anchor}.{normalized_fraction}")

    for match in _ISO_TIMESTAMP_CLOCK_TIME_PATTERN.finditer(normalized_text):
        anchors = clock_time_anchors(match)
        if anchors is not None:
            values.extend(anchors)
            masked_text[match.start():match.end()] = [" "] * len(match.group())
    searchable_text = "".join(masked_text)
    for match in _CLOCK_TIME_PATTERN.finditer(searchable_text):
        anchors = clock_time_anchors(match)
        if anchors is not None:
            values.extend(anchors)
            masked_text[match.start():match.end()] = [" "] * len(match.group())

    searchable_text = "".join(masked_text)
    for match in _SLASHED_NUMERIC_VALUE_PATTERN.finditer(searchable_text):
        value = _normalize_unicode_decimal_digits(
            match.group().replace("\u2212", "-"))
        normalized_value = re.sub(r"\s*/\s*", "/", value)
        normalized_value = re.sub(r"^\+|(?<=/)\+", "", normalized_value)
        values.append("slash:" + normalized_value)
        masked_text[match.start():match.end()] = [" "] * len(match.group())
    searchable_text = "".join(masked_text)
    for match in _NUMERIC_LITERAL_PATTERN.finditer(searchable_text):
        token = _normalize_unicode_decimal_digits(
            match.group().replace("\u2212", "-"))
        values.append("num:" + (token[1:] if token.startswith("+") else token))
    return tuple(values)


def cognition_negation_terms(text: str) -> frozenset[str]:
    """Add one shared polarity marker for explicit negation variants."""
    normalized = unicodedata.normalize("NFC", text.casefold())
    cues = set(_QUERY_NEGATION_WORD_PATTERN.findall(normalized))
    if (cues
            or _QUERY_NEGATION_CONTRACTION_PATTERN.search(normalized)
            or _QUERY_CANNOT_PATTERN.search(normalized)):
        # Retain the legacy `no` marker while giving every form one shared cue.
        terms = {"not"}
        if "no" in cues:
            terms.add("no")
        return frozenset(terms)
    return frozenset()


def cognition_decision_polarity(text: str,
        decision_terms: set[str] | frozenset[str], *,
        negative_decision_terms: set[str] | frozenset[str] =
            COGNITION_NEGATIVE_DECISION_TERMS) -> bool | None:
    """Return negative/positive decision outcome, or None when ambiguous.

    Retrieval questions and history often contain several clauses. A negation
    elsewhere in the sentence must not reverse an approval/decision predicate.
    Explicitly negative verbs such as "reject" map to the same outcome as
    "not approve". Local negation reverses either outcome. Uncertainty near the
    predicate and mixed predicate polarity remain neutral.
    """
    if (not isinstance(text, str)
            or not isinstance(decision_terms, (set, frozenset))
            or not isinstance(negative_decision_terms, (set, frozenset))):
        return None
    raw_tokens = re.findall(r"[^\W_]+(?:['’][^\W_]+)?|[,.;!?]", text.casefold())
    normalized_tokens = [normalize_cognition_term(token) for token in raw_tokens]
    # Inverted negative questions ask about a decision; they do not assert its
    # negative outcome ("Didn't I approve?", "Do I not approve?").
    all_decision_terms = set(decision_terms) | set(negative_decision_terms)
    predicates = {index for index, token in enumerate(normalized_tokens)
        if token in all_decision_terms}
    if not predicates:
        return None
    inverted_negative_question = _INVERTED_NEGATIVE_DECISION_QUESTION_PATTERN.match(
        text.strip().casefold())
    if inverted_negative_question is not None:
        subject = (inverted_negative_question.group("negative_subject")
            or inverted_negative_question.group("not_subject"))
        # The word after a contracted auxiliary is not always a subject:
        # "Didn't approve" puts the decision predicate in that position and
        # must retain its negative polarity. Actual subject-before-predicate
        # questions such as "Didn't I approve?" remain neutral.
        if normalize_cognition_term(subject) not in all_decision_terms:
            return None

    negation_tokens = {"no", "nor", "not", "never", "neither", "cannot"}
    cue_positions = {index for index, token in enumerate(raw_tokens)
        if token in negation_tokens
        or re.search(r"n['’]t$", token) is not None}
    # "Not only/just/merely X" is additive emphasis, not a denial of X.
    cue_positions = {index for index in cue_positions
        if not (raw_tokens[index] == "not"
            and index + 1 < len(raw_tokens)
            and raw_tokens[index + 1] in {"only", "just", "merely"})}
    uncertainty_tokens = {"certain", "clear", "confident", "known", "maybe",
        "necessarily", "obvious", "perhaps", "possibly", "probably", "sure",
        "uncertain", "unclear", "unknown", "unsure"}
    for predicate_index in predicates:
        nearby = range(max(0, predicate_index - 4),
            min(len(raw_tokens), predicate_index + 5))
        if any(normalized_tokens[index] in uncertainty_tokens
                for index in nearby):
            return None
    boundaries = {"but", "however", "although", "though", "whereas", "yet"}
    predicate_outcomes: set[bool] = set()
    for predicate_index in predicates:
        lower = max(0, predicate_index - 3)
        for index in range(lower, predicate_index):
            if raw_tokens[index] in boundaries or raw_tokens[index] in {",", ".", ";", "!", "?"}:
                lower = index + 1
        nearby = cue_positions & set(range(lower, predicate_index))
        if len(nearby) > 1:
            return None
        outcome_is_negative = (
            normalized_tokens[predicate_index] in negative_decision_terms)
        if nearby:
            outcome_is_negative = not outcome_is_negative
        predicate_outcomes.add(outcome_is_negative)

    if len(predicate_outcomes) != 1:
        return None
    return next(iter(predicate_outcomes))


def cognition_query_terms(text: str) -> set[str]:
    """Return normalized topic terms while preserving explicit query negation."""
    terms: set[str] = set()
    for token in cognition_tokens(text):
        if (token in _QUERY_STOP_WORDS
                or token in _QUERY_NEGATION_CONTRACTION_FRAGMENTS):
            continue
        terms.add(token)
    terms.update(cognition_negation_terms(text))
    return terms


def query_anchor_text_view(text: str, query_terms: set[str] | frozenset[str], *,
        term_extractor: Callable[[str], Iterable[str]],
        max_chars: int = COGNITION_SEMANTIC_QUERY_VIEW_CHARS,
        overlap_chars: int = COGNITION_SEMANTIC_QUERY_VIEW_OVERLAP_CHARS) -> str:
    """Select a bounded query excerpt by distinct anchor coverage.

    Long semantic queries otherwise get silently truncated by tokenizers. This
    deterministic view preserves the densest query-anchor window, preferring
    the earliest window on ties; short queries are returned unchanged.
    """
    if (not isinstance(text, str) or not isinstance(query_terms,
            (set, frozenset)) or not callable(term_extractor)
            or type(max_chars) is not int or max_chars <= 0
            or type(overlap_chars) is not int or overlap_chars < 0
            or overlap_chars >= max_chars):
        raise ValueError("cognition_query_text_view_request_invalid")
    if len(text) <= max_chars:
        return text
    stride = max_chars - overlap_chars
    last_start = len(text) - max_chars
    starts = list(range(0, last_start + 1, stride))
    if not starts or starts[-1] != last_start:
        starts.append(last_start)
    best_start = max(starts, key=lambda start: (
        len(query_terms & set(term_extractor(text[start:start + max_chars]))),
        -start))
    return text[best_start:best_start + max_chars]


def is_sparse_or_elliptical_cognition_query(text: str) -> bool:
    """Identify short questions whose topic may depend on the prior user turn."""
    terms = cognition_query_terms(text)
    if len(terms) < 2:
        return True
    return (len(terms) <= 2
        and bool(set(cognition_tokens(text)) & _ELLIPTICAL_FOLLOW_UP_CUES))
