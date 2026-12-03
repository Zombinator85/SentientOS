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

_PRESENT_CONDITION_CUE_ALTERNATIVES = (
    r"current(?:ly)?|now|today|still|right now|at present")
PRESENT_CONDITION_CUE_SOURCE = (
    rf"(?:{_PRESENT_CONDITION_CUE_ALTERNATIVES})")
PRESENT_CONDITION_CUE = re.compile(
    rf"\b{PRESENT_CONDITION_CUE_SOURCE}\b", re.IGNORECASE)
CURRENT_TIME_CUE_SOURCE = (
    rf"(?:{_PRESENT_CONDITION_CUE_ALTERNATIVES}|latest)")
CURRENT_TIME_CUE = re.compile(rf"\b{CURRENT_TIME_CUE_SOURCE}\b", re.IGNORECASE)


def has_historical_time_cue(text: str) -> bool:
    return HISTORICAL_TIME_CUE.search(text) is not None


def has_current_time_cue(text: str) -> bool:
    return CURRENT_TIME_CUE.search(text) is not None
