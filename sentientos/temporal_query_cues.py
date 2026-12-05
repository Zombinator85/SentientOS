"""Shared temporal wording used by memory and cognition query policies."""
from __future__ import annotations

import re


HISTORICAL_TIME_CUE_SOURCE = (
    r"(?:prior(?: to)?|previous(?:ly)?|earlier|historical|history|past|"
    r"former(?:ly)?|before|back then|at the time|last time|last week|"
    r"last month|last year|last night|last weekend|last "
    r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)|"
    r"(?:the )?day before yesterday|the other day|"
    r"(?:a couple of|a few|several|few|\d+|one|two|three|four|five|six|"
    r"seven|eight|nine|ten|a|an)\s+(?:hours?|days?|weeks?|months?|years?)"
    r"\s+(?:ago|back)|yesterday|used to)"
)
HISTORICAL_TIME_CUE = re.compile(
    rf"\b{HISTORICAL_TIME_CUE_SOURCE}\b", re.IGNORECASE)
_HISTORICAL_QUESTION_INTENT = re.compile(
    r"\b(?:what|how|where|when|who|which|why)\b"
    r"(?:\s+\w+){0,3}\s+\b(?:did|was|were|had)\b",
    re.IGNORECASE)
_PAST_EVENT_QUESTION = re.compile(
    r"\b(?:what|how|where|when|who|which|why)\b"
    r"(?:\s+\w+){0,4}\s+\b(?:happened|occurred|went|came|left|made|"
    r"found|decided|chose|picked|selected|sent|wrote|bought|built|kept|"
    r"lost|met|ran|sold|stood|told|took|won|broke|became|began|saw|"
    r"gave|got|knew|said)\b",
    re.IGNORECASE)
# Require a post-auxiliary subject so change questions such as "What has
# changed?" continue through the comparison grammar before historical intent.
_PERFECT_EVENT_QUESTION = re.compile(
    r"\b(?:what|how|where|when|who|which|why)\b"
    r"(?:\s+\w+){0,3}\s+\b(?:have|has)\b"
    r"(?:"
    r"(?:\s+\w+){1,4}\s+\b(?:been|become|begun|brought|built|"
    r"chosen|come|done|driven|eaten|found|gotten|gone|grown|heard|held|"
    r"kept|known|left|lost|made|met|paid|read|run|said|seen|sent|shown|"
    r"spoken|stood|taken|told|thought|won|written|[a-z]{3,}ed)\b"
    r"|(?:\s+\w+){1,3}\s+\bbeen\s+[a-z]{3,}ing\b)",
    re.IGNORECASE)
_YES_NO_PAST_AUXILIARY_QUESTION = re.compile(
    r"(?:^\s*|[?!.;:,]\s*|\b(?:and|but|so|then|wait|actually)\b[,:]?\s*)"
    r"(?:did(?:n['’]t|\s+not)?|was(?:n['’]t|\s+not)?|"
    r"were(?:n['’]t|\s+not)?|had(?:n['’]t|\s+not)?)\s+"
    r"(?:i|we|you|they|he|she|it|there|this|that|these|those)\b",
    re.IGNORECASE)
_YES_NO_PERFECT_EVENT_QUESTION = re.compile(
    r"(?:^\s*|[?!.;:,]\s*|\b(?:and|but|so|then|wait|actually)\b[,:]?\s*)"
    r"(?:have|has)(?:n['’]t|\s+not)?\s+"
    r"(?:i|we|you|they|he|she|it|there)\b"
    r"(?:\s+\w+){0,3}\s+"
    r"(?:been\s+[a-z]{3,}ing|been|become|begun|brought|built|chosen|"
    r"come|done|driven|eaten|found|gotten|gone|grown|heard|held|kept|"
    r"known|left|lost|made|met|paid|read|run|said|seen|sent|shown|"
    r"spoken|stood|taken|told|thought|won|written|[a-z]{3,}ed)\b",
    re.IGNORECASE)

_PRESENT_CONDITION_CUE_ALTERNATIVES = (
    r"current(?:ly)?|now|today|still|right now|at present")
PRESENT_CONDITION_CUE_SOURCE = (
    rf"(?:{_PRESENT_CONDITION_CUE_ALTERNATIVES})")
PRESENT_CONDITION_CUE = re.compile(
    rf"\b{PRESENT_CONDITION_CUE_SOURCE}\b", re.IGNORECASE)
CURRENT_TIME_CUE_SOURCE = (
    rf"(?:{_PRESENT_CONDITION_CUE_ALTERNATIVES}|latest)")
CURRENT_TIME_CUE = re.compile(rf"\b{CURRENT_TIME_CUE_SOURCE}\b", re.IGNORECASE)

COMPARISON_INTENT = re.compile(
    r"\b(?:compare|compared|comparison|comparisons|contrast|contrasted|"
    r"contrasting|contrasts|difference|differences|differ|differs|different|"
    r"differently|changed|change|evolved|evolution|transition|shifted|shift|"
    r"vs|versus)\b|"
    r"\bbefore\b[\s\S]{0,80}\bafter\b|"
    r"\bafter\b[\s\S]{0,80}\bbefore\b", re.IGNORECASE)

_EXPLICIT_HISTORICAL_COMPARISON_INTENT = re.compile(
    r"\b(?:compare|compared|comparison|comparisons|contrast|contrasted|"
    r"contrasting|contrasts|vs|versus)\b|"
    r"\bbefore\b[\s\S]{0,80}\bafter\b|"
    r"\bafter\b[\s\S]{0,80}\bbefore\b", re.IGNORECASE)
_AMBIGUOUS_DIFFERENCE_INTENT = re.compile(
    r"\b(?:difference|differences|differ|differs|differed|different|"
    r"differently)\b", re.IGNORECASE)
_CHANGE_WORDS = (
    r"change|changes|changed|changing|evolve|evolves|evolved|evolving|evolution|"
    r"transition|transitions|transitioned|transitioning|"
    r"shift|shifts|shifted|shifting")
_PROSPECTIVE_CHANGE_TARGET_WORDS = (
    rf"(?:{_CHANGE_WORDS}|difference|differences|differ|differs|differed|"
    r"different|differently)")
_RETROSPECTIVE_CHANGE_INTENT = re.compile(
    rf"\b(?:changed|evolved|transitioned|shifted)\b|"
    rf"\b(?:did|have|has|was|were|had)\s+"
    rf"(?:i|we|you|they|he|she|it)\b[\s\S]{{0,40}}"
    rf"\b(?:{_CHANGE_WORDS})\b|"
    rf"\b(?:what|how|when|where|which)\b[\s\S]{{0,60}}"
    rf"\b(?:did|has|have|was|were|had)\b[\s\S]{{0,40}}"
    rf"\b(?:change|changes|changing|evolve|evolving|evolution|"
    rf"transition|transitioning|shift|shifting)\b",
    re.IGNORECASE)
_PROSPECTIVE_CHANGE_INTENT = re.compile(
    rf"\b(?:will|would|can|could|should|might|may)\b"
    rf"(?:\s+\w+){{0,4}}\s+\b{_PROSPECTIVE_CHANGE_TARGET_WORDS}\b|"
    rf"\b(?:plan|want|intend|hope|try|need)\s+to\s+"
    rf"\b(?:{_CHANGE_WORDS})\b|"
    rf"\b(?:plan|want|intend|hope|try|need)\b"
    rf"(?:\s+\w+){{0,3}}\s+\b{_PROSPECTIVE_CHANGE_TARGET_WORDS}\b|"
    rf"\b(?:going|about)\s+to\s+\b(?:{_CHANGE_WORDS})\b",
    re.IGNORECASE)
_PRESENT_PROGRESSIVE_CHANGE_QUERY = re.compile(
    r"\b(?:what|how|where|which)\s+(?:is|are|['’]s)\s+"
    r"(?:(?:my|your|our|the|this|that|it|they|we|i)\s+)?"
    r"(?:[\w'-]+\s+){0,3}"
    r"(?:changing|evolving|transitioning|shifting)\b",
    re.IGNORECASE)
_PRESENT_CONDITION_QUESTION_CLAUSE = re.compile(
    r"\b(?:what|how|where|when|who|which)\s+"
    r"(?:is|are|am|do|does|has|have)\s+"
    r"(?:the|my|your|our|its|this|that|i|you|we|they|it|he|she)\b|"
    r"\b(?:is|are|am|do|does|has|have)\s+"
    r"(?:the|my|your|our|its|this|that|i|you|we|they|it|he|she)\b",
    re.IGNORECASE)
_CURRENT_TIME_ADVERB = re.compile(
    r"\b(?:currently|now|today|still|right now|at present)\b",
    re.IGNORECASE)
_CURRENT_HISTORICAL_REFERENCE_PAIR = re.compile(
    r"\b(?:current(?:ly)?|now|today|at present)\b[\s\S]{0,80}"
    r"\b(?:old(?:er)?|previous(?:ly)?|prior|former(?:ly)?|earlier|past)\b|"
    r"\b(?:old(?:er)?|previous(?:ly)?|prior|former(?:ly)?|earlier|past)\b"
    r"[\s\S]{0,80}\b(?:current(?:ly)?|now|today|at present)\b",
    re.IGNORECASE)
_PAST_EVENT_BEFORE_QUERY = re.compile(
    r"(?:\b(?:what|how|where|when|which|who)\b"
    r"(?:(?!\b(?:is|are|do|does|will|can|could|should|may|might|gets?)\b)"
    r"[\s\S]){0,80}|"
    r"\b(?:i|we|you|they|he|she)\b"
    r"(?:(?!\b(?:am|is|are|do|does|will|can|could|should|may|might|gets?)\b)"
    r"[\s\S]){0,80})"
    r"\b(?:happened|occurred|was|were|had|did|said|went|came|left|made|"
    r"found|thought|decided|worked|lived|chose|selected|picked|used|"
    r"preferred|remembered|sent|wrote|read|bought|built|brought|"
    r"kept|lost|met|paid|ran|sold|stood|told|took|won|"
    r"[a-z]{3,}ed)\b[\s\S]{0,80}\bbefore\b",
    re.IGNORECASE)
_PAST_AUXILIARY_BEFORE_QUERY = re.compile(
    r"\b(?:did|was|were|had)\b[\s\S]{0,100}\bbefore\b",
    re.IGNORECASE)


def has_historical_time_cue(text: str) -> bool:
    matches = list(HISTORICAL_TIME_CUE.finditer(text))
    if not matches:
        return False
    # "Before" alone orders events but does not say the query is about the past.
    # Require past-event wording or an explicit before/after comparison.
    if any(match.group(0).casefold() != "before" for match in matches):
        return True
    if (_EXPLICIT_HISTORICAL_COMPARISON_INTENT.search(text) is not None
            or _HISTORICAL_QUESTION_INTENT.search(text) is not None
            or _PAST_EVENT_BEFORE_QUERY.search(text) is not None
            or _PAST_AUXILIARY_BEFORE_QUERY.search(text) is not None):
        return True
    return False


def has_historical_question_intent(text: str) -> bool:
    """Recognize direct questions framed in the past tense."""
    return (_HISTORICAL_QUESTION_INTENT.search(text) is not None
        or _PAST_EVENT_QUESTION.search(text) is not None
        or _YES_NO_PAST_AUXILIARY_QUESTION.search(text) is not None
        or _YES_NO_PERFECT_EVENT_QUESTION.search(text) is not None
        or has_present_perfect_event_question(text))


def has_present_perfect_event_question(text: str) -> bool:
    """Recognize event questions with have/has and a past participle."""
    return _PERFECT_EVENT_QUESTION.search(text) is not None


def has_current_time_cue(text: str) -> bool:
    return CURRENT_TIME_CUE.search(text) is not None


def has_comparison_intent(text: str) -> bool:
    """Recognize explicit comparison wording shared by memory retrieval paths."""
    return COMPARISON_INTENT.search(text) is not None


def has_historical_comparison_intent(text: str) -> bool:
    """Recognize past comparisons without treating proposed changes as history."""
    if _EXPLICIT_HISTORICAL_COMPARISON_INTENT.search(text) is not None:
        return True
    has_change_word = (re.search(rf"\b(?:{_CHANGE_WORDS})\b", text,
        re.IGNORECASE) is not None)
    has_difference_word = _AMBIGUOUS_DIFFERENCE_INTENT.search(text) is not None
    if not has_change_word and not has_difference_word:
        return False
    if _RETROSPECTIVE_CHANGE_INTENT.search(text) is not None:
        return True
    if _PROSPECTIVE_CHANGE_INTENT.search(text) is not None:
        return has_historical_time_cue(text)
    if (_CURRENT_HISTORICAL_REFERENCE_PAIR.search(text) is not None
            and has_change_word):
        return True
    if has_historical_time_cue(text):
        return True
    return has_difference_word


def has_present_progressive_change_query(text: str) -> bool:
    """Recognize current questions that ask about an ongoing change trajectory."""
    return _PRESENT_PROGRESSIVE_CHANGE_QUERY.search(text) is not None


def has_temporal_comparison_intent(text: str) -> bool:
    """Recognize explicit historical comparisons and ongoing change trajectories."""
    has_current_clause = (
        _PRESENT_CONDITION_QUESTION_CLAUSE.search(text) is not None)
    mixed_temporal_query = (_CURRENT_TIME_ADVERB.search(text) is not None
        and has_historical_time_cue(text) and has_current_clause)
    return (has_historical_comparison_intent(text)
        or has_present_progressive_change_query(text)
        or mixed_temporal_query)


def temporal_query_scope(text: str) -> str | None:
    """Return the shared retrieval scope for current, past, and mixed queries."""
    if has_temporal_comparison_intent(text):
        return "comparison"
    if (has_historical_time_cue(text)
            or has_historical_question_intent(text)):
        return "historical"
    if has_current_time_cue(text):
        return "current"
    return None
