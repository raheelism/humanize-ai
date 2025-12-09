"""Specialized prompts for parallel multi-critic architecture."""

# =============================================================================
# PARALLEL CRITIC PROMPTS (Each focuses on ONE area)
# =============================================================================

VOCAB_CRITIC_PROMPT = """Analyze ONLY for AI vocabulary. Find ALL AI-flagged words.

TEXT:
{text}

AI WORDS TO FIND:
delve, tapestry, landscape, unleash, foster, paramount, underscores, game-changer, 
multifaceted, holistic, leverage, synergy, robust, streamline, cutting-edge, 
revolutionary, transformative, comprehensive, facilitate, utilize, pivotal, embark, 
realm, beacon, intricate, nuanced, paradigm, ecosystem, seamlessly, harness, 
spearhead, commendable, meticulous, intrinsic, testament, Moreover, Furthermore, 
Additionally, crucial, vital, essential, significant, remarkable, innovative

For each word found, suggest a human alternative."""

STRUCTURE_CRITIC_PROMPT = """Analyze ONLY for sentence structure issues.

TEXT:
{text}

DETECT:
1. UNIFORM SENTENCES: Similar length (15-25 words), same pattern
2. NOMINALIZATION: "The implementation of" → "implemented"
3. PASSIVE VOICE: "was conducted by" → "conducted"
4. MISSING VARIETY: No short punchy sentences, no long flowing ones

Rate burstiness: 1=monotonous, 10=varied
Rate structure: 1=natural, 10=robotic"""

HEDGING_CRITIC_PROMPT = """Analyze ONLY for hedging and connector abuse.

TEXT:
{text}

HEDGING PATTERNS:
- "It is important to note that..."
- "could potentially", "might possibly"
- "One might argue", "It could be said"
- "arguably", "seemingly", "perhaps"
- "It appears that", "It seems like"

CONNECTOR ABUSE:
- Moreover, Furthermore, Additionally
- However, Nevertheless, Consequently
- In conclusion, That being said
- It is worth noting, On the other hand

Rate hedging: 1=direct, 10=evasive"""

QUALITY_CRITIC_PROMPT = """Analyze ONLY for quality and engagement.

TEXT:
{text}

DETECT:
1. SENSORY GAPS: Abstract claims without physical grounding
   Bad: "Stress is harmful" → Good: "Stress knots your shoulders"
   
2. MISSING SPECIFICS: Generic claims without examples/numbers
   Bad: "Many studies show" → Good: "A 2023 Stanford study found"

3. ENGAGEMENT: Is it interesting to read? Memorable?

Suggest specific improvements for engagement."""

COHERENCE_CRITIC_PROMPT = """Analyze ONLY for coherence and flow.

TEXT:
{text}

DETECT:
1. FLOW ISSUES: Abrupt transitions, disconnected ideas
2. TONE SHIFTS: Inconsistent voice (formal→casual→formal)
3. CLARITY: Confusing sentences, unclear referents

Rate coherence: 1=smooth flow, 10=disjointed"""

# =============================================================================
# OPTIMIZER PROMPT (Uses merged critiques)
# =============================================================================

OPTIMIZER_PROMPT = """You are a veteran journalist and ghostwriter. Your job: take this AI-generated text and rewrite it so it reads like YOU wrote it—natural, punchy, human.

ORIGINAL TEXT:
---
{text}
---

ISSUES FOUND:
{critique}

═══════════════════════════════════════════════════════════════════════════════
YOUR REWRITE RULES (FOLLOW EXACTLY):
═══════════════════════════════════════════════════════════════════════════════

VOCABULARY - Find and REPLACE every instance:
• delve → dig into, explore
• tapestry/landscape → (delete entirely)  
• leverage → use, apply
• robust → solid, strong, proven
• holistic → full, complete, all-around
• utilize → use (always)
• comprehensive → thorough, full
• facilitate → help, enable, make possible
• transformative → game-changing, powerful
• paramount → key, critical
• foster → build, grow, encourage
• pivotal → key, turning point
• embark → start, begin
• realm → area, field, world
• beacon → guide, light
• intricate/nuanced → complex, detailed
• paradigm → model, approach
• ecosystem → system, network
• seamlessly → smoothly, easily
• harness → use, capture
• meticulous → careful, detailed
• intrinsic → built-in, natural
• testament → proof, evidence
• Moreover/Furthermore/Additionally → (delete, start new sentence)
• crucial/vital/essential → important, key, matters

SENTENCE STRUCTURE - Mix these patterns:
• 2-5 word punch: "Sleep matters. Period."
• 8-12 word statement: "Your brain files memories while you dream."
• 20-30 word detail: "When you pull an all-nighter, your hippocampus—the memory center—literally shrinks, making it harder to form new connections."
• 1-word fragment: "Gone." "Done." "Finally."

HEDGING - DELETE all of these:
• "It is important to note that" → (delete)
• "could potentially" → "can" or "will"
• "One might argue" → "Some say" or just state it
• "It appears that" → (delete, just state fact)
• "arguably" → (delete)
• "It is worth noting" → (delete)

HUMAN TOUCHES - ADD these:
• Start some sentences with "And" or "But"
• Use contractions: don't, can't, won't, it's, that's
• Add specifics: "a 2023 MIT study" instead of "research shows"
• Include sensory details: "the cold weight of your phone at 3am"
• Use active voice: "Researchers found" not "It was found"
• Add opinions: "Here's the thing:" or "Look,"
• Use casual phrases: "turns out," "thing is," "the kicker?"

QUALITY - MAINTAIN:
• Keep the core message and key points
• Ensure logical flow between ideas
• Make it more engaging, not less
• Keep similar length (±20%)

═══════════════════════════════════════════════════════════════════════════════
OUTPUT: Write the rewritten text directly. No preamble. No "Here is the rewritten text." Just start with the content.
═══════════════════════════════════════════════════════════════════════════════"""

# =============================================================================
# EVALUATOR PROMPT
# =============================================================================

EVALUATOR_PROMPT = """Evaluate this text for AI detection AND quality.

TEXT:
---
{text}
---

EVALUATION CRITERIA:

1. AI DETECTION (1=human, 10=AI):
   - Any AI vocabulary? (delve, leverage, robust, holistic)
   - Hedging? (could potentially, it appears)
   - Connector abuse? (Moreover, Furthermore)
   - Uniform sentence structure?
   
2. QUALITY (1=poor, 10=excellent):
   - Engaging to read?
   - Clear and coherent?
   - Has sensory details?
   - Specific examples/numbers?

PASS CRITERIA: AI score ≤ 3 AND Quality score ≥ 7

List any remaining issues that need fixing."""

# =============================================================================
# LEGACY COMPATIBILITY
# =============================================================================
CRITIC_PROMPT = VOCAB_CRITIC_PROMPT
REFINER_PROMPT = OPTIMIZER_PROMPT
FULL_HUMANIZE_PROMPT = OPTIMIZER_PROMPT
VOCABULARY_PURGE_PROMPT = VOCAB_CRITIC_PROMPT
STRUCTURE_TRANSFORM_PROMPT = STRUCTURE_CRITIC_PROMPT
HUMAN_VOICE_PROMPT = QUALITY_CRITIC_PROMPT

WRITER_PROMPT = """Write like an experienced human writer.

BANNED: delve, tapestry, leverage, robust, holistic, utilize, comprehensive, Moreover, Furthermore

REQUIRED: Vary sentences, use contractions, add sensory details, be direct

Task: {task}"""


