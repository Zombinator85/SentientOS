"""Side-effect-free canonical live-memory storage and explicit retention authority."""
from __future__ import annotations
import hashlib, json, math, os, re, stat
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Any, Callable, Mapping, Sequence
from .cognition_retrieval import (
    COGNITION_SEMANTIC_QUERY_VIEW_CHARS,
    COGNITION_SEMANTIC_QUERY_VIEW_OVERLAP_CHARS,
    COGNITION_SHORT_ANCHORS,
    cognition_numeric_literals,
    cognition_tokens,
    query_anchor_text_view,
)
from .temporal_query_cues import (HISTORICAL_TIME_CUE_SOURCE,
    has_historical_question_intent, temporal_query_scope)
from .windows_handle_custody import (
    WindowsHandleCustodyError, read_explicit_file, read_regular_files,
)
from .strict_json import strict_json_loads
CANDIDATE_TYPE = "explicit_conversation_user_retention"
MAX_RETENTION_RECORD_BYTES = 256 * 1024
MAX_MEMORY_SCAN_ENTRIES = 4096
MAX_MEMORY_RECORDS = 1024
MAX_MEMORY_TOTAL_BYTES = 16 * 1024 * 1024
MAX_MEMORY_CORRECTION_TARGETS = 8
MAX_MEMORY_CORRECTION_RETRIEVAL_ALIASES = 8
MAX_MEMORY_QUERY_CHARS = 4000
MAX_CHAT_CANONICAL_MEMORIES = 4
MAX_SEMANTIC_MEMORY_RECENT_CANDIDATES = 192
MAX_SEMANTIC_MEMORY_LEXICAL_OLDER_CANDIDATES = 32
MAX_SEMANTIC_MEMORY_SAMPLED_OLDER_CANDIDATES = 32
MAX_SEMANTIC_MEMORY_CANDIDATES = (MAX_SEMANTIC_MEMORY_RECENT_CANDIDATES
    + MAX_SEMANTIC_MEMORY_LEXICAL_OLDER_CANDIDATES
    + MAX_SEMANTIC_MEMORY_SAMPLED_OLDER_CANDIDATES)
MAX_SEMANTIC_MEMORY_CORRECTION_ALIAS_CHARS = 1000
MAX_SEMANTIC_MEMORY_TEXT_VIEW_CHARS = COGNITION_SEMANTIC_QUERY_VIEW_CHARS
SEMANTIC_MEMORY_TEXT_VIEW_OVERLAP_CHARS = (
    COGNITION_SEMANTIC_QUERY_VIEW_OVERLAP_CHARS)
CANONICAL_MEMORY_RETRIEVAL_POLICY_ID = (
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar_"
    "standalone_past_event_recall_present_perfect_event_recall_"
    "present_perfect_message_question_filter_"
    "present_perfect_progressive_recall_yes_no_past_auxiliary_question_forms_"
    "preserve_query_punctuation_filter_event_questions_"
    "query_anchored_long_query_and_long_record_semantic_views_query_view_aligned_correction_candidate_anchors_and_token_preflight_complete_numeric_date_time_anchors_ambiguous_date_locale_isolation_time_precision_conflict_filter_timezone_aware_timestamp_anchors_utc_identity_mask_lexical_timestamp_fragments:v56")
LEGACY_CANONICAL_MEMORY_RETRIEVAL_POLICY_IDS = frozenset({
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar_"
    "standalone_past_event_recall_present_perfect_event_recall_"
    "present_perfect_message_question_filter_"
    "present_perfect_progressive_recall_yes_no_past_auxiliary_question_forms_"
    "preserve_query_punctuation_filter_event_questions_"
    "query_anchored_long_query_and_long_record_semantic_views_query_view_aligned_correction_candidate_anchors_and_token_preflight_complete_numeric_date_time_anchors_ambiguous_date_locale_isolation_time_precision_conflict_filter_timezone_aware_timestamp_anchors_utc_identity:v55",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar_"
    "standalone_past_event_recall_present_perfect_event_recall_"
    "present_perfect_message_question_filter_"
    "present_perfect_progressive_recall_yes_no_past_auxiliary_question_forms_"
    "preserve_query_punctuation_filter_event_questions_"
    "query_anchored_long_query_and_long_record_semantic_views_query_view_aligned_correction_candidate_anchors_and_token_preflight_complete_numeric_date_time_anchors_ambiguous_date_locale_isolation_time_precision_conflict_filter_timezone_aware_timestamp_anchors:v54",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar_"
    "standalone_past_event_recall_present_perfect_event_recall_"
    "present_perfect_message_question_filter_"
    "present_perfect_progressive_recall_yes_no_past_auxiliary_question_forms_"
    "preserve_query_punctuation_filter_event_questions_"
    "query_anchored_long_query_and_long_record_semantic_views_query_view_aligned_correction_candidate_anchors_and_token_preflight_complete_numeric_date_time_anchors_ambiguous_date_locale_isolation_time_precision_conflict_filter:v53",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar_"
    "standalone_past_event_recall_present_perfect_event_recall_"
    "present_perfect_message_question_filter_"
    "present_perfect_progressive_recall_yes_no_past_auxiliary_question_forms_"
    "preserve_query_punctuation_filter_event_questions_"
    "query_anchored_long_query_and_long_record_semantic_views_query_view_aligned_correction_candidate_anchors_and_token_preflight_complete_numeric_date_time_anchors_ambiguous_date_locale_isolation:v52",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar_"
    "standalone_past_event_recall_present_perfect_event_recall_"
    "present_perfect_message_question_filter_"
    "present_perfect_progressive_recall_yes_no_past_auxiliary_question_forms_"
    "preserve_query_punctuation_filter_event_questions_"
    "query_anchored_long_query_and_long_record_semantic_views_query_view_aligned_correction_candidate_anchors_and_token_preflight_complete_numeric_date_time_anchors:v51",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar_"
    "standalone_past_event_recall_present_perfect_event_recall_"
    "present_perfect_message_question_filter_"
    "present_perfect_progressive_recall_yes_no_past_auxiliary_question_forms_"
    "preserve_query_punctuation_filter_event_questions_"
    "query_anchored_long_query_and_long_record_semantic_views_query_view_aligned_correction_candidate_anchors_and_token_preflight:v50",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar_"
    "standalone_past_event_recall_present_perfect_event_recall_"
    "present_perfect_message_question_filter_"
    "present_perfect_progressive_recall_yes_no_past_auxiliary_question_forms_"
    "preserve_query_punctuation_filter_event_questions_"
    "query_anchored_long_query_and_long_record_semantic_views_and_token_preflight:v49",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar_"
    "standalone_past_event_recall_present_perfect_event_recall_"
    "present_perfect_message_question_filter_"
    "present_perfect_progressive_recall_yes_no_past_auxiliary_question_forms_"
    "preserve_query_punctuation_filter_event_questions_"
    "query_anchored_long_query_and_long_record_semantic_views:v48",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar_"
    "standalone_past_event_recall_present_perfect_event_recall_"
    "present_perfect_message_question_filter_"
    "present_perfect_progressive_recall_yes_no_past_auxiliary_question_forms_"
    "preserve_query_punctuation_filter_event_questions_"
    "query_anchored_long_record_semantic_view_token_budget:v47",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar_"
    "standalone_past_event_recall_present_perfect_event_recall_"
    "present_perfect_message_question_filter_"
    "present_perfect_progressive_recall_yes_no_past_auxiliary_question_forms_"
    "preserve_query_punctuation_filter_event_questions_"
    "query_anchored_long_record_semantic_view:v46",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar_"
    "standalone_past_event_recall_present_perfect_event_recall_"
    "present_perfect_message_question_filter_"
    "present_perfect_progressive_recall_yes_no_past_auxiliary_question_forms_"
    "preserve_query_punctuation_filter_event_questions:v45",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar_"
    "standalone_past_event_recall_present_perfect_event_recall_"
    "present_perfect_message_question_filter_"
    "present_perfect_progressive_recall_yes_no_past_auxiliary_question_forms_"
    "preserve_query_punctuation:v44",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar_"
    "standalone_past_event_recall_present_perfect_event_recall_"
    "present_perfect_message_question_filter_"
    "present_perfect_progressive_recall_yes_no_past_auxiliary_question_forms:v43",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar_"
    "standalone_past_event_recall_present_perfect_event_recall_"
    "present_perfect_message_question_filter_"
    "present_perfect_progressive_recall_yes_no_past_auxiliary_recall:v42",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar_"
    "standalone_past_event_recall_present_perfect_event_recall_"
    "present_perfect_message_question_filter_"
    "present_perfect_progressive_recall:v41",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar_"
    "standalone_past_event_recall_present_perfect_event_recall_"
    "present_perfect_message_question_filter:v40",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar_"
    "standalone_past_event_recall_present_perfect_event_recall:v39",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar_"
    "standalone_past_event_recall:v38",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_past_event_grammar:v37",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_before_requires_retrospective_cue:v36",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison_prospective_before:v35",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions_"
    "current_old_comparison:v34",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions:v33",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions:v32",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions:v31",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions:v30",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions:v29",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions:v28",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions:v27",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions:v26",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_retrospective_comparison_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions:v25",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_comparison_intent_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "article_optional_message_questions_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions:v24",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_comparison_intent_"
    "irregular_s_anchor_exceptions_stopword_preserving_ie_plural_exceptions_"
    "ves_plural_exceptions:v20",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_comparison_intent_"
    "collective_subject_past_questions_irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions:v21",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_comparison_intent_"
    "collective_subject_past_questions_prior_message_exclusion_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions:v22",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_comparison_intent_"
    "collective_subject_past_questions_prior_message_recall_verb_forms_"
    "irregular_s_anchor_exceptions_"
    "stopword_preserving_ie_plural_exceptions_ves_plural_exceptions:v23",
})
CANONICAL_MEMORY_RETRIEVAL_POLICY_IDS = frozenset({
    "lexical_only:v1",
    "weighted_lexical_semantic_refinement:v1",
    "weighted_lexical_semantic_correction_alias_refinement:v2",
    "weighted_lexical_semantic_correction_alias_refinement:v3",
    "weighted_lexical_semantic_correction_alias_refinement:v4",
    "weighted_lexical_semantic_correction_alias_refinement:v5",
    "weighted_lexical_semantic_correction_alias_refinement:v6",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors:v7",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_nouns:v8",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns:v9",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns:v10",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns:v11",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns:v12",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns:v13",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues:v14",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_comparison_intent:v15",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_comparison_intent:v16",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_comparison_intent_"
    "irregular_s_anchor_exceptions:v17",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_comparison_intent_"
    "irregular_s_anchor_exceptions_stopword_preserving:v18",
    "weighted_lexical_semantic_correction_alias_refinement_short_anchors_"
    "invariant_s_and_is_nouns_relative_past_cues_comparison_intent_"
    "irregular_s_anchor_exceptions_stopword_preserving_ie_plural_exceptions:v19",
    *LEGACY_CANONICAL_MEMORY_RETRIEVAL_POLICY_IDS,
    CANONICAL_MEMORY_RETRIEVAL_POLICY_ID,
})
SEMANTIC_MEMORY_MIN_COSINE_SIMILARITY = 0.25
SEMANTIC_MEMORY_MIN_LEXICAL_COVERAGE = 0.5
_SEMANTIC_MEMORY_POSTURE_DISABLED = "disabled"
_SEMANTIC_MEMORY_POSTURE_LEXICAL_MATCH_PREFERRED = "lexical_match_preferred"
_SEMANTIC_MEMORY_POSTURE_MATCHED = "matched"
_SEMANTIC_MEMORY_POSTURE_NO_CANDIDATES = "no_candidates"
_SEMANTIC_MEMORY_POSTURE_NO_MATCH = "no_match"
_SEMANTIC_MEMORY_POSTURE_NO_MATCH_LEXICAL_FALLBACK = "no_match_lexical_fallback"
_SEMANTIC_MEMORY_POSTURE_UNAVAILABLE = "unavailable"
_SEMANTIC_MEMORY_POSTURE_UNAVAILABLE_LEXICAL_FALLBACK = (
    "unavailable_lexical_fallback")
SEMANTIC_MEMORY_RETRIEVAL_POSTURES = frozenset({
    _SEMANTIC_MEMORY_POSTURE_DISABLED,
    _SEMANTIC_MEMORY_POSTURE_LEXICAL_MATCH_PREFERRED,
    _SEMANTIC_MEMORY_POSTURE_MATCHED,
    _SEMANTIC_MEMORY_POSTURE_NO_CANDIDATES,
    _SEMANTIC_MEMORY_POSTURE_NO_MATCH,
    _SEMANTIC_MEMORY_POSTURE_NO_MATCH_LEXICAL_FALLBACK,
    _SEMANTIC_MEMORY_POSTURE_UNAVAILABLE,
    _SEMANTIC_MEMORY_POSTURE_UNAVAILABLE_LEXICAL_FALLBACK,
})
CANONICAL_MEMORY_CONTEXT_RETRIEVAL_POSTURES = frozenset({
    "complete", "verified_record_limit_reached",
    "directory_missing", "custody_unavailable",
    "safe_directory_read_unsupported", "directory_custody_invalid",
    "directory_entry_bound_exceeded", "memory_record_bound_exceeded",
    "memory_total_byte_bound_exceeded", "partial_malformed_records",
    "partial_record_filename_identity_mismatch", "partial_text_digest_mismatch",
    "partial_invalid_records", "partial_duplicate_identity_conflict",
    "partial_duplicate_records", "partial_source_verification",
    "partial_source_verification_budget",
})
CANONICAL_MEMORY_CONTEXT_SELECTION_POSTURES = frozenset({
    "all_matching_records_selected", "matching_records_omitted",
})
CANONICAL_MEMORY_RECORD_VALIDATION_PASSED = "inspected_candidates_passed"
CANONICAL_MEMORY_RECORD_VALIDATION_REJECTED = "inspected_candidates_rejected"
CANONICAL_MEMORY_RECORD_VALIDATION_DEFERRED = "inspected_candidates_deferred"
CANONICAL_MEMORY_RECORD_VALIDATION_POSTURES = frozenset({
    CANONICAL_MEMORY_RECORD_VALIDATION_PASSED,
    CANONICAL_MEMORY_RECORD_VALIDATION_REJECTED,
    CANONICAL_MEMORY_RECORD_VALIDATION_DEFERRED,
})
CANONICAL_MEMORY_PARTIAL_SOURCE_VERIFICATION = "partial_source_verification"
CANONICAL_MEMORY_PARTIAL_SOURCE_VERIFICATION_BUDGET = (
    "partial_source_verification_budget")
_MEMORY_ID_PATTERN = re.compile(r"^memory-[0-9a-f]{24}$")
_MEMORY_RETRIEVAL_STOP_WORDS = frozenset((
    "a", "about", "after", "again", "all", "am", "an", "and", "any", "are",
    "as", "at", "be", "because", "been", "before", "being", "between", "both",
    "but", "by", "can", "cannot", "could", "did", "do", "does", "doing", "down",
    "during", "each", "few", "for", "from", "further", "had", "has", "have",
    "having", "he", "her", "here", "hers", "him", "his", "how", "i", "if", "in",
    "into", "is", "it", "its", "just", "me", "more", "most", "my", "no", "nor",
    "not", "now", "of", "off", "on", "once", "only", "or", "other", "our", "out",
    "over", "own", "please", "same", "she", "should", "so", "some", "such", "than",
    "that", "the", "their", "them", "then", "there", "these", "they", "this", "those",
    "to", "too", "under", "until", "up", "very", "was", "we", "were", "what", "when",
    "where", "which", "while", "who", "why", "will", "with", "would", "you", "your",
    "based", "brief", "briefly", "current", "currently", "different", "keep",
    "next", "one", "screen", "see", "sentence", "suggest", "tell", "thing", "things",
    "archive", "archives",
))
_RESPONSE_COMPOSITION_TERMS = frozenset((
    "answer", "compose", "create", "describe", "draft", "email", "explain",
    "message", "prepare", "reply", "respond", "response", "write",
))
_RESPONSE_STYLE_TERMS = frozenset((
    "brief", "bullet", "casual", "concise", "detailed", "formal", "friendly",
    "plain", "short", "simple", "succinct", "technical", "thorough", "verbose",
))
_PROCESS_MEMORY_ROOT_IDENTITIES: dict[str, tuple[int, int]] = {}
_PROCESS_MEMORY_ROOT_IDENTITIES_LOCK = RLock()
_PROCESS_MEMORY_ROOT_IDENTITY_LIMIT = 32


class MemorySourceVerificationDeferred(Exception):
    """The source could not be checked within the current retrieval budget."""


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def _strict_json_loads(value: str) -> Any:
    """Parse persisted memory without duplicate keys or non-finite numbers."""
    try:
        return strict_json_loads(value)
    except ValueError as exc:
        message = str(exc)
        if message == "duplicate_json_object_key":
            raise ValueError("canonical_memory_duplicate_json_key") from exc
        if message.startswith("nonstandard_json_constant:"):
            constant = message.split(":", 1)[1]
            raise ValueError(
                "canonical_memory_nonfinite_json_constant:" + constant) from exc
        if message == "nonfinite_json_number":
            raise ValueError("canonical_memory_nonfinite_json_number") from exc
        raise

ROOT_PATH_BINDING_SCOPE = "configured_absolute_path_only"
ROOT_FILESYSTEM_BINDING_SCOPE = "posix_device_inode_observation_not_external_issuer:v1"


def configured_root_path_binding_digest(root: Path) -> str:
    """Hash a configured path spelling, not a durable filesystem identity."""
    absolute = Path(os.path.abspath(Path(root).expanduser()))
    return digest({"root": str(absolute)})


def _filesystem_receipt_binding(record: Mapping[str, Any]) -> dict[str, str]:
    meta = record.get("meta")
    if (not isinstance(meta, Mapping)
            or meta.get("memory_root_filesystem_binding_scope")
                != ROOT_FILESYSTEM_BINDING_SCOPE
            or not isinstance(meta.get("memory_root_filesystem_binding_digest"), str)):
        return {}
    return {
        "target_root_filesystem_binding_digest":
            str(meta["memory_root_filesystem_binding_digest"]),
        "target_root_filesystem_binding_scope": ROOT_FILESYSTEM_BINDING_SCOPE,
    }


def retention_request_id(operation_id: str) -> str:
    """Return the retry-stable id for one already-authorized turn operation."""
    if not isinstance(operation_id, str) or not operation_id or len(operation_id) > 4096:
        raise ValueError("retention_operation_identity_invalid")
    return "retain-request-" + hashlib.sha256(
        operation_id.encode("utf-8")).hexdigest()[:24]


def valid_competing_correction_groups(groups: object, texts: Mapping[str, str]) -> bool:
    """Check that groups describe disjoint, complete sets of selected alternatives."""
    if not isinstance(groups, list) or len(groups) > len(texts) // 2:
        return False
    seen: set[str] = set()
    for group in groups:
        if (not isinstance(group, list) or not 2 <= len(group) <= len(texts)
                or not all(isinstance(item, str) and item in texts for item in group)
                or group != sorted(set(group)) or not seen.isdisjoint(group)):
            return False
        if len({" ".join(texts[item].split()).casefold() for item in group}) < 2:
            return False
        seen.update(group)
    return groups == sorted(groups)


def _validated_correction_targets(value: object, *, allow_empty: bool = False
        ) -> list[dict[str, str]]:
    if (not isinstance(value, (tuple, list))
            or len(value) > MAX_MEMORY_CORRECTION_TARGETS
            or (not allow_empty and not value)):
        raise ValueError("canonical_memory_correction_targets_invalid")
    result: list[dict[str, str]] = []
    for item in value:
        if (not isinstance(item, Mapping)
                or set(item) != {"memory_id", "memory_record_digest"}
                or not isinstance(item.get("memory_id"), str)
                or _MEMORY_ID_PATTERN.fullmatch(item["memory_id"]) is None
                or not isinstance(item.get("memory_record_digest"), str)
                or re.fullmatch(r"[0-9a-f]{64}", item["memory_record_digest"]) is None):
            raise ValueError("canonical_memory_correction_targets_invalid")
        result.append({"memory_id": item["memory_id"],
            "memory_record_digest": item["memory_record_digest"]})
    if len({item["memory_id"] for item in result}) != len(result):
        raise ValueError("canonical_memory_correction_targets_invalid")
    return sorted(result, key=lambda item: item["memory_id"])


def _correction_targets_from_turn(source_turn: Mapping[str, Any]
        ) -> list[dict[str, str]]:
    linkage = source_turn.get("linkage")
    value = (linkage.get("canonical_memory_correction_targets", ())
        if isinstance(linkage, Mapping) else ())
    if not value:
        return []
    return _validated_correction_targets(value)
# Freeze shared root configuration at first import.  The legacy manager keeps
# module-level path constants, so re-reading environment variables for chat would
# otherwise let the two owners silently diverge after startup.
_PROCESS_DATA_ROOT = Path(os.getenv("SENTIENTOS_DATA_DIR") or os.getenv("SENTIENTOS_DATA_ROOT")
    or (Path.cwd() / "sentientos_data")).expanduser().resolve()
_PROCESS_MEMORY_DIR = os.getenv("MEMORY_DIR")
_PROCESS_MEMORY_ROOT = (
    Path(_PROCESS_MEMORY_DIR).expanduser().resolve() if _PROCESS_MEMORY_DIR else None
)
_PROCESS_DEFAULT_MEMORY_ROOT = (_PROCESS_DATA_ROOT / "memory").resolve()


def sentientos_data_dir() -> Path:
    """Return this process's immutable data-root configuration."""
    return _PROCESS_DATA_ROOT


def sentientos_memory_dir(data_root: Path | None = None) -> Path:
    """Return this process's fixed user-memory root configuration."""
    if _PROCESS_MEMORY_ROOT is not None:
        return _PROCESS_MEMORY_ROOT
    if data_root is None or data_root == _PROCESS_DATA_ROOT:
        return _PROCESS_DEFAULT_MEMORY_ROOT
    return (data_root / "memory").expanduser().resolve()
@dataclass(frozen=True)
class RetentionAdmission:
    decision: str; candidate_digest: str; request_id: str; receipt_digest: str; reason: str|None=None
class ExplicitRetentionAdmissionGate:
    """Independent, default-deny authority for an exact structured user request."""
    def decide(self, candidate: Mapping[str, Any]) -> RetentionAdmission:
        required=("session_id","source_turn_id","source_text_digest","request_id","operation_id")
        targets = candidate.get("correction_targets", ())
        targets_valid = (isinstance(targets, (tuple, list))
            and len(targets) <= MAX_MEMORY_CORRECTION_TARGETS
            and all(isinstance(item, Mapping) and set(item) == {
                "memory_id", "memory_record_digest"}
                and isinstance(item.get("memory_id"), str)
                and _MEMORY_ID_PATTERN.fullmatch(item["memory_id"]) is not None
                and isinstance(item.get("memory_record_digest"), str)
                and re.fullmatch(r"[0-9a-f]{64}", item["memory_record_digest"]) is not None
                for item in targets)
            and len({item["memory_id"] for item in targets
                if isinstance(item, Mapping)}) == len(targets))
        valid=(candidate.get("candidate_type")==CANDIDATE_TYPE and candidate.get("explicitly_requested") is True
               and candidate.get("source_role")=="user" and all(candidate.get(k) for k in required)
               and targets_valid)
        cd=digest(candidate); decision="retention_admitted" if valid else "retention_denied"
        body={"decision":decision,"candidate_digest":cd,"request_id":str(candidate.get("request_id") or ""),"authority":"explicit_retention_admission_gate"}
        return RetentionAdmission(decision,cd,body["request_id"],digest(body),None if valid else "invalid_explicit_user_candidate")
_MEMORY_TIMESTAMP_TEXT = re.compile(
    r"(?<![\w.+-])\d{4}-\d{2}-\d{2}t\d{2}:\d{2}"
    r"(?::\d{2}(?:\.\d+)?)?(?:z|[+-]\d{2}:?\d{2})?"
    r"(?:(?![\w.])|(?=\.(?:\s|$)))",
    re.IGNORECASE | re.UNICODE)


def _memory_retrieval_terms(text: str) -> set[str]:
    """Use content anchors and complete numeric literals for memory matches."""
    terms: set[str] = set()
    lexical_text = _MEMORY_TIMESTAMP_TEXT.sub(" ", text)
    for token in cognition_tokens(
            lexical_text, retain_short_numeric_tokens=True):
        if (token.isdecimal()
                or (len(token) <= 2 and token not in COGNITION_SHORT_ANCHORS
                    and not any(character.isdigit() for character in token))
                or token in _MEMORY_RETRIEVAL_STOP_WORDS):
            continue
        terms.add(token)
    terms.update(cognition_numeric_literals(text))
    return terms


_MEMORY_TIME_ANCHOR = re.compile(
    r"time:(?P<hour>\d{2}):(?P<minute>\d{2})"
    r"(?::(?P<second>\d{2})(?:\.(?P<fraction>\d+))?)?\Z")
_MEMORY_TIMESTAMP_ANCHOR = re.compile(
    r"timestamp-local:(?P<wall>(?P<date>\d{4}-\d{2}-\d{2})t"
    r"(?P<hour>\d{2}):(?P<minute>\d{2}):(?P<second>\d{2})"
    r"(?P<fraction>\.\d+)?)\|(?P<zone>local|[+-]\d{2}:\d{2})\Z")


def _memory_retrieval_overlap(query_terms: set[str],
        candidate_terms: set[str]) -> set[str]:
    """Avoid coarse timestamp matches when both sides disagree at finer precision."""
    overlap = query_terms & candidate_terms
    query_timestamps: dict[str, set[str]] = {}
    candidate_timestamps: dict[str, set[str]] = {}
    for terms, grouped in ((query_terms, query_timestamps),
            (candidate_terms, candidate_timestamps)):
        for term in terms:
            match = _MEMORY_TIMESTAMP_ANCHOR.fullmatch(term)
            if match is not None:
                grouped.setdefault(match["wall"], set()).add(match["zone"])
    for wall in query_timestamps.keys() & candidate_timestamps.keys():
        if query_timestamps[wall] & candidate_timestamps[wall]:
            continue
        match = _MEMORY_TIMESTAMP_ANCHOR.fullmatch(
            "timestamp-local:" + wall + "|local")
        if match is None:
            continue
        overlap.discard("date:" + match["date"])
        minute = f"time:{match['hour']}:{match['minute']}"
        overlap.discard(minute)
        second = f"{minute}:{match['second']}"
        overlap.discard(second)
        if match["fraction"] is not None:
            overlap.discard(second + match["fraction"])
    query_times: dict[str, list[tuple[str | None, str | None]]] = {}
    candidate_times: dict[str, list[tuple[str | None, str | None]]] = {}
    for terms, time_grouped in ((query_terms, query_times),
            (candidate_terms, candidate_times)):
        for term in terms:
            match = _MEMORY_TIME_ANCHOR.fullmatch(term)
            if match is None:
                continue
            minute = f"time:{match['hour']}:{match['minute']}"
            time_grouped.setdefault(minute, []).append((
                match['second'], match['fraction']))

    for minute in query_times.keys() & candidate_times.keys():
        query_seconds = {second for second, _ in query_times[minute]
            if second is not None}
        candidate_seconds = {second for second, _ in candidate_times[minute]
            if second is not None}
        if query_seconds and candidate_seconds:
            shared_seconds = query_seconds & candidate_seconds
            if not shared_seconds:
                overlap.discard(minute)
                continue
            for second in shared_seconds:
                query_fractions = {fraction for found_second, fraction
                    in query_times[minute]
                    if found_second == second and fraction is not None}
                candidate_fractions = {fraction for found_second, fraction
                    in candidate_times[minute]
                    if found_second == second and fraction is not None}
                if (query_fractions and candidate_fractions
                        and not query_fractions & candidate_fractions):
                    overlap.discard(minute)
                    overlap.discard(f"{minute}:{second}")
    return overlap


def _semantic_memory_text_view(text: str, query_terms: set[str], *,
        max_chars: int = MAX_SEMANTIC_MEMORY_TEXT_VIEW_CHARS) -> str:
    """Choose the bounded excerpt with the most query-anchor coverage."""
    return query_anchor_text_view(text, query_terms,
        term_extractor=_memory_retrieval_terms, max_chars=max_chars,
        overlap_chars=min(SEMANTIC_MEMORY_TEXT_VIEW_OVERLAP_CHARS,
            max_chars - 1))


def _normalized_semantic_vector(value: object) -> tuple[float, ...] | None:
    if (not isinstance(value, (list, tuple)) or not value
            or len(value) > 1024
            or any(isinstance(item, bool) or not isinstance(item, (int, float))
                or not math.isfinite(float(item)) for item in value)):
        return None
    vector = tuple(float(item) for item in value)
    norm = math.sqrt(sum(item * item for item in vector))
    return vector if 0.95 <= norm <= 1.05 else None


def _semantic_memory_scores(query: str, records: Sequence[Mapping[str, Any]], *,
        model_id: str, revision: str,
        semantic_query_text: str | None = None,
        retrieval_text_by_id: Mapping[str, str] | None = None,
        ) -> tuple[dict[str, float], str | None, str | None, str]:
    """Score a bounded recent memory slice with an optional pinned CPU embedder."""
    if (not isinstance(model_id, str) or not model_id or len(model_id) > 256
            or not isinstance(revision, str)
            or re.fullmatch(r"[0-9a-f]{40}", revision) is None):
        return {}, None, None, _SEMANTIC_MEMORY_POSTURE_UNAVAILABLE
    candidates: list[tuple[Mapping[str, Any], str]] = []
    for record in records:
        memory_id, text = record.get("id"), record.get("text")
        retrieval_text = (retrieval_text_by_id.get(memory_id)
            if isinstance(retrieval_text_by_id, Mapping)
                and isinstance(memory_id, str) else None)
        if not isinstance(retrieval_text, str) or not retrieval_text:
            retrieval_text = text
        if isinstance(memory_id, str) and isinstance(retrieval_text, str) and retrieval_text:
            candidates.append((record, retrieval_text))
    candidates.sort(key=lambda pair: (
        _memory_record_timestamp(pair[0]), str(pair[0].get("id", ""))),
        reverse=True)
    recent = candidates[:MAX_SEMANTIC_MEMORY_RECENT_CANDIDATES]
    older = candidates[MAX_SEMANTIC_MEMORY_RECENT_CANDIDATES:]
    query_terms = _memory_retrieval_terms(query)
    if semantic_query_text is None:
        semantic_query_text = _semantic_memory_text_view(query, query_terms)
    if (not isinstance(semantic_query_text, str)
            or not semantic_query_text
            or len(semantic_query_text) > MAX_SEMANTIC_MEMORY_TEXT_VIEW_CHARS):
        return {}, None, None, _SEMANTIC_MEMORY_POSTURE_UNAVAILABLE
    semantic_query_terms = _memory_retrieval_terms(semantic_query_text)
    lexical_older = [pair for pair in older
        if _memory_retrieval_overlap(query_terms,
            _memory_retrieval_terms(pair[1]))][
            :MAX_SEMANTIC_MEMORY_LEXICAL_OLDER_CANDIDATES]
    lexical_older_ids = {str(record.get("id", ""))
        for record, _ in lexical_older}
    sample_pool = [pair for pair in older
        if str(pair[0].get("id", "")) not in lexical_older_ids]
    sample_count = min(MAX_SEMANTIC_MEMORY_SAMPLED_OLDER_CANDIDATES,
        len(sample_pool))
    phase = (int.from_bytes(hashlib.sha256(query.encode("utf-8")).digest()[:8],
        "big") % len(sample_pool) if sample_pool else 0)
    sampled_older = ([sample_pool[(phase + ((2 * index + 1)
        * len(sample_pool)) // (2 * sample_count)) % len(sample_pool)]
        for index in range(sample_count)] if sample_count else [])
    candidate_id_text_pairs = list(dict.fromkeys((str(record.get("id", "")), text)
        for record, text in recent + lexical_older + sampled_older))
    record_by_id = {str(record.get("id", "")): record
        for record, _ in recent + lexical_older + sampled_older}
    candidates = [(record_by_id[memory_id], text)
        for memory_id, text in candidate_id_text_pairs]
    if not candidates:
        return {}, None, None, _SEMANTIC_MEMORY_POSTURE_NO_CANDIDATES
    semantic_texts = [_semantic_memory_text_view(text, semantic_query_terms)
        for _, text in candidates]
    try:
        from semantic_embeddings import (SEMANTIC_INPUT_TOKEN_LIMIT_POLICY,
            encode_semantic)
        encoded = encode_semantic([semantic_query_text, *semantic_texts],
            model_id=model_id, revision=revision)
        identity_digest = getattr(encoded, "identity_digest", None)
        vectors_value = getattr(encoded, "vectors", None)
        if (not isinstance(identity_digest, str)
                or re.fullmatch(r"[0-9a-f]{64}", identity_digest) is None
                or not isinstance(vectors_value, (list, tuple))
                or len(vectors_value) != len(candidates) + 1):
            return {}, None, None, _SEMANTIC_MEMORY_POSTURE_UNAVAILABLE
        vectors = [_normalized_semantic_vector(vector) for vector in vectors_value]
        if any(vector is None for vector in vectors):
            return {}, None, None, _SEMANTIC_MEMORY_POSTURE_UNAVAILABLE
        query_vector = vectors[0]
        assert query_vector is not None
        candidate_vectors = [vector for vector in vectors[1:] if vector is not None]
        dimensions = len(query_vector)
        if any(len(vector) != dimensions for vector in candidate_vectors):
            return {}, None, None, _SEMANTIC_MEMORY_POSTURE_UNAVAILABLE
        candidate_bindings = [{
            "memory_id": str(record["id"]),
            "record_digest": digest(dict(record)),
            "text_digest": digest({"text": text}),
            "vector_digest": digest(list(vector)),
        } for (record, _), text, vector in zip(candidates, semantic_texts,
            candidate_vectors, strict=True)]
        selection_digest = digest({
            "schema_version": "sentientos.canonical_memory_semantic_selection:v5",
            "embedder_identity_digest": identity_digest,
            "query_digest": digest({"query": query}),
            "query_text_view_digest": digest({"text": semantic_query_text}),
            "query_text_view_max_chars": MAX_SEMANTIC_MEMORY_TEXT_VIEW_CHARS,
            "query_text_view_policy": "max_query_anchor_coverage_then_earliest_window",
            "query_text_view_overlap_chars": SEMANTIC_MEMORY_TEXT_VIEW_OVERLAP_CHARS,
            "query_vector_digest": digest(list(query_vector)),
            "input_token_limit_policy": SEMANTIC_INPUT_TOKEN_LIMIT_POLICY,
            "text_view_policy": "max_query_anchor_coverage_then_earliest_window",
            "text_view_max_chars": MAX_SEMANTIC_MEMORY_TEXT_VIEW_CHARS,
            "text_view_overlap_chars": SEMANTIC_MEMORY_TEXT_VIEW_OVERLAP_CHARS,
            "candidates": candidate_bindings,
        })
    except Exception:
        return {}, None, None, _SEMANTIC_MEMORY_POSTURE_UNAVAILABLE
    scores = {str(record["id"]): sum(left * right for left, right in
        zip(query_vector, vector)) for (record, _), vector in
        zip(candidates, candidate_vectors, strict=True)}
    selected = {memory_id: score for memory_id, score in scores.items()
        if math.isfinite(score) and score >= SEMANTIC_MEMORY_MIN_COSINE_SIMILARITY}
    return selected, identity_digest, selection_digest, (
        (_SEMANTIC_MEMORY_POSTURE_MATCHED if selected else
            _SEMANTIC_MEMORY_POSTURE_NO_MATCH))


def _memory_record_timestamp(record: Mapping[str, Any]) -> float:
    try:
        raw_timestamp = record.get("timestamp")
        if not isinstance(raw_timestamp, str) or raw_timestamp.endswith("-00:00"):
            return float("-inf")
        timestamp = datetime.fromisoformat(
            raw_timestamp.replace("Z", "+00:00"))
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            return float("-inf")
        return timestamp.timestamp()
    except (OverflowError, OSError, TypeError, ValueError):
        return float("-inf")


def _bounded_verified_memory_records(
        records: Sequence[dict[str, Any]], *, limit: int
        ) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Retain recent whole correction groups when verified memory overflows."""
    by_id = {record.get("id"): record for record in records
        if isinstance(record.get("id"), str)}
    parent = {record_id: record_id for record_id in by_id}

    def find(record_id: str) -> str:
        root = record_id
        while parent[root] != root:
            root = parent[root]
        while parent[record_id] != record_id:
            next_id = parent[record_id]
            parent[record_id] = root
            record_id = next_id
        return root

    def join(first: str, second: str) -> None:
        first_root, second_root = find(first), find(second)
        if first_root != second_root:
            parent[second_root] = first_root

    incomplete: set[str] = set()
    for record_id, record in by_id.items():
        meta = record.get("meta")
        if (not isinstance(meta, Mapping)
                or meta.get("correction_schema")
                    != "sentientos.canonical_memory_correction:v1"):
            continue
        targets = meta.get("correction_targets")
        if (not isinstance(targets, list)
                or not 0 < len(targets) <= MAX_MEMORY_CORRECTION_TARGETS):
            incomplete.add(record_id)
            continue
        for target in targets:
            if (not isinstance(target, Mapping)
                    or set(target) != {"memory_id", "memory_record_digest"}):
                incomplete.add(record_id)
                continue
            target_id, target_digest = (target.get("memory_id"),
                target.get("memory_record_digest"))
            if (not isinstance(target_id, str)
                    or _MEMORY_ID_PATTERN.fullmatch(target_id) is None):
                incomplete.add(record_id)
                continue
            target_record = by_id.get(target_id)
            if (target_id == record_id
                    or not isinstance(target_digest, str)
                    or re.fullmatch(r"[0-9a-f]{64}", target_digest) is None
                    or target_record is None
                    or digest(target_record) != target_digest):
                incomplete.add(record_id)
                continue
            join(record_id, target_id)

    groups: dict[str, list[dict[str, Any]]] = {}
    for record_id, record in by_id.items():
        groups.setdefault(find(record_id), []).append(record)
    incomplete_roots = {find(record_id) for record_id in incomplete}
    ranked_groups = sorted(groups.items(), key=lambda item: (
        max(_memory_record_timestamp(record) for record in item[1]),
        max(str(record.get("id", "")) for record in item[1])), reverse=True)
    retained: list[dict[str, Any]] = []
    omitted: dict[str, str] = {}
    for root, group in ranked_groups:
        if root in incomplete_roots:
            omitted.update((str(record["id"]),
                "correction_context_incomplete") for record in group)
            continue
        if len(retained) + len(group) > limit:
            omitted.update((str(record["id"]), "verified_record_limit")
                for record in group)
            continue
        retained.extend(group)
    return (sorted(retained, key=lambda record: (
            _memory_record_timestamp(record), str(record.get("id", "")))),
        omitted)


def _is_explicit_response_style_preference(text: str) -> bool:
    """Recognize only plainly stated first-person response-style preferences."""
    normalized = " ".join(re.findall(r"[a-z0-9]+", text.casefold()))
    explicitly_preferred = re.search(
        r"\b(?:i|we)\s+(?:usually\s+|really\s+)?(?:prefer|like|want)\b",
        normalized) is not None
    preference_terms = set(re.findall(r"[a-z0-9]+", normalized))
    return explicitly_preferred and bool(
        preference_terms & _RESPONSE_STYLE_TERMS)


def _is_response_composition_query(query: str) -> bool:
    """Identify requests to produce or phrase an answer, not general recall."""
    return bool(_memory_retrieval_terms(query) & _RESPONSE_COMPOSITION_TERMS)


def _is_prior_message_recall_question(text: str) -> bool:
    """Do not retrieve an earlier question as evidence for the fact it requested."""
    normalized = " ".join(re.findall(r"[a-z0-9]+", text.casefold()))
    return (has_historical_question_intent(text)
        or any(re.search(pattern, normalized) is not None for pattern in (
        r"\b(?:what|which|where|when|how|who) did "
            r"(?:i|we|you|the [a-z0-9]+) "
            r"(?:say|tell|write|ask|call|name|mention|choose|pick|select|"
            r"decide|build|work|do|make|discuss|talk|review|learn)\b",
        r"\b(?:what|which|who) (?:[a-z0-9]+ ){0,2}did "
            r"(?:i|we|you) (?:say|tell|write|ask|call|name|mention|"
            r"choose|pick|select|decide|build|work|do|make|"
            r"discuss|talk|review|learn)\b",
        r"\b(?:what|which) (?:was|were) (?:i|we|you) "
            r"(?:saying|telling|writing|asking|calling|naming|mentioning|"
            r"choosing|picking|selecting|deciding|building|working|doing|"
            r"making)\b",
        r"\bwhat was written\b",
        r"\b(?:what|which) (?:was|were) (?:(?:my|our|the) )?"
            r"(?:first|previous|last) (?:message|question|request)\b",
    )))


def _is_historical_memory_recall_query(text: str) -> bool:
    """Keep explicitly corrected statements available for questions about the past."""
    normalized = " ".join(re.findall(r"[a-z0-9]+", text.casefold()))
    past_context = HISTORICAL_TIME_CUE_SOURCE
    return (temporal_query_scope(text) in {"historical", "comparison"}
        or any(
        re.search(pattern, normalized) is not None for pattern in (
        r"\bwhat (?:did|do) (?:i|we) (?:previously|used to|earlier|before)\b",
        r"\bwhat did (?:i|we) use to\b",
        r"\bwhat was my (?:old|older|previous|former|earlier)\b",
        r"\bwhat did (?:i|we) prefer before\b",
        r"\bwhat did (?:i|we) say before\b",
        r"\b(?:what|which|where|when|how)"
            r"(?: [a-z0-9]+){0,4} did (?:i|we) "
            r"(?:say|mention|prefer|use|choose|pick|select|wear|live|work|"
            r"call|name|have(?! to\b)|do|drive|own|play|think)\b"
            r".{0,120}\b"
            rf"\b{past_context}\b",
        r"\b(?:what|where|who) was (?:my|i)\b.{1,120}\b"
            r"(?:before|prior to|previously|earlier|formerly)\b",
        rf"\b(?:what|which|where|when|how)\b.{{0,80}}"
            rf"\b(?:was|were)\s+(?:my|i|we)\b"
            rf".{{1,120}}\b{past_context}\b",
    )))


class CanonicalMemoryStore:
    """Canonical raw-fragment domain compatible with memory_manager.RAW_PATH."""
    def __init__(self,memory_root:Path)->None:
        # Preserve the already-fixed path spelling. Resolution here could follow a
        # substituted symlink after process-start configuration was frozen; the
        # descriptor-relative root opener rejects such components instead.
        self.root = Path(os.path.abspath(Path(memory_root).expanduser()))
        self.raw = self.root / "raw"
        # Pin an already-existing root at owner construction. A later pathname
        # replacement then cannot become this process's first accepted identity.
        # An absent root remains absent until an admitted write prepares it.
        if os.name == "posix":
            try:
                descriptor = self.open_memory_root()
            except FileNotFoundError:
                pass
            else:
                os.close(descriptor)

    def _legacy_sidecar_posture(self) -> str:
        """Report bounded path metadata only; the legacy sidecar is never ingested here."""
        path = self.root / "conversation_memories.json"
        try:
            metadata = os.lstat(path)
        except FileNotFoundError:
            return "missing"
        except OSError:
            return "custody_unavailable"
        if not stat.S_ISREG(metadata.st_mode):
            return "not_regular_file"
        if metadata.st_nlink != 1:
            return "link_count_invalid"
        if os.name == "posix" and metadata.st_uid != os.geteuid():
            return "owner_mismatch"
        if metadata.st_size > MAX_RETENTION_RECORD_BYTES:
            return "size_exceeded"
        return "present_unverified"
    @staticmethod
    def _read_at(directory_fd: int, name: str, *, max_bytes: int) -> bytes:
        descriptor: int | None = None
        try:
            descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW
                | getattr(os, "O_NONBLOCK", 0), dir_fd=directory_fd)
            before = os.fstat(descriptor)
            if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                    or before.st_uid != os.geteuid()
                    or stat.S_IMODE(before.st_mode) & 0o022
                    or before.st_size > max_bytes):
                raise WindowsHandleCustodyError("memory_record_custody_invalid")
            chunks: list[bytes] = []
            remaining = max_bytes + 1
            while remaining:
                chunk = os.read(descriptor, min(65_536, remaining))
                if not chunk:
                    break
                chunks.append(chunk)
                remaining -= len(chunk)
            raw = b"".join(chunks)
            after = os.fstat(descriptor)
            if (len(raw) > max_bytes or len(raw) != before.st_size
                    or after.st_size != before.st_size
                    or after.st_mtime_ns != before.st_mtime_ns
                    or after.st_ctime_ns != before.st_ctime_ns
                    or after.st_dev != before.st_dev or after.st_ino != before.st_ino):
                raise WindowsHandleCustodyError("memory_record_changed_during_read")
            return raw
        except WindowsHandleCustodyError:
            raise
        except OSError as exc:
            raise WindowsHandleCustodyError("memory_record_custody_unavailable") from exc
        finally:
            if descriptor is not None:
                os.close(descriptor)

    def _records(self, *, max_records: int = MAX_MEMORY_RECORDS
            ) -> tuple[list[dict[str, Any]], str]:
        if (type(max_records) is not int
                or not 1 <= max_records <= MAX_MEMORY_SCAN_ENTRIES):
            raise ValueError("canonical_memory_record_scan_bound_invalid")
        if os.name == "nt":
            try:
                from .windows_handle_custody import verify_explicit_directory
                verify_explicit_directory(self.root, require_private_acl=True)
                entries = read_regular_files(self.raw, max_entries=max_records,
                    max_file_bytes=MAX_RETENTION_RECORD_BYTES,
                    max_total_bytes=MAX_MEMORY_TOTAL_BYTES, suffix=".json",
                    require_private_acl=True)
            except WindowsHandleCustodyError as exc:
                posture = ("directory_missing" if "missing" in str(exc)
                    else "custody_or_bound_unavailable")
                return [], posture
            raw_entries = entries
        else:
            directory_fd: int | None = None
            try:
                if (not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY")
                        or os.open not in os.supports_dir_fd
                        or os.scandir not in os.supports_fd):
                    return [], "safe_directory_read_unsupported"
                directory_fd = self.open_raw_directory()
                metadata = os.fstat(directory_fd)
                if (not stat.S_ISDIR(metadata.st_mode)
                        or metadata.st_uid != os.geteuid()
                        or stat.S_IMODE(metadata.st_mode) & 0o077):
                    return [], "directory_custody_invalid"
                names: list[str] = []
                with os.scandir(directory_fd) as scanned_entries:
                    for index, entry in enumerate(scanned_entries):
                        if index >= MAX_MEMORY_SCAN_ENTRIES:
                            return [], "directory_entry_bound_exceeded"
                        if entry.name.endswith(".json"):
                            names.append(entry.name)
                            if len(names) > max_records:
                                return [], "memory_record_bound_exceeded"
                raw_entries = []
                total = 0
                for name in sorted(names):
                    raw = self._read_at(directory_fd, name,
                        max_bytes=MAX_RETENTION_RECORD_BYTES)
                    total += len(raw)
                    if total > MAX_MEMORY_TOTAL_BYTES:
                        return [], "memory_total_byte_bound_exceeded"
                    raw_entries.append((name, raw))
            except FileNotFoundError:
                return [], "directory_missing"
            except (OSError, WindowsHandleCustodyError):
                return [], "custody_unavailable"
            finally:
                if directory_fd is not None:
                    os.close(directory_fd)
        out: list[dict[str, Any]] = []
        posture = "complete"
        total = 0
        for name, raw in raw_entries:
            total += len(raw)
            if total > MAX_MEMORY_TOTAL_BYTES:
                return [], "memory_total_byte_bound_exceeded"
            try:
                value = _strict_json_loads(raw.decode("utf-8"))
            except (UnicodeError, ValueError, RecursionError):
                posture = "partial_malformed_records"
                continue
            if isinstance(value, dict) and isinstance(value.get("text"), str):
                record_id = value.get("id")
                if (not isinstance(record_id, str) or not record_id
                        or name != record_id + ".json"):
                    posture = "partial_record_filename_identity_mismatch"
                    continue
                stored_text_digest = value.get("text_digest")
                if (stored_text_digest is not None
                        and (not isinstance(stored_text_digest, str)
                            or stored_text_digest != digest({"text": value["text"]}))):
                    posture = "partial_text_digest_mismatch"
                    continue
                out.append(value)
            else:
                posture = "partial_invalid_records"
        unique: list[dict[str, Any]] = []
        first_identity: dict[str, str] = {}
        conflicting_ids: set[str] = set()
        duplicate_seen = False
        for record in out:
            record_id = record.get("id")
            if not isinstance(record_id, str) or not record_id:
                unique.append(record)
                continue
            record_identity = digest(record)
            previous = first_identity.get(record_id)
            if previous is None:
                first_identity[record_id] = record_identity
                unique.append(record)
            else:
                duplicate_seen = True
                if previous != record_identity:
                    conflicting_ids.add(record_id)
        if conflicting_ids:
            unique = [record for record in unique
                if record.get("id") not in conflicting_ids]
            posture = "partial_duplicate_identity_conflict"
        elif duplicate_seen and posture == "complete":
            posture = "partial_duplicate_records"
        return unique, posture

    def retrieve(self,query:str,*,limit:int=MAX_CHAT_CANONICAL_MEMORIES,budget_chars:int=2000,
            semantic_model_id: str | None = None,
            semantic_model_revision: str | None = None,
            record_validator: Callable[[Mapping[str, Any]], bool] | None = None
            )->dict[str,Any]:
        if (not isinstance(query, str) or len(query) > MAX_MEMORY_QUERY_CHARS
                or type(limit) is not int or not 0 <= limit <= MAX_MEMORY_RECORDS
                or type(budget_chars) is not int
                or not 0 <= budget_chars <= MAX_MEMORY_TOTAL_BYTES):
            raise ValueError("canonical_memory_retrieval_request_invalid")
        records, retrieval_posture = (self._records(
            max_records=MAX_MEMORY_SCAN_ENTRIES) if record_validator is not None
            else self._records())
        legacy_sidecar_posture = self._legacy_sidecar_posture()
        legacy_sidecar_present = legacy_sidecar_posture == "present_unverified"
        record_validation_decisions: list[dict[str, Any]] = []
        record_validation_cache: dict[tuple[str, str], str] = {}

        def is_valid_record(record: Mapping[str, Any]) -> bool:
            if record_validator is None:
                return True
            record_id = str(record.get("id", ""))
            record_digest = digest(dict(record))
            key = (record_id, record_digest)
            if key not in record_validation_cache:
                try:
                    outcome = "verified" if record_validator(record) is True else "rejected"
                except MemorySourceVerificationDeferred:
                    outcome = "deferred"
                except Exception:
                    outcome = "rejected"
                record_validation_cache[key] = outcome
                record_validation_decisions.append({
                    "memory_id": record_id,
                    "record_digest": record_digest,
                    "posture": outcome,
                })
            return record_validation_cache[key] == "verified"

        source_omitted: list[tuple[tuple[Any, str], str]] = []
        if record_validator is not None:
            verified_records = []
            for record in records:
                if is_valid_record(record):
                    verified_records.append(record)
                else:
                    identity = (record.get("id"), record.get("text_digest")
                        or digest({"text": record["text"]}))
                    outcome = record_validation_cache.get((str(record.get("id", "")),
                        digest(dict(record))))
                    source_omitted.append((identity,
                        "source_verification_budget" if outcome == "deferred"
                        else "source_verification"))
            # Unverified records must not participate in correction graphs,
            # lexical corpus statistics, semantic candidate sampling, or
            # final bounded selection.
            if len(verified_records) > MAX_MEMORY_RECORDS:
                records_before_bound = {str(record.get("id")): record
                    for record in verified_records}
                verified_records, bounded_omissions = _bounded_verified_memory_records(
                    verified_records, limit=MAX_MEMORY_RECORDS)
                source_omitted.extend((
                    (record_id, records_before_bound[record_id].get("text_digest")
                        or digest({"text": records_before_bound[record_id]["text"]})),
                    reason) for record_id, reason in sorted(
                        bounded_omissions.items()))
                if retrieval_posture == "complete":
                    retrieval_posture = "verified_record_limit_reached"
            records = verified_records
        terms = _memory_retrieval_terms(query)
        by_id = {record.get("id"): record for record in records
            if isinstance(record.get("id"), str)}
        record_terms_by_id = {record_id: _memory_retrieval_terms(record["text"])
            for record_id, record in by_id.items()}
        superseded: dict[str, list[tuple[str, str]]] = {}
        incomplete_correction_ids: set[str] = set()
        for correction in records:
            correction_id = correction.get("id")
            meta = correction.get("meta")
            targets = meta.get("correction_targets") if isinstance(meta, Mapping) else None
            if (not isinstance(correction_id, str)
                    or not isinstance(meta, Mapping)
                    or meta.get("correction_schema")
                        != "sentientos.canonical_memory_correction:v1"):
                continue
            if (not isinstance(targets, list)
                    or not 0 < len(targets) <= MAX_MEMORY_CORRECTION_TARGETS):
                incomplete_correction_ids.add(correction_id)
                continue
            seen_targets: set[str] = set()
            validated_targets: list[tuple[str, str]] = []
            targets_valid = True
            for target in targets:
                if (not isinstance(target, Mapping)
                        or set(target) != {"memory_id", "memory_record_digest"}):
                    targets_valid = False
                    break
                target_id, target_digest = (target.get("memory_id"),
                    target.get("memory_record_digest"))
                if (not isinstance(target_id, str)
                        or _MEMORY_ID_PATTERN.fullmatch(target_id) is None):
                    targets_valid = False
                    break
                target_record = by_id.get(target_id)
                if (target_id == correction_id or target_id in seen_targets
                        or not isinstance(target_digest, str)
                        or re.fullmatch(r"[0-9a-f]{64}", target_digest) is None
                        or not isinstance(target_record, Mapping)
                        or digest(target_record) != target_digest):
                    targets_valid = False
                    break
                seen_targets.add(target_id)
                validated_targets.append((target_id, target_digest))
            if not targets_valid:
                incomplete_correction_ids.add(correction_id)
                continue
            for target_id, target_digest in validated_targets:
                superseded.setdefault(target_id, []).append((correction_id, target_digest))
        historical_recall = _is_historical_memory_recall_query(query)
        for correction_id in sorted(incomplete_correction_ids):
            correction = by_id[correction_id]
            source_omitted.append(((correction_id, correction.get("text_digest")
                or digest({"text": correction["text"]})),
                "correction_context_incomplete"))
        eligible = [record for record in records
            if not _is_prior_message_recall_question(record["text"])
            and record.get("id") not in incomplete_correction_ids
            and (historical_recall or record.get("id") not in superseded)]
        eligible_ids = {record.get("id") for record in eligible
            if isinstance(record.get("id"), str)}
        correction_alias_terms: dict[str, set[str]] = {}
        correction_alias_texts: dict[str, dict[str, tuple[int, float, str]]] = {}
        competing_sets: list[set[str]] = []
        historical_lineage_sets: list[set[str]] = []
        historical_incomplete_lineage_ids: set[str] = set()

        def add_correction_alias(candidate_id: str, alias_text: str,
                source_id: str) -> None:
            alias = alias_text[:MAX_SEMANTIC_MEMORY_CORRECTION_ALIAS_CHARS]
            priority = (-len(_memory_retrieval_overlap(terms,
                record_terms_by_id[source_id])),
                -_memory_record_timestamp(by_id[source_id]), source_id)
            aliases = correction_alias_texts.setdefault(candidate_id, {})
            previous = aliases.get(alias)
            if previous is None or priority < previous:
                aliases[alias] = priority

        for target_id, corrections in superseded.items():
            direct_ids = {correction_id for correction_id, _ in corrections}
            if historical_recall:
                members = direct_ids & eligible_ids
                # Historical questions may use wording from a later
                # correction. Carry every verified descendant's terms back
                # to the superseded source record for candidate ranking only.
                pending = sorted(direct_ids, reverse=True)
                visited: set[str] = set()
                descendant_ids: set[str] = set()
                while pending:
                    correction_id = pending.pop()
                    if correction_id in visited:
                        continue
                    visited.add(correction_id)
                    descendant_ids.add(correction_id)
                    correction_alias_terms.setdefault(target_id, set()).update(
                        _memory_retrieval_overlap(terms,
                            record_terms_by_id[correction_id]))
                    pending.extend(sorted((next_id for next_id, _ in
                        superseded.get(correction_id, ())), reverse=True))
                lineage = {target_id, *descendant_ids}
                if lineage.issubset(eligible_ids):
                    historical_lineage_sets.append(lineage)
                else:
                    # Do not surface any eligible member of a partial chain:
                    # that would expose a correction without its full context.
                    historical_incomplete_lineage_ids.update(
                        lineage & eligible_ids)
                preferred_alias_ids = sorted(descendant_ids, key=lambda record_id: (
                    -len(_memory_retrieval_overlap(terms,
                        record_terms_by_id[record_id])),
                    -_memory_record_timestamp(by_id[record_id]), record_id))[
                        :MAX_MEMORY_CORRECTION_RETRIEVAL_ALIASES]
                for record_id in preferred_alias_ids:
                    add_correction_alias(target_id,
                        by_id[record_id]["text"], record_id)
            else:
                # Search old wording through every live endpoint. A revision
                # on one branch leaves the other branches of the fork open.
                inherited_text = by_id[target_id]["text"]
                inherited_terms = record_terms_by_id[target_id]
                members = set()
                pending = list(direct_ids)
                visited_descendants: set[str] = set()
                while pending:
                    correction_id = pending.pop()
                    if correction_id in visited_descendants:
                        continue
                    visited_descendants.add(correction_id)
                    if correction_id in superseded:
                        pending.extend(next_id for next_id, _ in superseded[correction_id])
                    elif correction_id in eligible_ids:
                        members.add(correction_id)
                        correction_alias_terms.setdefault(correction_id, set()).update(
                            inherited_terms)
                        add_correction_alias(correction_id, inherited_text,
                            target_id)
            if len(direct_ids) < 2 or len(members) < 2:
                continue
            texts = [by_id[record_id].get("text") for record_id in members
                if isinstance(by_id.get(record_id), Mapping)]
            normalized_texts = {" ".join(text.split()).casefold() for text in texts
                if isinstance(text, str) and text.strip()}
            valid_text_count = sum(isinstance(text, str) and bool(text.strip())
                for text in texts)
            if len(normalized_texts) > 1 or valid_text_count != len(members):
                competing_sets.append(members)
        merged_groups: list[set[str]] = []
        for members in competing_sets:
            overlapping = [group for group in merged_groups if group & members]
            merged = set(members)
            for group in overlapping:
                merged.update(group)
                merged_groups.remove(group)
            merged_groups.append(merged)
        ordered_groups = sorted(sorted(group) for group in merged_groups)
        selection_sets = list(merged_groups)
        if historical_recall:
            selection_sets.extend(historical_lineage_sets)
            eligible = [record for record in eligible
                if record.get("id") not in historical_incomplete_lineage_ids]
            eligible_ids = {record.get("id") for record in eligible
                if isinstance(record.get("id"), str)}
        merged_selection_sets: list[set[str]] = []
        for members in selection_sets:
            overlapping = [group for group in merged_selection_sets
                if group & members]
            merged = set(members)
            for group in overlapping:
                merged.update(group)
                merged_selection_sets.remove(group)
            merged_selection_sets.append(merged)
        ordered_selection_groups = sorted(sorted(group)
            for group in merged_selection_sets)
        correction_group_by_id = {record_id: group
            for group in ordered_selection_groups for record_id in group}
        document_terms = [
            record_terms_by_id[str(record.get("id", ""))]
            | correction_alias_terms.get(str(record.get("id")), set())
            for record in eligible]
        document_frequency = {term: sum(term in candidate_terms
            for candidate_terms in document_terms) for term in terms}
        term_weights = {term: math.log((len(eligible) + 1) /
            (frequency + 0.5)) + 1 for term, frequency in document_frequency.items()}
        ranked: list[tuple[float, float, str, dict[str, Any]]] = []
        total_query_weight = sum(term_weights.values())
        best_lexical_coverage = 0.0
        composition_query = _is_response_composition_query(query)
        for record, candidate_terms in zip(eligible, document_terms):
            # Corpus rarity lets a distinctive anchor outweigh several common
            # words, while relevance remains lexical and does not imply truth.
            overlap = _memory_retrieval_overlap(terms, candidate_terms)
            score = sum(term_weights[term] for term in overlap)
            coverage = (sum(term_weights[term] for term in overlap)
                / total_query_weight if total_query_weight else 0.0)
            # A plainly stated response-style preference can affect new writing
            # even when the request uses different wording. Keep this bridge
            # narrow: it does not retrieve other preference kinds or answer
            # preferences as current facts.
            if (score == 0 and composition_query
                    and _is_explicit_response_style_preference(record["text"])):
                score = 1.0
                coverage = 1.0
            best_lexical_coverage = max(best_lexical_coverage, coverage)
            if score:
                # Unknown offsets and timezone-free legacy timestamps do not
                # participate as if they named a UTC instant.
                recency = _memory_record_timestamp(record)
                ranked.append((score, recency, str(record.get("id", "")), record))
        semantic_identity_digest = None
        semantic_selection_digest = None
        semantic_retrieval_posture = _SEMANTIC_MEMORY_POSTURE_DISABLED
        semantic_requested = (semantic_model_id is not None
            or semantic_model_revision is not None)
        semantic_refinement_needed = (not ranked or best_lexical_coverage
            < SEMANTIC_MEMORY_MIN_LEXICAL_COVERAGE)
        if ranked and (not semantic_requested or not semantic_refinement_needed):
            semantic_retrieval_posture = (
                _SEMANTIC_MEMORY_POSTURE_LEXICAL_MATCH_PREFERRED)
        elif semantic_requested:
            if semantic_model_id is None or semantic_model_revision is None:
                semantic_retrieval_posture = _SEMANTIC_MEMORY_POSTURE_UNAVAILABLE
                semantic_scores: dict[str, float] = {}
            else:
                semantic_query_text = _semantic_memory_text_view(query, terms)
                semantic_query_terms = _memory_retrieval_terms(
                    semantic_query_text)
                semantic_text_by_id: dict[str, str] = {}
                for record in eligible:
                    record_id = record.get("id")
                    current_text = record.get("text")
                    aliases = correction_alias_texts.get(str(record_id), {})
                    if (not isinstance(record_id, str)
                            or not isinstance(current_text, str) or not current_text
                            or not aliases):
                        continue
                    current = _semantic_memory_text_view(current_text,
                        semantic_query_terms,
                        max_chars=MAX_SEMANTIC_MEMORY_TEXT_VIEW_CHARS
                            - min(MAX_SEMANTIC_MEMORY_CORRECTION_ALIAS_CHARS,
                                MAX_SEMANTIC_MEMORY_TEXT_VIEW_CHARS // 4))
                    alias_budget = min(
                        MAX_SEMANTIC_MEMORY_CORRECTION_ALIAS_CHARS,
                        max(0, MAX_SEMANTIC_MEMORY_TEXT_VIEW_CHARS
                            - len(current) - 1))
                    if alias_budget <= 0:
                        continue
                    chunks: list[str] = []
                    remaining = alias_budget
                    for alias, _ in sorted(aliases.items(),
                            key=lambda item: item[1]):
                        if remaining <= 0:
                            break
                        chunk = alias[:remaining]
                        if chunk:
                            chunks.append(chunk)
                            remaining -= len(chunk) + (1 if chunks else 0)
                    if chunks:
                        semantic_text_by_id[record_id] = (
                            current + "\n" + "\n".join(chunks))[
                                :MAX_SEMANTIC_MEMORY_TEXT_VIEW_CHARS]
                semantic_scores, semantic_identity_digest, semantic_selection_digest, \
                    semantic_retrieval_posture = _semantic_memory_scores(query, eligible,
                        model_id=semantic_model_id, revision=semantic_model_revision,
                        semantic_query_text=semantic_query_text,
                        retrieval_text_by_id=semantic_text_by_id)
            semantic_ranked = []
            for record in eligible:
                record_id = str(record.get("id", ""))
                semantic_score = semantic_scores.get(record_id)
                if semantic_score is not None:
                    semantic_ranked.append((semantic_score,
                        _memory_record_timestamp(record), record_id, record))
            if semantic_ranked:
                # Low-coverage lexical hits are weak cues. A qualifying semantic
                # match refines them; if semantic retrieval has no usable result,
                # retain the deterministic lexical answer.
                ranked = semantic_ranked
            elif ranked:
                semantic_retrieval_posture = (
                    _SEMANTIC_MEMORY_POSTURE_UNAVAILABLE_LEXICAL_FALLBACK
                    if semantic_retrieval_posture ==
                        _SEMANTIC_MEMORY_POSTURE_UNAVAILABLE
                    else _SEMANTIC_MEMORY_POSTURE_NO_MATCH_LEXICAL_FALLBACK)
        selected: list[dict[str, Any]]=[]; used=0
        omitted: list[tuple[tuple[Any, str], str]] = list(source_omitted)
        # Relevance remains primary. Recency only orders equally relevant
        # retained reports; it is not evidence that a newer statement is true.
        ranked = sorted(ranked, key=lambda row: (-row[0], -row[1], row[2]))
        ranked_by_id = {row[2]: row for row in ranked}
        processed_correction_ids: set[str] = set()
        for _, _, record_id, record in ranked:
            group_ids = correction_group_by_id.get(record_id)
            if group_ids is None:
                group_records = [record]
            else:
                if record_id in processed_correction_ids:
                    continue
                processed_correction_ids.update(group_ids)
                group_records = [by_id[item] for item in group_ids
                    if isinstance(by_id.get(item), Mapping)]
                # Preserve relevance order within the complete group. Members
                # without a lexical hit follow in stable ID order.
                group_records.sort(key=lambda item: (
                    0 if str(item.get("id", "")) in ranked_by_id else 1,
                    (-ranked_by_id[str(item.get("id", ""))][0],
                     -ranked_by_id[str(item.get("id", ""))][1],
                     ranked_by_id[str(item.get("id", ""))][2])
                    if str(item.get("id", "")) in ranked_by_id
                    else (0.0, 0.0, str(item.get("id", "")))))
            group_identities = [(item.get("id"), item.get("text_digest")
                or digest({"text": item["text"]})) for item in group_records]
            group_validation = [is_valid_record(item) for item in group_records]
            if not all(group_validation):
                omitted.extend((identity, "source_verification")
                    for identity in group_identities)
                continue
            group_char_count = sum(len(item["text"]) for item in group_records)
            if len(selected) + len(group_records) > max(0, limit):
                omitted.extend((identity, "selection_limit")
                    for identity in group_identities)
                continue
            if used + group_char_count > budget_chars:
                omitted.extend((identity, "character_budget")
                    for identity in group_identities)
                continue
            selected.extend(group_records)
            used += group_char_count
        identities=[(r.get("id"),r.get("text_digest") or digest({"text":r["text"]})) for r in selected]
        selected_ids = {str(record.get("id")) for record in selected}
        selected_groups = [group for group in ordered_groups
            if not historical_recall and selected_ids.issuperset(group)]
        conflict_metadata = {"competing_correction_groups": selected_groups} if selected_groups else {}
        correction_relations = [{
            "correcting_memory_id": correction_id,
            "corrected_memory_id": target_id,
            "corrected_memory_record_digest": target_digest,
            "posture": "explicit_user_correction_unverified",
        } for target_id, corrections in sorted(superseded.items())
            for correction_id, target_digest in corrections
            if correction_id in selected_ids]
        selection_posture = "matching_records_omitted" if omitted else "all_matching_records_selected"
        return {"memories":selected,"selected_memory_ids":[x[0] for x in identities],"read_only":True,
                "legacy_sidecar_present":legacy_sidecar_present,
                "legacy_sidecar_posture":legacy_sidecar_posture,
                "correction_relations":correction_relations,
                **conflict_metadata,
                "retrieval_posture":retrieval_posture,
                "selection_posture":selection_posture,
                "retrieval_policy_id": CANONICAL_MEMORY_RETRIEVAL_POLICY_ID,
                "semantic_retrieval_posture": semantic_retrieval_posture,
                "semantic_embedder_identity_digest": semantic_identity_digest,
                # Expose the candidate/vector binding independently of the
                # outer snapshot digest so later replay review can identify
                # which semantic comparison produced this selection.
                "semantic_selection_digest": semantic_selection_digest,
                "record_validation_posture": (
                    "not_requested" if record_validator is None else
                    "inspected_candidates_deferred" if any(
                        item["posture"] == "deferred"
                        for item in record_validation_decisions) else
                    "inspected_candidates_rejected" if any(
                        item["posture"] == "rejected"
                        for item in record_validation_decisions) else
                    "inspected_candidates_passed"),
                "omitted_memory_count":len(omitted),
                "snapshot_digest":digest({"query_digest":digest({"query":query}),"selected":identities,
                    "omitted":omitted,"selection_posture":selection_posture,
                    "correction_relations":correction_relations,
                    **conflict_metadata,
                    "limit":limit,"budget_chars":budget_chars,"retrieval_posture":retrieval_posture,
                    "legacy_sidecar_posture":legacy_sidecar_posture,
                    "retrieval_policy_id": CANONICAL_MEMORY_RETRIEVAL_POLICY_ID,
                    "semantic_retrieval_posture": semantic_retrieval_posture,
                    "semantic_embedder_identity_digest": semantic_identity_digest,
                    "semantic_selection_digest": semantic_selection_digest,
                    "record_validation_decisions": record_validation_decisions})}
    def open_memory_root(self, *, prepare_for_write: bool = False) -> int:
        """Open and verify the shared user-memory root without following links."""
        if os.name != "posix":
            raise PermissionError("canonical_memory_atomic_publication_unsupported_platform")
        nofollow = getattr(os, "O_NOFOLLOW", None)
        directory = getattr(os, "O_DIRECTORY", None)
        if (nofollow is None or directory is None or os.open not in os.supports_dir_fd
                or (prepare_for_write and os.mkdir not in os.supports_dir_fd)):
            raise PermissionError("canonical_memory_safe_publication_unavailable")
        absolute = Path(os.path.abspath(self.root))
        descriptor = os.open(os.sep, os.O_RDONLY | directory)
        try:
            for component in absolute.parts[1:]:
                if component in {"", ".", ".."}:
                    raise PermissionError("canonical_memory_path_component_invalid")
                try:
                    child = os.open(component, os.O_RDONLY | directory | nofollow,
                        dir_fd=descriptor)
                except FileNotFoundError:
                    if not prepare_for_write:
                        raise
                    try:
                        os.mkdir(component, mode=0o700, dir_fd=descriptor)
                    except FileExistsError:
                        pass
                    else:
                        os.fsync(descriptor)
                    child = os.open(component, os.O_RDONLY | directory | nofollow,
                        dir_fd=descriptor)
                metadata = os.fstat(child)
                if not stat.S_ISDIR(metadata.st_mode):
                    os.close(child)
                    raise PermissionError("canonical_memory_root_not_directory")
                os.close(descriptor)
                descriptor = child
            metadata = os.fstat(descriptor)
            if (not stat.S_ISDIR(metadata.st_mode)
                    or metadata.st_uid != os.geteuid()):
                raise PermissionError("canonical_memory_root_owner_invalid")
            if stat.S_IMODE(metadata.st_mode) & 0o077:
                if not prepare_for_write:
                    raise PermissionError("canonical_memory_root_permissions_invalid")
                os.fchmod(descriptor, 0o700)
                metadata = os.fstat(descriptor)
                if stat.S_IMODE(metadata.st_mode) & 0o077:
                    raise PermissionError("canonical_memory_root_permissions_invalid")
            identity = (metadata.st_dev, metadata.st_ino)
            root_key = str(absolute)
            with _PROCESS_MEMORY_ROOT_IDENTITIES_LOCK:
                expected_identity = _PROCESS_MEMORY_ROOT_IDENTITIES.get(root_key)
                if expected_identity is None:
                    if len(_PROCESS_MEMORY_ROOT_IDENTITIES) >= _PROCESS_MEMORY_ROOT_IDENTITY_LIMIT:
                        raise PermissionError("canonical_memory_root_identity_bound_exceeded")
                    _PROCESS_MEMORY_ROOT_IDENTITIES[root_key] = identity
                elif expected_identity != identity:
                    raise PermissionError("canonical_memory_root_identity_changed")
            return descriptor
        except Exception:
            os.close(descriptor)
            raise

    def root_filesystem_binding_digest(self) -> str:
        descriptor = self.open_memory_root()
        try:
            metadata = os.fstat(descriptor)
            return digest({"device": metadata.st_dev, "inode": metadata.st_ino})
        finally:
            os.close(descriptor)

    @staticmethod
    def root_filesystem_binding_digest_from_raw_directory(directory_fd: int) -> str:
        """Bind to the verified raw directory's actual parent, not a reopened path."""
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open("..", flags, dir_fd=directory_fd)
        try:
            metadata = os.fstat(descriptor)
            if (not stat.S_ISDIR(metadata.st_mode)
                    or metadata.st_uid != os.geteuid()
                    or stat.S_IMODE(metadata.st_mode) & 0o077):
                raise PermissionError("canonical_memory_root_identity_custody_invalid")
            return digest({"device": metadata.st_dev, "inode": metadata.st_ino})
        finally:
            os.close(descriptor)

    def open_raw_directory(self, *, prepare_for_write: bool = False) -> int:
        """Open the raw subtree relative to a verified private memory root."""
        if os.name != "posix":
            raise PermissionError("canonical_memory_atomic_publication_unsupported_platform")
        nofollow = getattr(os, "O_NOFOLLOW", None)
        directory = getattr(os, "O_DIRECTORY", None)
        if (nofollow is None or directory is None
                or os.open not in os.supports_dir_fd
                or os.link not in os.supports_dir_fd
                or os.unlink not in os.supports_dir_fd):
            raise PermissionError("canonical_memory_safe_publication_unavailable")
        root_fd = self.open_memory_root(prepare_for_write=prepare_for_write)
        try:
            if prepare_for_write:
                try:
                    os.mkdir("raw", mode=0o700, dir_fd=root_fd)
                except FileExistsError:
                    pass
                else:
                    os.fsync(root_fd)
            descriptor = os.open("raw", os.O_RDONLY | directory | nofollow,
                dir_fd=root_fd)
            try:
                metadata = os.fstat(descriptor)
                if (not stat.S_ISDIR(metadata.st_mode)
                        or metadata.st_uid != os.geteuid()):
                    raise PermissionError("canonical_memory_raw_root_owner_invalid")
                if stat.S_IMODE(metadata.st_mode) & 0o077:
                    if not prepare_for_write:
                        raise PermissionError("canonical_memory_raw_root_permissions_invalid")
                    os.fchmod(descriptor, 0o700)
                    metadata = os.fstat(descriptor)
                    if stat.S_IMODE(metadata.st_mode) & 0o077:
                        raise PermissionError("canonical_memory_raw_root_permissions_invalid")
                return descriptor
            except Exception:
                os.close(descriptor)
                raise
        finally:
            os.close(root_fd)
class AdmittedRetentionWriter:
    """Terminal executor validates admission evidence but never decides admission."""
    def __init__(self, store: CanonicalMemoryStore,
                 admission_gate: ExplicitRetentionAdmissionGate | None = None) -> None:
        self.store = store
        self.admission_gate = admission_gate or ExplicitRetentionAdmissionGate()
    def verify_committed_artifact(self, receipt: Mapping[str, Any],
                                  source_turn: Mapping[str, Any],
                                  session_id: str) -> dict[str, Any]:
        """Verify the exact stored fragment without replaying admission or writes.

        The deterministic gate decision is recomputed from the artifact-bound
        candidate. This does not attest that the original gate invocation ran.
        """
        if (not isinstance(session_id, str) or not session_id
                or source_turn.get("role") != "user"
                or not isinstance(source_turn.get("turn_id"), str)
                or not isinstance(source_turn.get("text"), str)
                or not isinstance(source_turn.get("text_digest"), str)
                or digest({"text": source_turn.get("text")}) != source_turn.get("text_digest")):
            return {"artifact_status": "unverified", "reason_code": "source_turn_invalid",
                    "admission_status": "not_independently_recoverable", "write_replayed": False}
        operation = "retain:" + session_id + ":" + source_turn["turn_id"]
        expected_id = "memory-" + hashlib.sha256(operation.encode()).hexdigest()[:24]
        try:
            correction_targets = _correction_targets_from_turn(source_turn)
        except ValueError:
            return {"artifact_status": "conflict",
                "reason_code": "source_correction_targets_invalid",
                "admission_status": "not_independently_recoverable",
                "write_replayed": False}
        legacy_fields = {"status", "memory_id", "source_session_id", "source_turn_id",
            "source_text_digest", "admission_receipt_digest", "execution_operation_id",
            "canonical_stored_record_digest", "target_root_identity", "index_update_result"}
        path_binding_fields = {"status", "memory_id", "source_session_id", "source_turn_id",
            "source_text_digest", "admission_receipt_digest", "execution_operation_id",
            "canonical_stored_record_digest", "target_root_path_binding_digest",
            "target_root_path_binding_scope", "index_update_result"}
        filesystem_binding_fields = path_binding_fields | {
            "target_root_filesystem_binding_digest", "target_root_filesystem_binding_scope"}
        if not isinstance(receipt, Mapping):
            return {"artifact_status": "conflict", "reason_code": "stored_receipt_binding_invalid",
                    "admission_status": "not_independently_recoverable", "write_replayed": False}
        legacy_path_binding = set(receipt) == legacy_fields
        path_binding_value = (receipt.get("target_root_identity") if legacy_path_binding
            else receipt.get("target_root_path_binding_digest"))
        binding_scope = ("legacy_target_root_identity_path_digest" if legacy_path_binding
            else receipt.get("target_root_path_binding_scope"))
        receipt_digest = receipt.get("admission_receipt_digest")
        filesystem_binding = set(receipt) == filesystem_binding_fields
        if (set(receipt) not in (legacy_fields, path_binding_fields, filesystem_binding_fields)
                or (not legacy_path_binding and binding_scope != ROOT_PATH_BINDING_SCOPE)
                or (filesystem_binding and receipt.get("target_root_filesystem_binding_scope")
                    != ROOT_FILESYSTEM_BINDING_SCOPE)
                or receipt.get("status") != "memory_retention_committed"
                or receipt.get("memory_id") != expected_id
                or receipt.get("source_session_id") != session_id
                or receipt.get("source_turn_id") != source_turn["turn_id"]
                or receipt.get("source_text_digest") != source_turn["text_digest"]
                or receipt.get("execution_operation_id") != operation
                or path_binding_value != configured_root_path_binding_digest(self.store.root)
                or receipt.get("index_update_result") != "raw_fragment_available"
                or not isinstance(receipt_digest, str)
                or len(receipt_digest) != 64
                or any(char not in "0123456789abcdef" for char in receipt_digest)):
            return {"artifact_status": "conflict", "reason_code": "stored_receipt_binding_invalid",
                    "admission_status": "not_independently_recoverable", "write_replayed": False}
        root_filesystem_identity = None
        if filesystem_binding:
            claimed_root_identity = receipt.get("target_root_filesystem_binding_digest")
            if (not isinstance(claimed_root_identity, str) or len(claimed_root_identity) != 64
                    or any(char not in "0123456789abcdef" for char in claimed_root_identity)):
                return {"artifact_status": "conflict",
                    "reason_code": "target_root_filesystem_identity_invalid",
                    "admission_status": "not_independently_recoverable", "write_replayed": False}
            if os.name != "posix":
                return {"artifact_status": "unavailable",
                    "reason_code": "target_root_filesystem_identity_platform_unavailable",
                    "admission_status": "not_independently_recoverable", "write_replayed": False}
            root_filesystem_identity = claimed_root_identity
        stored_digest = receipt.get("canonical_stored_record_digest")
        if (not isinstance(stored_digest, str) or len(stored_digest) != 64
                or any(char not in "0123456789abcdef" for char in stored_digest)):
            return {"artifact_status": "conflict", "reason_code": "stored_record_digest_invalid",
                    "admission_status": "not_independently_recoverable", "write_replayed": False}
        path = self.store.raw / (expected_id + ".json")
        directory_fd: int | None = None
        observed_root_identity: str | None = None
        try:
            if os.name == "posix":
                directory_fd = self.store.open_raw_directory()
                observed_root_identity = (
                    self.store.root_filesystem_binding_digest_from_raw_directory(directory_fd))
                if filesystem_binding:
                    if observed_root_identity != root_filesystem_identity:
                        return {"artifact_status": "conflict",
                            "reason_code": "target_root_filesystem_identity_changed",
                            "admission_status": "not_independently_recoverable",
                            "write_replayed": False}
                record = self._read_raw_record(directory_fd, expected_id + ".json")
                if record is None:
                    return {"artifact_status": "unavailable", "reason_code": "artifact_missing",
                            "admission_status": "not_independently_recoverable",
                            "write_replayed": False}
                raw = (json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
            else:
                from .windows_handle_custody import verify_explicit_directory
                verify_explicit_directory(self.store.root, require_private_acl=True)
                verify_explicit_directory(self.store.raw, require_private_acl=True)
                raw = read_explicit_file(path, max_bytes=MAX_RETENTION_RECORD_BYTES,
                    require_private_acl=True)
                record = _strict_json_loads(raw.decode("utf-8"))
        except WindowsHandleCustodyError as exc:
            reason = ("artifact_missing" if exc.args == ("explicit_file_missing",)
                      else "artifact_custody_unavailable")
            return {"artifact_status": "unavailable", "reason_code": reason,
                    "admission_status": "not_independently_recoverable", "write_replayed": False}
        except (UnicodeError, ValueError, RecursionError):
            return {"artifact_status": "conflict", "reason_code": "artifact_malformed",
                    "admission_status": "not_independently_recoverable",
                    "write_replayed": False}
        except (OSError, PermissionError):
            return {"artifact_status": "unavailable", "reason_code": "artifact_custody_unavailable",
                    "admission_status": "not_independently_recoverable", "write_replayed": False}
        finally:
            if directory_fd is not None:
                os.close(directory_fd)
        if not isinstance(record, dict):
            return {"artifact_status": "conflict", "reason_code": "artifact_malformed",
                    "admission_status": "not_independently_recoverable", "write_replayed": False}
        fields = {"id", "text", "text_digest", "timestamp", "source", "category",
                  "tags", "importance", "meta"}
        meta = record.get("meta") if isinstance(record, dict) else None
        base_meta_fields = {"session_id", "turn_id", "request_id", "operation_id",
                            "admission_receipt_digest"}
        correction_meta_fields = base_meta_fields | {
            "correction_schema", "correction_targets"}
        filesystem_meta_fields = base_meta_fields | {
            "memory_root_filesystem_binding_digest", "memory_root_filesystem_binding_scope"}
        correction_filesystem_meta_fields = correction_meta_fields | {
            "memory_root_filesystem_binding_digest", "memory_root_filesystem_binding_scope"}
        record_targets = (meta.get("correction_targets")
            if isinstance(meta, Mapping) else None)
        record_meta: Mapping[str, Any] = meta if isinstance(meta, Mapping) else {}
        try:
            validated_record_targets = _validated_correction_targets(record_targets)
        except ValueError:
            validated_record_targets = []
        correction_record_valid = (
            (not correction_targets and set(meta or {}) in (
                base_meta_fields, filesystem_meta_fields))
            or (bool(correction_targets)
                and set(meta or {}) in (correction_meta_fields,
                    correction_filesystem_meta_fields)
                and record_meta.get("correction_schema")
                    == "sentientos.canonical_memory_correction:v1"
                and validated_record_targets == correction_targets))
        timestamp_valid = math.isfinite(_memory_record_timestamp(record))
        if (not isinstance(record, dict) or set(record) != fields
                or record.get("id") != expected_id
                or record.get("text") != source_turn["text"]
                or record.get("text_digest") != source_turn["text_digest"]
                or record.get("source") != "conversation_user_turn"
                or record.get("category") != "event"
                or record.get("tags") != ["explicit-retention"]
                or type(record.get("importance")) is not float
                or record.get("importance") != 1.0
                or not isinstance(meta, dict)
                or not correction_record_valid
                or meta.get("session_id") != session_id
                or meta.get("turn_id") != source_turn["turn_id"]
                or not isinstance(meta.get("request_id"), str)
                or not re.fullmatch(r"retain-request-[0-9a-f]{24}", meta.get("request_id", ""))
                or meta.get("operation_id") != operation
                or meta.get("admission_receipt_digest") != receipt_digest
                or not timestamp_valid or digest(record) != stored_digest):
            return {"artifact_status": "conflict", "reason_code": "stored_artifact_binding_invalid",
                    "admission_status": "not_independently_recoverable", "write_replayed": False}
        has_record_root_binding = set(meta) in (
            filesystem_meta_fields, correction_filesystem_meta_fields)
        if has_record_root_binding != filesystem_binding:
            return {"artifact_status": "conflict",
                "reason_code": "target_root_filesystem_binding_not_record_bound",
                "admission_status": "not_independently_recoverable", "write_replayed": False}
        if has_record_root_binding and (
                os.name != "posix"
                or meta.get("memory_root_filesystem_binding_scope")
                    != ROOT_FILESYSTEM_BINDING_SCOPE
                or not isinstance(meta.get("memory_root_filesystem_binding_digest"), str)
                or meta.get("memory_root_filesystem_binding_digest")
                    != receipt.get("target_root_filesystem_binding_digest")
                or observed_root_identity
                    != meta.get("memory_root_filesystem_binding_digest")):
            return {"artifact_status": "conflict",
                "reason_code": "target_root_filesystem_identity_changed",
                "admission_status": "not_independently_recoverable", "write_replayed": False}
        if source_turn.get("retention_state") not in {"requested", "retained"}:
            return {"artifact_status": "verified", "memory_id": expected_id,
                    "record_digest": stored_digest,
                    "admission_status": "not_independently_recoverable",
                    "reason_code": "explicit_request_state_not_recoverable",
                    "cross_restart_root_identity": (
                        "device_inode_rechecked_not_external_issuer" if filesystem_binding
                        else "not_established"),
                    "root_path_binding_scope": binding_scope,
                    "write_replayed": False}
        candidate = {"candidate_type": CANDIDATE_TYPE, "session_id": session_id,
            "source_turn_id": source_turn["turn_id"], "source_role": "user",
            "source_text_digest": source_turn["text_digest"], "explicitly_requested": True,
            "request_id": meta["request_id"], "operation_id": operation}
        if correction_targets:
            candidate["correction_targets"] = correction_targets
        admission = self.admission_gate.decide(candidate)
        if (admission.decision != "retention_admitted"
                or admission.candidate_digest != digest(candidate)
                or admission.receipt_digest != receipt_digest):
            return {"artifact_status": "verified", "memory_id": expected_id,
                    "record_digest": stored_digest, "admission_status": "conflict",
                    "reason_code": "admission_digest_policy_mismatch",
                    "cross_restart_root_identity": (
                        "device_inode_rechecked_not_external_issuer" if filesystem_binding
                        else "not_established"),
                    "root_path_binding_scope": binding_scope,
                    "write_replayed": False}
        return {"artifact_status": "verified", "memory_id": expected_id,
                "record_digest": stored_digest,
                "admission_status": "policy_recomputed_not_execution_attested",
                "admission_receipt_digest": receipt_digest,
                "cross_restart_root_identity": (
                    "device_inode_rechecked_not_external_issuer" if filesystem_binding
                    else "not_established"),
                "root_path_binding_scope": binding_scope,
                "write_replayed": False}

    def recover_existing_artifact(self, source_turn: Mapping[str, Any],
                                  session_id: str) -> dict[str, Any]:
        """Verify a commit or finish linking its exact prior stage.

        Recovery never reconstructs the record payload or replays inference. It
        recomputes the deterministic admission policy only as a binding check.
        """
        if (not isinstance(session_id, str) or not session_id
                or source_turn.get("retention_state") != "requested"
                or source_turn.get("role") != "user"
                or not isinstance(source_turn.get("turn_id"), str)
                or not isinstance(source_turn.get("text"), str)
                or not isinstance(source_turn.get("text_digest"), str)
                or digest({"text": source_turn.get("text")}) != source_turn.get("text_digest")):
            return {"artifact_status": "unverified", "reason_code": "source_turn_invalid",
                    "admission_status": "not_independently_recoverable",
                    "write_replayed": False}
        operation = "retain:" + session_id + ":" + source_turn["turn_id"]
        memory_id = "memory-" + hashlib.sha256(operation.encode()).hexdigest()[:24]
        try:
            correction_targets = _correction_targets_from_turn(source_turn)
        except ValueError:
            return {"artifact_status": "conflict",
                "reason_code": "source_correction_targets_invalid",
                "admission_status": "not_independently_recoverable",
                "write_replayed": False}
        staged_artifact_published = False
        observed_root_identity: str | None = None
        if os.name == "nt":
            try:
                raw = read_explicit_file(self.store.raw / (memory_id + ".json"),
                    max_bytes=MAX_RETENTION_RECORD_BYTES)
                record = _strict_json_loads(raw.decode("utf-8"))
            except WindowsHandleCustodyError as exc:
                reason = ("artifact_missing" if exc.args == ("explicit_file_missing",)
                          else "artifact_custody_unavailable")
                return {"artifact_status": "unavailable", "reason_code": reason,
                        "admission_status": "not_independently_recoverable",
                        "write_replayed": False}
            except (UnicodeError, ValueError, RecursionError):
                return {"artifact_status": "conflict", "reason_code": "artifact_malformed",
                        "admission_status": "not_independently_recoverable",
                        "write_replayed": False}
        else:
            directory_fd: int | None = None
            try:
                directory_fd = self._open_raw_directory()
                observed_root_identity = (
                    self.store.root_filesystem_binding_digest_from_raw_directory(directory_fd))
                record = self._read_raw_record(directory_fd, memory_id + ".json",
                    max_links=2)
                if record is None:
                    temporary_name = ".memory-" + memory_id + ".tmp"
                    staged = self._read_raw_record(directory_fd, temporary_name)
                    if staged is None:
                        return {"artifact_status": "unavailable",
                                "reason_code": "artifact_missing",
                                "admission_status": "not_independently_recoverable",
                                "write_replayed": False}
                    staged_meta = staged.get("meta")
                    staged_request_id = (
                        staged_meta.get("request_id")
                        if isinstance(staged_meta, Mapping) else None
                    )
                    if (not isinstance(staged_request_id, str)
                            or not re.fullmatch(
                                r"retain-request-[0-9a-f]{24}", staged_request_id)):
                        return {"artifact_status": "conflict",
                                "reason_code": "staged_request_identity_invalid",
                                "admission_status": "not_independently_recoverable",
                                "write_replayed": False}
                    candidate = {
                        "candidate_type": CANDIDATE_TYPE,
                        "session_id": session_id,
                        "source_turn_id": source_turn["turn_id"],
                        "source_role": "user",
                        "source_text_digest": source_turn["text_digest"],
                        "explicitly_requested": True,
                        "request_id": staged_request_id,
                        "operation_id": operation,
                    }
                    if correction_targets:
                        candidate["correction_targets"] = correction_targets
                    admission = self.admission_gate.decide(candidate)
                    expected_meta = {"session_id": session_id,
                        "turn_id": source_turn["turn_id"],
                        "request_id": candidate["request_id"],
                        "operation_id": operation,
                        "admission_receipt_digest": admission.receipt_digest}
                    if correction_targets:
                        expected_meta.update({
                            "correction_schema": "sentientos.canonical_memory_correction:v1",
                            "correction_targets": correction_targets})
                    expected_record = {
                        "id": memory_id, "text": source_turn["text"],
                        "text_digest": source_turn["text_digest"],
                        "timestamp": staged.get("timestamp"),
                        "source": "conversation_user_turn", "category": "event",
                        "tags": ["explicit-retention"], "importance": 1.0,
                        "meta": expected_meta,
                    }
                    if (admission.decision != "retention_admitted"
                            or not self._same_operation_record(staged, expected_record)):
                        return {"artifact_status": "conflict",
                                "reason_code": "staged_artifact_binding_invalid",
                                "admission_status": "not_independently_recoverable",
                                "write_replayed": False}
                    try:
                        os.link(temporary_name, memory_id + ".json",
                            src_dir_fd=directory_fd, dst_dir_fd=directory_fd,
                            follow_symlinks=False)
                    except FileExistsError:
                        return {"artifact_status": "conflict",
                                "reason_code": "artifact_appeared_during_recovery",
                                "admission_status": "not_independently_recoverable",
                                "write_replayed": False}
                    os.fsync(directory_fd)
                    record = self._read_raw_record(directory_fd,
                        memory_id + ".json", max_links=2)
                    if (record is None
                            or not self._same_operation_record(record, expected_record)):
                        return {"artifact_status": "conflict",
                                "reason_code": "staged_artifact_publication_mismatch",
                                "admission_status": "not_independently_recoverable",
                                "write_replayed": False}
                    staged_artifact_published = True
                metadata = os.stat(memory_id + ".json", dir_fd=directory_fd,
                    follow_symlinks=False)
                if metadata.st_nlink == 2:
                    matching_temporaries: list[str] = []
                    with os.scandir(directory_fd) as entries:
                        for index, entry in enumerate(entries):
                            if index >= MAX_MEMORY_SCAN_ENTRIES:
                                return {"artifact_status": "conflict",
                                    "reason_code": "artifact_recovery_scan_bound_exceeded",
                                    "admission_status": "not_independently_recoverable",
                                    "write_replayed": False}
                            if (entry.name.startswith(".memory-")
                                    and entry.name.endswith(".tmp")):
                                item = entry.stat(follow_symlinks=False)
                                if (item.st_dev == metadata.st_dev
                                        and item.st_ino == metadata.st_ino):
                                    matching_temporaries.append(entry.name)
                    if len(matching_temporaries) != 1:
                        return {"artifact_status": "conflict",
                            "reason_code": "artifact_linked_temporary_unresolved",
                            "admission_status": "not_independently_recoverable",
                            "write_replayed": False}
                    temporary = self._read_raw_record(directory_fd,
                        matching_temporaries[0], max_links=2)
                    if temporary != record:
                        return {"artifact_status": "conflict",
                            "reason_code": "artifact_temporary_content_mismatch",
                            "admission_status": "not_independently_recoverable",
                            "write_replayed": False}
                    os.unlink(matching_temporaries[0], dir_fd=directory_fd)
                    os.fsync(directory_fd)
                    record = self._read_raw_record(directory_fd, memory_id + ".json")
                    if record is None:
                        return {"artifact_status": "unavailable",
                            "reason_code": "artifact_missing_after_reconciliation",
                            "admission_status": "not_independently_recoverable",
                            "write_replayed": False}
                elif metadata.st_nlink != 1:
                    return {"artifact_status": "conflict",
                        "reason_code": "artifact_link_count_invalid",
                        "admission_status": "not_independently_recoverable",
                        "write_replayed": False}
                raw = (json.dumps(record, sort_keys=True, ensure_ascii=False)
                    + "\n").encode("utf-8")
            except FileNotFoundError:
                return {"artifact_status": "unavailable", "reason_code": "artifact_missing",
                        "admission_status": "not_independently_recoverable",
                        "write_replayed": False}
            except (OSError, PermissionError, WindowsHandleCustodyError):
                return {"artifact_status": "unavailable",
                    "reason_code": "artifact_custody_unavailable",
                    "admission_status": "not_independently_recoverable",
                    "write_replayed": False}
            finally:
                if directory_fd is not None:
                    os.close(directory_fd)
        if (not isinstance(record, dict)
                or raw != (json.dumps(record, sort_keys=True, ensure_ascii=False)
                    + "\n").encode("utf-8")
                or not isinstance(record.get("meta"), Mapping)):
            return {"artifact_status": "conflict", "reason_code": "artifact_noncanonical",
                    "admission_status": "not_independently_recoverable",
                    "write_replayed": False}
        meta = record["meta"]
        base_meta_fields = {"session_id", "turn_id", "request_id", "operation_id",
            "admission_receipt_digest"}
        correction_meta_fields = base_meta_fields | {
            "correction_schema", "correction_targets"}
        filesystem_meta_fields = base_meta_fields | {
            "memory_root_filesystem_binding_digest", "memory_root_filesystem_binding_scope"}
        correction_filesystem_meta_fields = correction_meta_fields | {
            "memory_root_filesystem_binding_digest", "memory_root_filesystem_binding_scope"}
        has_correction_targets = bool(correction_targets)
        expected_meta_shapes = ((correction_meta_fields, correction_filesystem_meta_fields)
            if has_correction_targets else (base_meta_fields, filesystem_meta_fields))
        has_record_root_binding = set(meta) in (
            filesystem_meta_fields, correction_filesystem_meta_fields)
        if (set(meta) not in expected_meta_shapes
                or (has_correction_targets and (
                    meta.get("correction_schema")
                        != "sentientos.canonical_memory_correction:v1"
                    or meta.get("correction_targets") != correction_targets))):
            return {"artifact_status": "conflict",
                "reason_code": "stored_artifact_metadata_shape_invalid",
                "admission_status": "not_independently_recoverable", "write_replayed": False}
        if has_record_root_binding and (
                os.name != "posix"
                or meta.get("memory_root_filesystem_binding_scope")
                    != ROOT_FILESYSTEM_BINDING_SCOPE
                or not isinstance(meta.get("memory_root_filesystem_binding_digest"), str)
                or observed_root_identity != meta.get("memory_root_filesystem_binding_digest")):
            return {"artifact_status": "conflict",
                "reason_code": "target_root_filesystem_identity_changed",
                "admission_status": "not_independently_recoverable", "write_replayed": False}
        receipt = {
            "status": "memory_retention_committed", "memory_id": memory_id,
            "source_session_id": session_id, "source_turn_id": source_turn["turn_id"],
            "source_text_digest": source_turn["text_digest"],
            "admission_receipt_digest": record["meta"].get("admission_receipt_digest"),
            "execution_operation_id": operation,
            "canonical_stored_record_digest": digest(record),
            "target_root_path_binding_digest": configured_root_path_binding_digest(self.store.root),
            "target_root_path_binding_scope": ROOT_PATH_BINDING_SCOPE,
            **_filesystem_receipt_binding(record),
            "index_update_result": "raw_fragment_available",
        }
        verification = self.verify_committed_artifact(receipt, source_turn, session_id)
        if (verification.get("artifact_status") == "verified"
                and verification.get("admission_status")
                    == "policy_recomputed_not_execution_attested"):
            return {**verification, "receipt": receipt,
                    "staged_artifact_published": staged_artifact_published}
        return verification

    def _open_raw_directory(self, *, prepare_for_write: bool = False) -> int:
        return self.store.open_raw_directory(prepare_for_write=prepare_for_write)

    def _read_raw_record(self, directory_fd: int, name: str, *,
                         max_links: int = 1) -> dict[str, Any] | None:
        descriptor: int | None = None
        try:
            descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW
                | getattr(os, "O_NONBLOCK", 0), dir_fd=directory_fd)
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise PermissionError("canonical_memory_existing_artifact_unavailable") from exc
        try:
            before = os.fstat(descriptor)
            if (not stat.S_ISREG(before.st_mode) or before.st_nlink < 1
                    or before.st_nlink > max_links
                    or before.st_uid != os.geteuid()
                    or stat.S_IMODE(before.st_mode) & 0o077
                    or before.st_size > MAX_RETENTION_RECORD_BYTES):
                raise PermissionError("canonical_memory_existing_artifact_custody_invalid")
            chunks: list[bytes] = []
            remaining = MAX_RETENTION_RECORD_BYTES + 1
            while remaining:
                chunk = os.read(descriptor, min(65_536, remaining))
                if not chunk:
                    break
                chunks.append(chunk)
                remaining -= len(chunk)
            raw = b"".join(chunks)
            after = os.fstat(descriptor)
            if (len(raw) > MAX_RETENTION_RECORD_BYTES or len(raw) != before.st_size
                    or after.st_size != before.st_size
                    or after.st_nlink != before.st_nlink
                    or after.st_mtime_ns != before.st_mtime_ns
                    or after.st_ctime_ns != before.st_ctime_ns
                    or after.st_dev != before.st_dev or after.st_ino != before.st_ino):
                raise PermissionError("canonical_memory_existing_artifact_changed")
            try:
                value = _strict_json_loads(raw.decode("utf-8"))
            except (UnicodeError, ValueError, RecursionError) as exc:
                raise PermissionError("canonical_memory_existing_artifact_malformed") from exc
            if (not isinstance(value, dict)
                    or raw != (json.dumps(value, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")):
                raise PermissionError("canonical_memory_existing_artifact_noncanonical")
            return value
        finally:
            os.close(descriptor)

    @staticmethod
    def _same_operation_record(existing: Mapping[str, Any],
                               proposed: Mapping[str, Any]) -> bool:
        fields = {"id", "text", "text_digest", "timestamp", "source", "category",
                  "tags", "importance", "meta"}
        base_meta_fields = {"session_id", "turn_id", "request_id", "operation_id",
            "admission_receipt_digest"}
        correction_meta_fields = base_meta_fields | {
            "correction_schema", "correction_targets"}
        filesystem_meta_fields = base_meta_fields | {
            "memory_root_filesystem_binding_digest", "memory_root_filesystem_binding_scope"}
        correction_filesystem_meta_fields = correction_meta_fields | {
            "memory_root_filesystem_binding_digest", "memory_root_filesystem_binding_scope"}
        existing_meta, proposed_meta = existing.get("meta"), proposed.get("meta")
        allowed_meta_fields = (base_meta_fields, correction_meta_fields,
            filesystem_meta_fields, correction_filesystem_meta_fields)
        if (set(existing) != fields or set(proposed) != fields
                or any(existing.get(key) != proposed.get(key)
                    for key in fields - {"timestamp", "meta"})
                or not isinstance(existing_meta, Mapping)
                or not isinstance(proposed_meta, Mapping)
                or set(existing_meta) not in allowed_meta_fields
                or set(proposed_meta) not in allowed_meta_fields
                or any(existing_meta.get(key) != proposed_meta.get(key)
                    for key in base_meta_fields)
                or any(existing_meta.get(key) != proposed_meta.get(key)
                    for key in {"correction_schema", "correction_targets"}
                    if key in existing_meta or key in proposed_meta)
                or ("memory_root_filesystem_binding_digest" in existing_meta
                    and "memory_root_filesystem_binding_digest" in proposed_meta
                    and any(existing_meta.get(key) != proposed_meta.get(key)
                        for key in {"memory_root_filesystem_binding_digest",
                            "memory_root_filesystem_binding_scope"}))):
            return False
        return math.isfinite(_memory_record_timestamp(existing))

    def execute(self, candidate: Mapping[str, Any], admission: RetentionAdmission,
                source_turn: Mapping[str, Any]) -> dict[str, Any]:
        expected_candidate_fields = {"candidate_type", "session_id", "source_turn_id",
            "source_role", "source_text_digest", "explicitly_requested", "request_id",
            "operation_id"}
        correction_candidate_fields = expected_candidate_fields | {"correction_targets"}
        if (not isinstance(candidate, Mapping)
                or set(candidate) not in (expected_candidate_fields,
                    correction_candidate_fields)
                or candidate.get("candidate_type") != CANDIDATE_TYPE
                or candidate.get("source_role") != "user"
                or candidate.get("explicitly_requested") is not True
                or not isinstance(candidate.get("session_id"), str)
                or not candidate.get("session_id")
                or candidate.get("source_turn_id") != source_turn.get("turn_id")
                or candidate.get("source_text_digest") != source_turn.get("text_digest")
                or not isinstance(candidate.get("request_id"), str)
                or not re.fullmatch(r"retain-request-[0-9a-f]{24}",
                    candidate.get("request_id", ""))):
            raise PermissionError("invalid_retention_candidate")
        operation = "retain:" + candidate["session_id"] + ":" + candidate["source_turn_id"]
        if candidate.get("operation_id") != operation:
            raise PermissionError("retention_operation_binding_invalid")
        if (source_turn.get("role") != "user"
                or source_turn.get("retention_state") != "requested"
                or not isinstance(source_turn.get("text"), str)
                or not isinstance(source_turn.get("text_digest"), str)
                or digest({"text": source_turn.get("text")})
                    != source_turn.get("text_digest")):
            raise PermissionError("source_text_mismatch")
        try:
            correction_targets = _validated_correction_targets(
                candidate.get("correction_targets", ()), allow_empty=True)
            source_targets = _correction_targets_from_turn(source_turn)
        except ValueError as exc:
            raise PermissionError("invalid_memory_correction_targets") from exc
        if correction_targets != source_targets:
            raise PermissionError("memory_correction_source_binding_mismatch")
        if correction_targets:
            new_memory_id = "memory-" + hashlib.sha256(operation.encode()).hexdigest()[:24]
            if any(target["memory_id"] == new_memory_id for target in correction_targets):
                raise PermissionError("memory_correction_self_reference")
            existing_records, posture = self.store._records()
            existing_by_id = {record.get("id"): record for record in existing_records
                if isinstance(record.get("id"), str)}
            if posture != "complete" or any(
                    not isinstance(existing_by_id.get(target["memory_id"]), Mapping)
                    or digest(existing_by_id[target["memory_id"]])
                        != target["memory_record_digest"]
                    or existing_by_id[target["memory_id"]].get("source")
                        != "conversation_user_turn"
                    for target in correction_targets):
                raise PermissionError("memory_correction_target_unverified")
        expected_admission = self.admission_gate.decide(candidate)
        if admission != expected_admission or admission.decision != "retention_admitted":
            raise PermissionError("valid_admission_evidence_required")
        memory_id = "memory-" + hashlib.sha256(operation.encode()).hexdigest()[:24]
        record_meta: dict[str, Any] = {
            "session_id": candidate["session_id"],
            "turn_id": candidate["source_turn_id"],
            "request_id": candidate["request_id"], "operation_id": operation,
            "admission_receipt_digest": admission.receipt_digest}
        if correction_targets:
            record_meta.update({"correction_schema":
                    "sentientos.canonical_memory_correction:v1",
                "correction_targets": correction_targets})
        record = {
            "id": memory_id, "text": source_turn["text"],
            "text_digest": source_turn["text_digest"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": "conversation_user_turn", "category": "event",
            "tags": ["explicit-retention"], "importance": 1.0,
            "meta": record_meta,
        }
        directory_fd = self._open_raw_directory(prepare_for_write=True)
        temporary_name = ".memory-" + memory_id + ".tmp"
        temporary_fd: int | None = None
        temporary_created = False
        try:
            root_identity = self.store.root_filesystem_binding_digest_from_raw_directory(directory_fd)
            record["meta"].update({
                "memory_root_filesystem_binding_digest": root_identity,
                "memory_root_filesystem_binding_scope": ROOT_FILESYSTEM_BINDING_SCOPE,
            })
            encoded = (json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
            existing = self._read_raw_record(directory_fd, memory_id + ".json")
            if existing is not None:
                if not self._same_operation_record(existing, record):
                    raise PermissionError("operation_replay_mismatch")
                record = existing
            else:
                flags = (os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
                    | getattr(os, "O_CLOEXEC", 0))
                temporary_fd = os.open(temporary_name, flags, 0o600, dir_fd=directory_fd)
                temporary_created = True
                view = memoryview(encoded)
                while view:
                    written = os.write(temporary_fd, view)
                    if written <= 0:
                        raise OSError("short_canonical_memory_artifact_write")
                    view = view[written:]
                os.fsync(temporary_fd)
                try:
                    os.link(temporary_name, memory_id + ".json",
                        src_dir_fd=directory_fd, dst_dir_fd=directory_fd,
                        follow_symlinks=False)
                except FileExistsError:
                    existing = self._read_raw_record(directory_fd, memory_id + ".json")
                    if (existing is None
                            or not self._same_operation_record(existing, record)):
                        raise PermissionError("operation_replay_mismatch")
                    record = existing
                else:
                    os.fsync(directory_fd)
        finally:
            if temporary_fd is not None:
                os.close(temporary_fd)
            try:
                if temporary_created:
                    os.unlink(temporary_name, dir_fd=directory_fd)
                    os.fsync(directory_fd)
            except FileNotFoundError:
                pass
            finally:
                os.close(directory_fd)
        receipt = {
            "status": "memory_retention_committed", "memory_id": memory_id,
            "source_session_id": candidate["session_id"],
            "source_turn_id": candidate["source_turn_id"],
            "source_text_digest": candidate["source_text_digest"],
            "admission_receipt_digest": admission.receipt_digest,
            "execution_operation_id": operation,
            "canonical_stored_record_digest": digest(record),
            "target_root_path_binding_digest": configured_root_path_binding_digest(self.store.root),
            "target_root_path_binding_scope": ROOT_PATH_BINDING_SCOPE,
            "target_root_filesystem_binding_digest": self.store.root_filesystem_binding_digest(),
            "target_root_filesystem_binding_scope": ROOT_FILESYSTEM_BINDING_SCOPE,
            "index_update_result": "raw_fragment_available",
        }
        verification = self.verify_committed_artifact(receipt, source_turn,
            candidate["session_id"])
        if verification.get("artifact_status") != "verified":
            raise PermissionError("canonical_memory_artifact_reconciliation_failed")
        return receipt







