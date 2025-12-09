"""Parallel Multi-Critic Humanizer with Optimizer-Evaluator Loop.

Architecture:
                    ┌─────────────────┐
                    │   INPUT TEXT    │
                    └────────┬────────┘
                             │
        ┌────────────────────┼────────────────────┐
        │                    │                    │
        ▼                    ▼                    ▼
┌───────────────┐  ┌───────────────┐  ┌───────────────┐
│ VOCAB CRITIC  │  │STRUCT CRITIC  │  │HEDGE CRITIC   │
│ (Llama 3.1)   │  │(Llama 4 Scout)│  │   (Qwen)      │
└───────┬───────┘  └───────┬───────┘  └───────┬───────┘
        │                  │                  │
        │     ┌────────────┼────────────┐     │
        │     │            │            │     │
        │     ▼            ▼            ▼     │
        │  ┌─────────┐  ┌─────────┐          │
        │  │ QUALITY │  │COHERENCE│          │
        │  │ (Kimi)  │  │(GPT-OSS)│          │
        │  └────┬────┘  └────┬────┘          │
        │       │            │               │
        └───────┴─────┬──────┴───────────────┘
                      │
                      ▼
              ┌───────────────┐
              │    MERGER     │
              │(Combine All)  │
              └───────┬───────┘
                      │
                      ▼
              ┌───────────────┐
              │   OPTIMIZER   │◄────────────┐
              │(Llama 3.3 70B)│             │
              └───────┬───────┘             │
                      │                     │
                      ▼                     │
              ┌───────────────┐             │
              │   EVALUATOR   │             │
              │(Llama 4 Mav)  │             │
              └───────┬───────┘             │
                      │                     │
                 Pass?│No (score>3          │
                      │ or quality<7)       │
                      ├─────────────────────┘
                      │Yes
                      ▼
              ┌───────────────┐
              │     END       │
              └───────────────┘
"""
import asyncio
import json
import re
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict
from langgraph.graph import StateGraph, END

from app.core.state import HumanizerState
from app.core.schemas import (
    VocabCritique, StructureCritique, HedgingCritique,
    QualityCritique, CoherenceCritique, MergedCritique, EvaluationResult
)
from app.core.llm import (
    get_vocab_critic, get_structure_critic, get_hedging_critic,
    get_quality_critic, get_coherence_critic,
    get_optimizer_model, get_evaluator_model
)
from app.core.prompts import (
    VOCAB_CRITIC_PROMPT, STRUCTURE_CRITIC_PROMPT, HEDGING_CRITIC_PROMPT,
    QUALITY_CRITIC_PROMPT, COHERENCE_CRITIC_PROMPT,
    OPTIMIZER_PROMPT, EVALUATOR_PROMPT
)
from app.core.transformer import transform_text


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def extract_json(text: str) -> dict:
    """Extract JSON from LLM response, handling various formats."""
    # Try to find JSON in code blocks
    json_match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', text)
    if json_match:
        text = json_match.group(1)
    
    # Try to parse as-is
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    
    # Try to find JSON object
    json_match = re.search(r'\{[\s\S]*\}', text)
    if json_match:
        try:
            return json.loads(json_match.group())
        except json.JSONDecodeError:
            pass
    
    return {}


def safe_invoke_structured(llm, schema_class, prompt: str, fallback: dict):
    """Invoke LLM with structured output, falling back to JSON mode on error."""
    # First try native structured output
    try:
        structured_llm = llm.with_structured_output(schema_class)
        result = structured_llm.invoke(prompt)
        return result.model_dump()
    except Exception as e:
        error_str = str(e)
        # If it's a type validation error, try JSON mode with Pydantic parsing
        if "tool_use_failed" in error_str or "did not match schema" in error_str:
            try:
                # Use JSON mode
                json_llm = llm.bind(response_format={"type": "json_object"})
                response = json_llm.invoke(prompt + "\n\nRespond with valid JSON only.")
                json_data = extract_json(response.content)
                # Let Pydantic coerce the values
                result = schema_class(**json_data)
                return result.model_dump()
            except Exception as e2:
                print(f"  JSON fallback also failed: {e2}")
        else:
            print(f"  Error: {e}")
        return fallback


# =============================================================================
# PARALLEL CRITIC NODES
# =============================================================================

def vocab_critic_node(state: HumanizerState) -> dict:
    """Analyze vocabulary for AI words using Llama 3.1."""
    text = state.get("current_text") or state.get("input_text", "")
    
    llm = get_vocab_critic()
    prompt = VOCAB_CRITIC_PROMPT.format(text=text[:3000])
    fallback = {"vocab_score": 5, "ai_words_found": [], "replacements_suggested": []}
    
    result = safe_invoke_structured(llm, VocabCritique, prompt, fallback)
    print(f"[VOCAB] Score: {result.get('vocab_score', 5)}, Words: {result.get('ai_words_found', [])[:5]}")
    return {"vocab_critique": result}


def structure_critic_node(state: HumanizerState) -> dict:
    """Analyze structure using Llama 4 Scout."""
    text = state.get("current_text") or state.get("input_text", "")
    
    llm = get_structure_critic()
    prompt = STRUCTURE_CRITIC_PROMPT.format(text=text[:3000])
    fallback = {"structure_score": 5, "burstiness_score": 5, "uniform_sentences": [], 
                "nominalization_issues": [], "passive_voice_issues": []}
    
    result = safe_invoke_structured(llm, StructureCritique, prompt, fallback)
    print(f"[STRUCTURE] Score: {result.get('structure_score', 5)}, Burstiness: {result.get('burstiness_score', 5)}")
    return {"structure_critique": result}


def hedging_critic_node(state: HumanizerState) -> dict:
    """Analyze hedging using Qwen."""
    text = state.get("current_text") or state.get("input_text", "")
    
    llm = get_hedging_critic()
    prompt = HEDGING_CRITIC_PROMPT.format(text=text[:3000])
    fallback = {"hedging_score": 5, "hedging_phrases": [], "connector_abuse": []}
    
    result = safe_invoke_structured(llm, HedgingCritique, prompt, fallback)
    print(f"[HEDGING] Score: {result.get('hedging_score', 5)}, Phrases: {len(result.get('hedging_phrases', []))}")
    return {"hedging_critique": result}


def quality_critic_node(state: HumanizerState) -> dict:
    """Analyze quality using Kimi."""
    text = state.get("current_text") or state.get("input_text", "")
    
    llm = get_quality_critic()
    prompt = QUALITY_CRITIC_PROMPT.format(text=text[:3000])
    fallback = {"quality_score": 5, "sensory_gaps": [], "missing_specifics": [], "engagement_suggestions": []}
    
    result = safe_invoke_structured(llm, QualityCritique, prompt, fallback)
    print(f"[QUALITY] Score: {result.get('quality_score', 5)}, Gaps: {len(result.get('sensory_gaps', []))}")
    return {"quality_critique": result}


def coherence_critic_node(state: HumanizerState) -> dict:
    """Analyze coherence using GPT-OSS."""
    text = state.get("current_text") or state.get("input_text", "")
    
    llm = get_coherence_critic()
    prompt = COHERENCE_CRITIC_PROMPT.format(text=text[:3000])
    fallback = {"coherence_score": 5, "flow_issues": [], "tone_inconsistencies": [], "clarity_issues": []}
    
    result = safe_invoke_structured(llm, CoherenceCritique, prompt, fallback)
    print(f"[COHERENCE] Score: {result.get('coherence_score', 5)}")
    return {"coherence_critique": result}


# =============================================================================
# MERGER NODE
# =============================================================================

def merger_node(state: HumanizerState) -> dict:
    """Merge all critiques into unified feedback."""
    vocab = state.get("vocab_critique", {})
    structure = state.get("structure_critique", {})
    hedging = state.get("hedging_critique", {})
    quality = state.get("quality_critique", {})
    coherence = state.get("coherence_critique", {})
    
    # Calculate overall AI score (weighted average)
    scores = [
        vocab.get("vocab_score", 5) * 2,      # Vocab is heavily weighted
        structure.get("structure_score", 5),
        hedging.get("hedging_score", 5) * 1.5, # Hedging is important
        10 - quality.get("quality_score", 5),  # Invert quality (higher=worse for AI)
        coherence.get("coherence_score", 5)
    ]
    overall_ai_score = int(sum(scores) / 6.5)  # Weighted divisor
    
    # Build priority fixes list
    priority_fixes = []
    
    # Add vocab fixes
    ai_words = vocab.get("ai_words_found", [])
    if ai_words:
        priority_fixes.append(f"Replace AI words: {', '.join(ai_words[:5])}")
    
    # Add hedging fixes
    hedging_phrases = hedging.get("hedging_phrases", [])
    if hedging_phrases:
        priority_fixes.append(f"Remove hedging: {hedging_phrases[0][:50]}")
    
    # Add connector fixes
    connectors = hedging.get("connector_abuse", [])
    if connectors:
        priority_fixes.append(f"Delete connectors: {', '.join(connectors[:3])}")
    
    # Add structure fixes
    if structure.get("burstiness_score", 5) < 5:
        priority_fixes.append("Vary sentence lengths more")
    
    nominalizations = structure.get("nominalization_issues", [])
    if nominalizations:
        priority_fixes.append(f"Fix nominalization: {nominalizations[0][:50]}")
    
    # Add quality fixes
    sensory_gaps = quality.get("sensory_gaps", [])
    if sensory_gaps:
        priority_fixes.append(f"Add sensory details to: {sensory_gaps[0][:50]}")
    
    merged = MergedCritique(
        ai_words_found=ai_words,
        vocab_score=vocab.get("vocab_score", 5),
        uniform_sentences=structure.get("uniform_sentences", []),
        nominalization_issues=structure.get("nominalization_issues", []),
        passive_voice_issues=structure.get("passive_voice_issues", []),
        burstiness_score=structure.get("burstiness_score", 5),
        structure_score=structure.get("structure_score", 5),
        hedging_phrases=hedging_phrases,
        connector_abuse=connectors,
        hedging_score=hedging.get("hedging_score", 5),
        sensory_gaps=sensory_gaps,
        missing_specifics=quality.get("missing_specifics", []),
        engagement_suggestions=quality.get("engagement_suggestions", []),
        quality_score=quality.get("quality_score", 5),
        flow_issues=coherence.get("flow_issues", []),
        coherence_score=coherence.get("coherence_score", 5),
        overall_ai_score=overall_ai_score,
        priority_fixes=priority_fixes[:8]  # Top 8 fixes
    )
    
    print(f"[MERGER] Overall AI Score: {overall_ai_score}, Priority Fixes: {len(priority_fixes)}")
    
    history = list(state.get("history", []))
    history.append({
        "stage": "analysis",
        "iteration": state.get("iteration_count", 0),
        "ai_score": overall_ai_score
    })
    
    return {"merged_critique": merged.model_dump(), "history": history}


# =============================================================================
# OPTIMIZER NODE
# =============================================================================

def optimizer_node(state: HumanizerState) -> dict:
    """Optimize text based on merged critiques using Llama 3.3 70B."""
    text = state.get("current_text") or state.get("input_text", "")
    merged = state.get("merged_critique", {})
    
    # Build critique summary
    critique_summary = f"""
OVERALL AI SCORE: {merged.get('overall_ai_score', 7)}/10

PRIORITY FIXES:
{chr(10).join(f"• {fix}" for fix in merged.get('priority_fixes', []))}

AI WORDS TO REPLACE: {', '.join(merged.get('ai_words_found', [])[:10])}
HEDGING TO REMOVE: {', '.join(merged.get('hedging_phrases', [])[:3])}
CONNECTORS TO DELETE: {', '.join(merged.get('connector_abuse', [])[:5])}
BURSTINESS: {merged.get('burstiness_score', 5)}/10 (need more sentence variety if < 7)
"""
    
    print(f"[OPTIMIZER] Processing iteration {state.get('iteration_count', 0) + 1}...")
    
    try:
        llm = get_optimizer_model()
        prompt = OPTIMIZER_PROMPT.format(text=text, critique=critique_summary)
        response = llm.invoke(prompt)
        
        new_text = response.content.strip()
        
        # Clean preambles
        preambles = ["Here", "Sure", "I've", "I have", "Below", "Certainly", "Of course"]
        for p in preambles:
            if new_text.lower().startswith(p.lower()):
                if '\n\n' in new_text[:300]:
                    new_text = new_text.split('\n\n', 1)[1].strip()
                break
        
        # Remove markdown code blocks
        if new_text.startswith("```"):
            lines = new_text.split('\n')
            new_text = '\n'.join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
        
        # Apply post-processing transformations to catch anything the LLM missed
        new_text = transform_text(new_text)
        
        print(f"[OPTIMIZER] Done: {len(text)} → {len(new_text)} chars")
        
        if new_text and len(new_text) > len(text) * 0.3:
            return {"current_text": new_text}
        return {"current_text": text}
        
    except Exception as e:
        print(f"[OPTIMIZER] Error: {e}")
        # Even on error, try to transform the existing text
        transformed = transform_text(text)
        return {"current_text": transformed}


# =============================================================================
# EVALUATOR NODE
# =============================================================================

def evaluator_node(state: HumanizerState) -> dict:
    """Evaluate the optimized text using Llama 4 Maverick."""
    text = state.get("current_text", "")
    iteration = state.get("iteration_count", 0) + 1
    
    print(f"[EVALUATOR] Evaluating iteration {iteration}...")
    
    llm = get_evaluator_model()
    prompt = EVALUATOR_PROMPT.format(text=text[:3000])
    fallback = {"ai_detection_score": 5, "quality_score": 5, "passed": False, 
                "remaining_issues": [], "feedback": ""}
    
    result = safe_invoke_structured(llm, EvaluationResult, prompt, fallback)
    
    ai_score = result.get("ai_detection_score", 5)
    quality_score = result.get("quality_score", 5)
    passed = result.get("passed", False)
    
    print(f"[EVALUATOR] AI: {ai_score}/10, Quality: {quality_score}/10, Passed: {passed}")
    
    history = list(state.get("history", []))
    history.append({
        "stage": "evaluation",
        "iteration": iteration,
        "ai_score": ai_score,
        "quality_score": quality_score,
        "passed": passed
    })
    
    return {
        "evaluation": result,
        "iteration_count": iteration,
        "history": history
    }


# =============================================================================
# ROUTING LOGIC
# =============================================================================

def should_continue(state: HumanizerState) -> str:
    """Determine if we should continue optimizing."""
    evaluation = state.get("evaluation", {})
    iteration = state.get("iteration_count", 0)
    max_iter = state.get("max_iterations", 4)
    
    ai_score = evaluation.get("ai_detection_score", 10)
    quality_score = evaluation.get("quality_score", 0)
    passed = evaluation.get("passed", False)
    
    print(f"[ROUTER] AI: {ai_score}, Quality: {quality_score}, Iter: {iteration}/{max_iter}, Passed: {passed}")
    
    # Pass conditions
    if passed:
        return "end"
    if ai_score <= 3 and quality_score >= 7:
        return "end"
    
    # Max iterations reached
    if iteration >= max_iter:
        print(f"[ROUTER] Max iterations reached, ending")
        return "end"
    
    # Continue optimizing
    return "continue"


# =============================================================================
# GRAPH CONSTRUCTION
# =============================================================================

def create_parallel_humanizer_graph():
    """Create the parallel multi-critic humanizer graph."""
    workflow = StateGraph(HumanizerState)
    
    # Add all nodes
    workflow.add_node("vocab_critic", vocab_critic_node)
    workflow.add_node("structure_critic", structure_critic_node)
    workflow.add_node("hedging_critic", hedging_critic_node)
    workflow.add_node("quality_critic", quality_critic_node)
    workflow.add_node("coherence_critic", coherence_critic_node)
    workflow.add_node("merger", merger_node)
    workflow.add_node("optimizer", optimizer_node)
    workflow.add_node("evaluator", evaluator_node)
    
    # Entry: fan out to all critics in parallel
    workflow.set_entry_point("vocab_critic")
    
    # Parallel critics (LangGraph will run these after entry)
    # Since we can't do true parallel in basic StateGraph, 
    # we chain them but they're independent
    workflow.add_edge("vocab_critic", "structure_critic")
    workflow.add_edge("structure_critic", "hedging_critic")
    workflow.add_edge("hedging_critic", "quality_critic")
    workflow.add_edge("quality_critic", "coherence_critic")
    
    # All critics → merger
    workflow.add_edge("coherence_critic", "merger")
    
    # Merger → optimizer
    workflow.add_edge("merger", "optimizer")
    
    # Optimizer → evaluator
    workflow.add_edge("optimizer", "evaluator")
    
    # Evaluator → continue or end
    workflow.add_conditional_edges(
        "evaluator",
        should_continue,
        {
            "continue": "vocab_critic",  # Go back to analysis
            "end": END
        }
    )
    
    return workflow.compile()


def humanize_text(text: str, max_iterations: int = 4) -> dict:
    """Main entry point for humanizing text."""
    graph = create_parallel_humanizer_graph()
    
    initial_state = {
        "input_text": text,
        "current_text": text,
        "vocab_critique": None,
        "structure_critique": None,
        "hedging_critique": None,
        "quality_critique": None,
        "coherence_critique": None,
        "merged_critique": None,
        "evaluation": None,
        "iteration_count": 0,
        "max_iterations": max_iterations,
        "history": []
    }
    
    print(f"\n{'='*60}")
    print(f"[START] Humanizing {len(text)} characters (max {max_iterations} iterations)")
    print(f"{'='*60}\n")
    
    result = graph.invoke(initial_state)
    
    final_text = result.get("current_text", text)
    evaluation = result.get("evaluation", {})
    
    print(f"\n{'='*60}")
    print(f"[DONE] Final AI Score: {evaluation.get('ai_detection_score', '?')}/10")
    print(f"[DONE] Final Quality: {evaluation.get('quality_score', '?')}/10")
    print(f"[DONE] Iterations: {result.get('iteration_count', 0)}")
    print(f"[DONE] Text changed: {final_text != text}")
    print(f"{'='*60}\n")
    
    return {
        "original_text": text,
        "humanized_text": final_text,
        "iterations": result.get("iteration_count", 0),
        "final_ai_score": evaluation.get("ai_detection_score", 0),
        "final_quality_score": evaluation.get("quality_score", 0),
        "passed": evaluation.get("passed", False),
        "history": result.get("history", [])
    }
