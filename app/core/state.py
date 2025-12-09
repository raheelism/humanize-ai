"""State definitions for the humanizer graph."""
from typing import TypedDict, Optional, List, Any


class CritiqueResult(TypedDict):
    hedging_issues: List[str]
    connector_issues: List[str]
    nominalization_issues: List[str]
    sensory_vacuum_issues: List[str]
    ai_vocabulary_found: List[str]
    burstiness_score: int
    ai_artifact_score: int
    worst_paragraph: str
    general_feedback: str


class HumanizerState(TypedDict):
    # Input/Output
    input_text: str
    current_text: str
    
    # Parallel critique results
    vocab_critique: Optional[dict]
    structure_critique: Optional[dict]
    hedging_critique: Optional[dict]
    quality_critique: Optional[dict]
    coherence_critique: Optional[dict]
    
    # Merged critique
    merged_critique: Optional[dict]
    
    # Evaluation
    evaluation: Optional[dict]
    
    # Loop control
    iteration_count: int
    max_iterations: int
    
    # History for debugging
    history: List[dict]

