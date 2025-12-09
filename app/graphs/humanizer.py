"""Humanizer - Simplified Humanization Loop based on research recommendations.

Architecture:
1. CRITIC: Diagnoses AI artifacts (linguistic forensics)
2. REFINER: Rewrites based on critique (workhorse)
3. EVALUATOR: Scores for loop decision
4. GATE: Loop back if AI score > 3 or quality < 7
"""

# Import from the new simplified humanization loop
from app.graphs.humanization_loop import humanize_text, create_humanizer_graph, HumanizerState

# Re-export for backwards compatibility
__all__ = ['humanize_text', 'create_humanizer_graph', 'HumanizerState']
