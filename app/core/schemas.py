"""Pydantic schemas for structured LLM outputs."""
from typing import List, Optional, Any, Union
from pydantic import BaseModel, Field, field_validator


def coerce_to_int(v: Any, default: int = 5) -> int:
    """Coerce string or other types to int."""
    if v is None:
        return default
    if isinstance(v, int):
        return max(1, min(10, v))
    if isinstance(v, str):
        try:
            return max(1, min(10, int(v)))
        except ValueError:
            return default
    if isinstance(v, float):
        return max(1, min(10, int(v)))
    return default


def coerce_to_string_list(v: Any) -> List[str]:
    """Coerce various types to a list of strings."""
    if v is None:
        return []
    if isinstance(v, list):
        result = []
        for item in v:
            if isinstance(item, str):
                result.append(item)
            elif isinstance(item, dict):
                # Extract string from dict (e.g., {"sentence": "...", ...})
                for key in ['sentence', 'text', 'phrase', 'issue', 'example', 'value', 'name']:
                    if key in item and isinstance(item[key], str):
                        result.append(item[key])
                        break
                else:
                    # If no known key, try to stringify the whole thing
                    result.append(str(item))
            else:
                result.append(str(item))
        return result
    if isinstance(v, str):
        return [v]
    if isinstance(v, int):
        return []  # Ignore integer values for list fields
    if isinstance(v, dict):
        # Try to extract strings from dict
        strings = []
        for val in v.values():
            if isinstance(val, str):
                strings.append(val)
        return strings if strings else []
    return []


class VocabCritique(BaseModel):
    """Schema for vocabulary analysis."""
    ai_words_found: List[str] = Field(
        default_factory=list,
        description="List of AI-flagged words found (delve, leverage, robust, etc.)"
    )
    replacements_suggested: List[str] = Field(
        default_factory=list,
        description="Suggested replacements for each AI word"
    )
    vocab_score: int = Field(
        default=5,
        description="1=clean vocabulary, 10=heavy AI vocabulary"
    )
    
    @field_validator('vocab_score', mode='before')
    @classmethod
    def coerce_vocab_score(cls, v):
        return coerce_to_int(v, 5)
    
    @field_validator('ai_words_found', 'replacements_suggested', mode='before')
    @classmethod
    def coerce_vocab_lists(cls, v):
        return coerce_to_string_list(v)


class StructureCritique(BaseModel):
    """Schema for structure and rhythm analysis."""
    uniform_sentences: List[str] = Field(
        default_factory=list,
        description="Examples of uniform/robotic sentences"
    )
    nominalization_issues: List[str] = Field(
        default_factory=list,
        description="Verb-to-noun issues found"
    )
    passive_voice_issues: List[str] = Field(
        default_factory=list,
        description="Passive voice constructions found"
    )
    burstiness_score: int = Field(
        default=5,
        description="1=monotonous, 10=varied rhythm"
    )
    structure_score: int = Field(
        default=5,
        description="1=natural structure, 10=robotic structure"
    )
    
    @field_validator('burstiness_score', 'structure_score', mode='before')
    @classmethod
    def coerce_structure_scores(cls, v):
        return coerce_to_int(v, 5)
    
    @field_validator('uniform_sentences', 'nominalization_issues', 'passive_voice_issues', mode='before')
    @classmethod
    def coerce_structure_lists(cls, v):
        return coerce_to_string_list(v)


class HedgingCritique(BaseModel):
    """Schema for hedging and connector analysis."""
    hedging_phrases: List[str] = Field(
        default_factory=list,
        description="Hedging phrases found (could potentially, it appears, etc.)"
    )
    connector_abuse: List[str] = Field(
        default_factory=list,
        description="Overused connectors (Moreover, Furthermore, etc.)"
    )
    hedging_score: int = Field(
        default=5,
        description="1=direct writing, 10=heavy hedging"
    )
    
    @field_validator('hedging_score', mode='before')
    @classmethod
    def coerce_hedging_score(cls, v):
        return coerce_to_int(v, 5)
    
    @field_validator('hedging_phrases', 'connector_abuse', mode='before')
    @classmethod
    def coerce_hedging_lists(cls, v):
        return coerce_to_string_list(v)


class QualityCritique(BaseModel):
    """Schema for quality and sensory analysis."""
    sensory_gaps: List[str] = Field(
        default_factory=list,
        description="Abstract sections lacking sensory details"
    )
    missing_specifics: List[str] = Field(
        default_factory=list,
        description="Generic claims needing specific examples"
    )
    engagement_suggestions: List[str] = Field(
        default_factory=list,
        description="Suggestions to improve engagement"
    )
    quality_score: int = Field(
        default=5,
        description="1=engaging, 10=boring/generic"
    )
    
    @field_validator('quality_score', mode='before')
    @classmethod
    def coerce_quality_score(cls, v):
        return coerce_to_int(v, 5)
    
    @field_validator('sensory_gaps', 'missing_specifics', 'engagement_suggestions', mode='before')
    @classmethod
    def coerce_quality_lists(cls, v):
        return coerce_to_string_list(v)


class CoherenceCritique(BaseModel):
    """Schema for coherence and flow analysis."""
    flow_issues: List[str] = Field(
        default_factory=list,
        description="Issues with logical flow"
    )
    tone_inconsistencies: List[str] = Field(
        default_factory=list,
        description="Tone shifts or inconsistencies"
    )
    clarity_issues: List[str] = Field(
        default_factory=list,
        description="Unclear or confusing passages"
    )
    coherence_score: int = Field(
        default=5,
        description="1=coherent, 10=disjointed"
    )
    
    @field_validator('coherence_score', mode='before')
    @classmethod
    def coerce_coherence_score(cls, v):
        return coerce_to_int(v, 5)
    
    @field_validator('flow_issues', 'tone_inconsistencies', 'clarity_issues', mode='before')
    @classmethod
    def coerce_coherence_lists(cls, v):
        return coerce_to_string_list(v)


class MergedCritique(BaseModel):
    """Combined critique from all parallel analyzers."""
    # Vocabulary
    ai_words_found: List[str] = Field(default_factory=list)
    vocab_score: int = Field(default=5)
    
    # Structure
    uniform_sentences: List[str] = Field(default_factory=list)
    nominalization_issues: List[str] = Field(default_factory=list)
    passive_voice_issues: List[str] = Field(default_factory=list)
    burstiness_score: int = Field(default=5)
    structure_score: int = Field(default=5)
    
    # Hedging
    hedging_phrases: List[str] = Field(default_factory=list)
    connector_abuse: List[str] = Field(default_factory=list)
    hedging_score: int = Field(default=5)
    
    # Quality
    sensory_gaps: List[str] = Field(default_factory=list)
    missing_specifics: List[str] = Field(default_factory=list)
    engagement_suggestions: List[str] = Field(default_factory=list)
    quality_score: int = Field(default=5)
    
    # Coherence
    flow_issues: List[str] = Field(default_factory=list)
    coherence_score: int = Field(default=5)
    
    # Overall
    overall_ai_score: int = Field(default=7)
    priority_fixes: List[str] = Field(default_factory=list)
    
    @field_validator('vocab_score', 'burstiness_score', 'structure_score', 
                     'hedging_score', 'quality_score', 'coherence_score', 
                     'overall_ai_score', mode='before')
    @classmethod
    def coerce_all_scores(cls, v):
        return coerce_to_int(v, 5)
    
    @field_validator('ai_words_found', 'uniform_sentences', 'nominalization_issues',
                     'passive_voice_issues', 'hedging_phrases', 'connector_abuse',
                     'sensory_gaps', 'missing_specifics', 'engagement_suggestions',
                     'flow_issues', 'priority_fixes', mode='before')
    @classmethod
    def coerce_all_lists(cls, v):
        return coerce_to_string_list(v)


class EvaluationResult(BaseModel):
    """Schema for final evaluation."""
    ai_detection_score: int = Field(
        default=5,
        description="1=fully human, 10=clearly AI"
    )
    quality_score: int = Field(
        default=5,
        description="1=poor quality, 10=excellent quality"
    )
    remaining_issues: List[str] = Field(
        default_factory=list,
        description="Issues that still need fixing"
    )
    passed: bool = Field(
        default=False,
        description="True if text passes as human AND has good quality"
    )
    feedback: str = Field(
        default="",
        description="Brief feedback for next iteration"
    )
    
    @field_validator('ai_detection_score', 'quality_score', mode='before')
    @classmethod
    def coerce_eval_scores(cls, v):
        return coerce_to_int(v, 5)
    
    @field_validator('remaining_issues', mode='before')
    @classmethod
    def coerce_remaining_issues(cls, v):
        return coerce_to_string_list(v)
    
    @field_validator('passed', mode='before')
    @classmethod
    def coerce_passed(cls, v):
        if isinstance(v, bool):
            return v
        if isinstance(v, str):
            return v.lower() in ('true', 'yes', '1', 'passed')
        return bool(v)
    
    @field_validator('feedback', mode='before')
    @classmethod
    def coerce_feedback(cls, v):
        if v is None:
            return ""
        if isinstance(v, str):
            return v
        if isinstance(v, dict):
            return str(v.get('text', v.get('message', str(v))))
        return str(v)
