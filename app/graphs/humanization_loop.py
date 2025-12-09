"""Humanization Loop - Research-based architecture for AI text humanization.

Architecture (Reflexion Loop):
┌─────────────────────────────────────────────────────────────────┐
│                                                                 │
│   INPUT TEXT                                                    │
│       │                                                         │
│       ▼                                                         │
│   ┌────────────────────┐                                       │
│   │  LINGUISTIC        │ ← Diagnoses ONLY (no rewriting)       │
│   │  FORENSICS CRITIC  │   Outputs: Structured critique        │
│   └─────────┬──────────┘                                       │
│             │                                                   │
│             ▼                                                   │
│   ┌────────────────────┐                                       │
│   │  REFINER AGENT     │ ← Workhorse: Rewrites based on       │
│   │  (GPT-OSS 12B)     │   critique using CoD, sensory        │
│   └─────────┬──────────┘   injection, denominalization        │
│             │                                                   │
│             ▼                                                   │
│   ┌────────────────────┐                                       │
│   │  EVALUATOR         │ ← Scores: AI artifacts + quality     │
│   └─────────┬──────────┘                                       │
│             │                                                   │
│        ┌────┴────┐                                             │
│        │  GATE   │                                             │
│        └────┬────┘                                             │
│      Pass?  │                                                   │
│      ┌──────┴──────┐                                           │
│     YES            NO (& iter < 3)                             │
│      │              │                                           │
│      ▼              └─────────────────┐                        │
│   OUTPUT                              │                        │
│                                       │                        │
│              ┌────────────────────────┘                        │
│              │ Loop back to CRITIC                             │
│              └─────────────────────────────────────────────────│
└─────────────────────────────────────────────────────────────────┘
"""
from typing import TypedDict, List, Optional
import re
import json
from langgraph.graph import StateGraph, END

from app.core.llm import get_critic_model, get_refiner_model, get_refiner_model_backup, get_evaluator_model
from app.core.transformer import transform_text


# =============================================================================
# TOKEN COUNTING UTILITIES
# =============================================================================

def estimate_tokens(text: str) -> int:
    """Estimate token count (roughly 4 chars per token for English)."""
    if not text:
        return 0
    return len(text) // 4 + 1


def split_into_paragraphs(text: str) -> list:
    """Split text into paragraphs, preserving structure."""
    paragraphs = re.split(r'\n\s*\n', text)
    return [p for p in paragraphs if p.strip()]


def merge_paragraphs(paragraphs: list) -> str:
    """Merge paragraphs back together with original spacing."""
    return '\n\n'.join(paragraphs)


def parse_json_safely(content: str, default: dict = None) -> dict:
    """Parse JSON from LLM response with robust error handling."""
    if default is None:
        default = {}
    
    try:
        # Try to find JSON in response
        json_match = re.search(r'\{[\s\S]*\}', content)
        if not json_match:
            print("[JSON] No JSON found in response")
            return default
        
        json_str = json_match.group()
        
        # Clean common JSON issues from LLMs
        # Remove trailing commas before } or ]
        json_str = re.sub(r',(\s*[}\]])', r'\1', json_str)
        # Fix unescaped quotes in strings (basic attempt)
        json_str = re.sub(r'(?<!\\)"(?=[^"]*"[^"]*")', r'\"', json_str)
        # Remove control characters
        json_str = re.sub(r'[\x00-\x1f\x7f-\x9f]', ' ', json_str)
        
        return json.loads(json_str)
        
    except json.JSONDecodeError as e:
        print(f"[JSON] Parse error: {e}")
        # Try to extract key fields manually
        try:
            result = default.copy()
            
            # Extract overall_ai_score
            score_match = re.search(r'"overall_ai_score"\s*:\s*(\d+)', content)
            if score_match:
                result["overall_ai_score"] = int(score_match.group(1))
            
            # Extract ai_score for evaluator
            ai_score_match = re.search(r'"ai_score"\s*:\s*(\d+)', content)
            if ai_score_match:
                result["ai_score"] = int(ai_score_match.group(1))
                
            # Extract quality_score for evaluator
            quality_match = re.search(r'"quality_score"\s*:\s*(\d+)', content)
            if quality_match:
                result["quality_score"] = int(quality_match.group(1))
            
            return result
        except Exception:
            return default
    except Exception as e:
        print(f"[JSON] Unexpected error: {e}")
        return default


# =============================================================================
# STATE DEFINITION
# =============================================================================

class HumanizerState(TypedDict):
    """State for the humanization loop."""
    input_text: str
    current_text: str
    original_paragraphs: List[str]  # Original paragraphs for structure reference
    critique: dict
    ai_score: int
    quality_score: int
    iteration: int
    max_iterations: int
    history: List[dict]
    # Token tracking
    total_input_tokens: int
    total_output_tokens: int
    token_usage: List[dict]


# =============================================================================
# PROMPTS (Based on research recommendations)
# =============================================================================

CRITIC_PROMPT = """You are an AI Detection Analyst. Identify specific AI artifacts in this text.
Output ONLY valid JSON. No commentary.

TEXT:
{text}

Find these patterns:
- HEDGING: "could potentially", "it appears", "might possibly"  
- CONNECTORS: "Moreover", "Furthermore", "Additionally", "However"
- AI WORDS: delve, leverage, robust, utilize, comprehensive, facilitate, paramount, holistic
- NOMINALIZATIONS: "made a decision" (should be "decided")

Return this exact JSON structure:
{{
    "hedging_instances": ["phrase1", "phrase2"],
    "connector_abuse": ["Moreover", "Furthermore"],
    "ai_vocabulary": ["delve", "leverage"],
    "nominalizations": ["phrase1"],
    "overall_ai_score": 7,
    "top_3_fixes": ["fix1", "fix2", "fix3"]
}}"""


REFINER_PROMPT = """Rewrite this text to sound human. CRITICAL: Keep the EXACT same paragraph structure.

RULES:
1. INPUT HAS {para_count} PARAGRAPHS → OUTPUT MUST HAVE {para_count} PARAGRAPHS
2. Keep each paragraph separate with blank lines between them
3. Make minimal surgical changes, not complete rewrites
4. Preserve all headers, bullets, and lists exactly
5. DO NOT use em-dashes (—). Use commas or periods instead.
6. DO NOT merge paragraphs. Each original paragraph stays separate.

ORIGINAL ({para_count} paragraphs):
{text}

FIXES NEEDED:
{critique}

═══════════════════════════════════════════════════════════════════════════════
EXAMPLES OF GOOD CHANGES:
═══════════════════════════════════════════════════════════════════════════════

BAD (AI): "It is important to note that leveraging these solutions could potentially enhance productivity."
GOOD (Human): "These solutions boost productivity."

BAD (AI): "Moreover, the implementation of robust strategies facilitates comprehensive improvements."
GOOD (Human): "Strong strategies lead to real improvements."

BAD (AI): "Organizations that delve into holistic transformation are seeing game-changing results."
GOOD (Human): "Companies that commit to change see real results."

BAD (AI): "The utilization of cutting-edge technology—combined with strategic planning—enables transformative outcomes."
GOOD (Human): "Smart tech use, paired with good planning, delivers results."

═══════════════════════════════════════════════════════════════════════════════
WHAT TO CHANGE:
- Remove: "Moreover", "Furthermore", "Additionally", "However" at sentence starts
- Remove: "It is important to note that", "It appears that", "could potentially"
- Replace: delve→explore, leverage→use, utilize→use, robust→strong, holistic→complete
- Replace: facilitate→help, comprehensive→thorough, paramount→key
- Add contractions: do not→don't, it is→it's, cannot→can't
- NO DASHES: Use commas or periods, not — or -

OUTPUT ONLY THE REWRITTEN TEXT.
Start directly. No "Here is" or explanations.
MUST have {para_count} separate paragraphs.
═══════════════════════════════════════════════════════════════════════════════"""


EVALUATOR_PROMPT = """Score this text. Output ONLY valid JSON.

TEXT:
{text}

SCORING:
- ai_score (1-10): 1-3=human, 4-6=mixed, 7-10=AI. Check for: hedging, "Moreover/Furthermore", AI words (delve, leverage, robust), monotonous sentences.
- quality_score (1-10): 1-3=poor, 4-6=ok, 7-10=good. Check for: clarity, engagement, flow.
- passed: true only if ai_score<=3 AND quality_score>=7

{{
    "ai_score": 5,
    "quality_score": 6,
    "remaining_issues": ["issue1", "issue2"],
    "passed": false
}}"""


# =============================================================================
# NODE FUNCTIONS
# =============================================================================

def critic_node(state: HumanizerState) -> dict:
    """Linguistic Forensics Critic - diagnoses AI artifacts only."""
    text = state.get("current_text") or state.get("input_text", "")
    iteration = state.get("iteration", 0)
    
    print(f"\n[CRITIC] Analyzing iteration {iteration + 1}...")
    
    # Track tokens
    input_tokens = estimate_tokens(text[:4000])
    output_tokens = 0
    
    try:
        llm = get_critic_model()
        prompt = CRITIC_PROMPT.format(text=text[:4000])
        response = llm.invoke(prompt)
        
        # Track output tokens
        output_tokens = estimate_tokens(response.content)
        
        # Parse JSON from response with robust error handling
        content = response.content
        critique = parse_json_safely(content, default={
            "hedging_instances": [],
            "connector_abuse": [],
            "ai_vocabulary": [],
            "overall_ai_score": 7,
            "top_3_fixes": ["Remove AI vocabulary", "Add sentence variety", "Use contractions"]
        })
        
        ai_score = critique.get("overall_ai_score", 7)
        print(f"[CRITIC] AI Score: {ai_score}/10")
        print(f"[CRITIC] Top fixes: {critique.get('top_3_fixes', [])[:3]}")
        print(f"[CRITIC] Tokens - Input: {input_tokens}, Output: {output_tokens}")
        
        # Update token usage
        token_usage = list(state.get("token_usage", []))
        token_usage.append({
            "node": "critic",
            "iteration": iteration + 1,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "model": "llama-4-maverick-17b-128e-instruct"
        })
        
        return {
            "critique": critique,
            "token_usage": token_usage,
            "total_input_tokens": state.get("total_input_tokens", 0) + input_tokens,
            "total_output_tokens": state.get("total_output_tokens", 0) + output_tokens
        }
        
    except Exception as e:
        print(f"[CRITIC] Error: {e}")
        return {"critique": {"overall_ai_score": 7, "top_3_fixes": ["General humanization needed"]}}


def refiner_node(state: HumanizerState) -> dict:
    """Refiner Agent - processes paragraph-by-paragraph to preserve structure."""
    text = state.get("current_text") or state.get("input_text", "")
    critique = state.get("critique", {})
    iteration = state.get("iteration", 0)
    original_paragraphs = state.get("original_paragraphs", [])
    
    print(f"[REFINER] Rewriting iteration {iteration + 1}...")
    
    # Track tokens
    input_tokens = estimate_tokens(text)
    output_tokens = 0
    
    # Split current text into paragraphs for structure preservation
    current_paragraphs = split_into_paragraphs(text)
    original_para_count = len(original_paragraphs) if original_paragraphs else len(current_paragraphs)
    
    print(f"[REFINER] Processing {len(current_paragraphs)} paragraphs (original: {original_para_count})")
    
    # Format critique for prompt - simpler format
    critique_str = f"""
AI Words Found: {', '.join(critique.get('ai_vocabulary', [])[:8])}
Connectors Found: {', '.join(critique.get('connector_abuse', [])[:5])}
Hedging Found: {', '.join(critique.get('hedging_instances', [])[:5])}
Priority Fixes: {', '.join(critique.get('top_3_fixes', ['humanize'])[:3])}
"""
    
    try:
        # Get LLM
        model_used = "gpt-oss-120b"
        try:
            llm = get_refiner_model()
        except Exception as e:
            print(f"[REFINER] Primary model failed, trying backup: {e}")
            model_used = "kimi-k2-instruct"
            llm = get_refiner_model_backup()
        
        # Process paragraph by paragraph to preserve structure
        refined_paragraphs = []
        for i, para in enumerate(current_paragraphs):
            if len(para.strip()) < 20:
                # Very short paragraph (likely header or single line) - keep as is
                refined_paragraphs.append(para)
                continue
            
            # Format prompt with paragraph count emphasized
            prompt = REFINER_PROMPT.format(
                text=para,
                critique=critique_str,
                para_count=1  # Single paragraph at a time
            )
            
            try:
                response = llm.invoke(prompt)
                refined = response.content.strip()
                
                # Clean preambles
                for p in ["Here", "Sure", "I've", "I have", "Below", "Certainly"]:
                    if refined.lower().startswith(p.lower()):
                        if '\n' in refined[:200]:
                            refined = refined.split('\n', 1)[1].strip()
                        break
                
                # Remove markdown if present
                if refined.startswith("```"):
                    lines = refined.split('\n')
                    refined = '\n'.join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
                
                # If refiner merged to nothing useful, keep original
                if len(refined) < len(para) * 0.3:
                    refined_paragraphs.append(transform_text(para))
                else:
                    refined_paragraphs.append(transform_text(refined))
                    
                output_tokens += estimate_tokens(refined)
                
            except Exception as e:
                print(f"[REFINER] Error on paragraph {i+1}: {e}")
                refined_paragraphs.append(transform_text(para))
        
        # Merge paragraphs back
        new_text = merge_paragraphs(refined_paragraphs)
        
        # Verify structure
        final_para_count = len(split_into_paragraphs(new_text))
        if final_para_count != original_para_count:
            print(f"[REFINER] Structure mismatch: {original_para_count} → {final_para_count}")
        else:
            print(f"[REFINER] Structure preserved: {final_para_count} paragraphs")
        
        print(f"[REFINER] Done: {len(text)} → {len(new_text)} chars")
        print(f"[REFINER] Tokens - Input: {input_tokens}, Output: {output_tokens}")
        
        # Update token usage
        token_usage = list(state.get("token_usage", []))
        token_usage.append({
            "node": "refiner",
            "iteration": iteration + 1,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "model": model_used
        })
        
        if new_text and len(new_text) > len(text) * 0.3:
            return {
                "current_text": new_text,
                "token_usage": token_usage,
                "total_input_tokens": state.get("total_input_tokens", 0) + input_tokens,
                "total_output_tokens": state.get("total_output_tokens", 0) + output_tokens
            }
        
        # If output too short, apply transform to original
        return {
            "current_text": transform_text(text),
            "token_usage": token_usage,
            "total_input_tokens": state.get("total_input_tokens", 0) + input_tokens,
            "total_output_tokens": state.get("total_output_tokens", 0) + output_tokens
        }
        
    except Exception as e:
        print(f"[REFINER] Error: {e}")
        # On error, at least apply deterministic transforms
        return {"current_text": transform_text(text)}


def evaluator_node(state: HumanizerState) -> dict:
    """Evaluator - scores the refined text."""
    text = state.get("current_text", "")
    iteration = state.get("iteration", 0) + 1
    original_paragraphs = state.get("original_paragraphs", [])
    
    print(f"[EVALUATOR] Scoring iteration {iteration}...")
    
    # Track tokens
    input_tokens = estimate_tokens(text[:3000])
    output_tokens = 0
    
    # Check structure preservation
    current_paragraphs = split_into_paragraphs(text)
    structure_preserved = len(current_paragraphs) == len(original_paragraphs) if original_paragraphs else True
    
    try:
        llm = get_evaluator_model()
        prompt = EVALUATOR_PROMPT.format(text=text[:3000])
        response = llm.invoke(prompt)
        
        output_tokens = estimate_tokens(response.content)
        
        # Parse JSON with robust error handling
        result = parse_json_safely(response.content, default={
            "ai_score": 5,
            "quality_score": 5,
            "passed": False
        })
        
        ai_score = int(result.get("ai_score", 5))
        quality_score = int(result.get("quality_score", 5))
        passed = result.get("passed", False)
        
        # Clamp scores
        ai_score = max(1, min(10, ai_score))
        quality_score = max(1, min(10, quality_score))
        
        print(f"[EVALUATOR] AI: {ai_score}/10, Quality: {quality_score}/10, Passed: {passed}")
        print(f"[EVALUATOR] Structure preserved: {structure_preserved} ({len(current_paragraphs)} paragraphs)")
        print(f"[EVALUATOR] Tokens - Input: {input_tokens}, Output: {output_tokens}")
        
        # Update token usage
        token_usage = list(state.get("token_usage", []))
        token_usage.append({
            "node": "evaluator",
            "iteration": iteration,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "model": "qwen3-32b"
        })
        
        # Update history
        history = list(state.get("history", []))
        history.append({
            "iteration": iteration,
            "ai_score": ai_score,
            "quality_score": quality_score,
            "passed": passed,
            "text_length": len(text),
            "structure_preserved": structure_preserved,
            "paragraph_count": len(current_paragraphs)
        })
        
        return {
            "ai_score": ai_score,
            "quality_score": quality_score,
            "iteration": iteration,
            "history": history,
            "token_usage": token_usage,
            "total_input_tokens": state.get("total_input_tokens", 0) + input_tokens,
            "total_output_tokens": state.get("total_output_tokens", 0) + output_tokens
        }
        
    except Exception as e:
        print(f"[EVALUATOR] Error: {e}")
        return {
            "ai_score": 5,
            "quality_score": 5,
            "iteration": iteration
        }


def should_continue(state: HumanizerState) -> str:
    """Gate: decide whether to loop or finish."""
    ai_score = state.get("ai_score", 10)
    quality_score = state.get("quality_score", 0)
    iteration = state.get("iteration", 0)
    max_iter = state.get("max_iterations", 3)
    
    print(f"[GATE] AI: {ai_score}, Quality: {quality_score}, Iter: {iteration}/{max_iter}")
    
    # Pass conditions
    if ai_score <= 3 and quality_score >= 7:
        print("[GATE] ✓ PASSED - Text is humanized!")
        return "end"
    
    # Max iterations
    if iteration >= max_iter:
        print(f"[GATE] Max iterations ({max_iter}) reached")
        return "end"
    
    # Continue looping
    print("[GATE] → Continuing to next iteration")
    return "continue"


# =============================================================================
# GRAPH CONSTRUCTION
# =============================================================================

def create_humanizer_graph():
    """Create the humanization loop graph."""
    
    graph = StateGraph(HumanizerState)
    
    # Add nodes
    graph.add_node("critic", critic_node)
    graph.add_node("refiner", refiner_node)
    graph.add_node("evaluator", evaluator_node)
    
    # Set entry point
    graph.set_entry_point("critic")
    
    # Add edges
    graph.add_edge("critic", "refiner")
    graph.add_edge("refiner", "evaluator")
    
    # Conditional edge from evaluator
    graph.add_conditional_edges(
        "evaluator",
        should_continue,
        {
            "continue": "critic",  # Loop back
            "end": END
        }
    )
    
    return graph.compile()


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================

def humanize_text(text: str, max_iterations: int = 3) -> dict:
    """Main entry point for text humanization."""
    
    print(f"\n{'='*60}")
    print(f"[START] Humanizing {len(text)} characters (max {max_iterations} iterations)")
    print(f"{'='*60}")
    
    # Split text into paragraphs for structure tracking
    original_paragraphs = split_into_paragraphs(text)
    print(f"[START] Original structure: {len(original_paragraphs)} paragraphs")
    
    # Initialize state with structure info and token tracking
    initial_state = {
        "input_text": text,
        "current_text": text,
        "original_paragraphs": original_paragraphs,
        "critique": {},
        "ai_score": 10,
        "quality_score": 0,
        "iteration": 0,
        "max_iterations": max_iterations,
        "history": [],
        "total_input_tokens": 0,
        "total_output_tokens": 0,
        "token_usage": []
    }
    
    # Run the graph
    graph = create_humanizer_graph()
    final_state = graph.invoke(initial_state)
    
    # Calculate costs (approximate pricing per 1M tokens)
    # Groq pricing varies by model - using estimates
    COST_PER_MILLION_INPUT = {
        "llama-4-maverick-17b-128e-instruct": 0.20,  # Critic
        "gpt-oss-120b": 0.59,  # Refiner (primary)
        "kimi-k2-instruct": 0.20,  # Refiner (backup)
        "qwen3-32b": 0.20,  # Evaluator
    }
    COST_PER_MILLION_OUTPUT = {
        "llama-4-maverick-17b-128e-instruct": 0.20,
        "gpt-oss-120b": 0.79,
        "kimi-k2-instruct": 0.60,
        "qwen3-32b": 0.20,
    }
    
    # Calculate cost from token usage
    total_cost = 0.0
    token_usage = final_state.get("token_usage", [])
    for usage in token_usage:
        model = usage.get("model", "unknown")
        input_cost = (usage.get("input_tokens", 0) / 1_000_000) * COST_PER_MILLION_INPUT.get(model, 0.20)
        output_cost = (usage.get("output_tokens", 0) / 1_000_000) * COST_PER_MILLION_OUTPUT.get(model, 0.20)
        total_cost += input_cost + output_cost
    
    # Check structure preservation
    final_paragraphs = split_into_paragraphs(final_state.get("current_text", ""))
    structure_preserved = len(final_paragraphs) == len(original_paragraphs)
    
    # Extract results
    result = {
        "original_text": text,
        "humanized_text": final_state.get("current_text", text),
        "iterations": final_state.get("iteration", 0),
        "final_ai_score": final_state.get("ai_score", 10),
        "final_quality_score": final_state.get("quality_score", 0),
        "passed": final_state.get("ai_score", 10) <= 3 and final_state.get("quality_score", 0) >= 7,
        "history": final_state.get("history", []),
        # Structure info
        "original_paragraph_count": len(original_paragraphs),
        "final_paragraph_count": len(final_paragraphs),
        "structure_preserved": structure_preserved,
        # Token usage and cost
        "total_input_tokens": final_state.get("total_input_tokens", 0),
        "total_output_tokens": final_state.get("total_output_tokens", 0),
        "total_tokens": final_state.get("total_input_tokens", 0) + final_state.get("total_output_tokens", 0),
        "token_usage": token_usage,
        "estimated_cost_usd": round(total_cost, 6)
    }
    
    print(f"\n{'='*60}")
    print(f"[DONE] Final AI Score: {result['final_ai_score']}/10")
    print(f"[DONE] Final Quality: {result['final_quality_score']}/10")
    print(f"[DONE] Iterations: {result['iterations']}")
    print(f"[DONE] Structure preserved: {structure_preserved} ({len(original_paragraphs)} → {len(final_paragraphs)} paragraphs)")
    print(f"[DONE] Total tokens: {result['total_tokens']} (in: {result['total_input_tokens']}, out: {result['total_output_tokens']})")
    print(f"[DONE] Estimated cost: ${result['estimated_cost_usd']:.6f}")
    print(f"{'='*60}\n")
    
    return result
