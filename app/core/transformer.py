"""Post-processing text transformations to ensure AI patterns are removed."""
import re
import random


# AI vocabulary with replacements
AI_WORD_REPLACEMENTS = {
    # Common AI words
    r'\bdelve\b': ['dig into', 'explore', 'look at'],
    r'\bdelving\b': ['digging into', 'exploring', 'looking at'],
    r'\btapestry\b': ['mix', 'blend', 'combination'],
    r'\blandscape\b': ['field', 'area', 'scene'],
    r'\bunleash\b': ['release', 'unlock', 'free up'],
    r'\bfoster\b': ['build', 'grow', 'encourage'],
    r'\bparamount\b': ['key', 'critical', 'top'],
    r'\bunderscores?\b': ['shows', 'highlights', 'points to'],
    r'\bgame-?changer\b': ['breakthrough', 'shift', 'turning point'],
    r'\bmultifaceted\b': ['complex', 'many-sided', 'varied'],
    r'\bholistic\b': ['complete', 'full', 'all-around'],
    r'\bleverage\b': ['use', 'apply', 'put to work'],
    r'\bleveraging\b': ['using', 'applying', 'putting to work'],
    r'\bsynergy\b': ['teamwork', 'cooperation', 'combined effort'],
    r'\brobust\b': ['strong', 'solid', 'proven'],
    r'\bstreamline\b': ['simplify', 'speed up', 'make easier'],
    r'\bcutting-?edge\b': ['latest', 'newest', 'advanced'],
    r'\brevolutionary\b': ['groundbreaking', 'major', 'new'],
    r'\btransformative\b': ['powerful', 'game-changing', 'major'],
    r'\bcomprehensive\b': ['thorough', 'full', 'detailed'],
    r'\bfacilitate\b': ['help', 'enable', 'make possible'],
    r'\bfacilitates\b': ['helps', 'enables', 'makes possible'],
    r'\butilize\b': ['use'],
    r'\butilizing\b': ['using'],
    r'\butilization\b': ['use'],
    r'\bpivotal\b': ['key', 'central', 'critical'],
    r'\bembark\b': ['start', 'begin', 'set out'],
    r'\brealm\b': ['area', 'field', 'world'],
    r'\bbeacon\b': ['guide', 'light', 'example'],
    r'\bintricate\b': ['complex', 'detailed', 'elaborate'],
    r'\bnuanced\b': ['subtle', 'detailed', 'fine'],
    r'\bparadigm\b': ['model', 'approach', 'way'],
    r'\becosystem\b': ['system', 'network', 'environment'],
    r'\bseamlessly\b': ['smoothly', 'easily', 'naturally'],
    r'\bharness\b': ['use', 'capture', 'tap into'],
    r'\bspearhead\b': ['lead', 'drive', 'head up'],
    r'\bcommendable\b': ['impressive', 'solid', 'strong'],
    r'\bmeticulous\b': ['careful', 'detailed', 'thorough'],
    r'\bintrinsic\b': ['built-in', 'natural', 'core'],
    r'\btestament\b': ['proof', 'evidence', 'sign'],
    r'\bcrucial\b': ['key', 'important', 'critical'],
    r'\bvital\b': ['key', 'important', 'critical'],
    r'\bessential\b': ['key', 'important', 'needed'],
    r'\bsignificant\b': ['major', 'big', 'notable'],
    r'\bremarkable\b': ['notable', 'impressive', 'striking'],
    r'\binnovative\b': ['new', 'fresh', 'creative'],
    r'\bnavigate\b': ['work through', 'handle', 'deal with'],
    r'\bnavigating\b': ['working through', 'handling', 'dealing with'],
    r'\bplethora\b': ['many', 'lots of', 'a range of'],
    r'\bmyriad\b': ['many', 'countless', 'lots of'],
    r'\bunderpinning\b': ['supporting', 'behind', 'driving'],
}

# Connector phrases to remove or transform
CONNECTOR_PATTERNS = [
    (r'^Moreover,?\s*', ['Also, ', 'And ', '']),
    (r'^Furthermore,?\s*', ['Plus, ', 'And ', '']),
    (r'^Additionally,?\s*', ['Also, ', '']),
    (r'^In addition,?\s*', ['Also, ', '']),
    (r'^Consequently,?\s*', ['So ', 'As a result, ', '']),
    (r'^Nevertheless,?\s*', ['Still, ', 'But ', 'Yet ']),
    (r'^However,?\s*', ['But ', 'Still, ', 'Yet ']),
    (r'^Therefore,?\s*', ['So ', '']),
    (r'^Thus,?\s*', ['So ', '']),
    (r'^Hence,?\s*', ['So ', '']),
    (r'^In conclusion,?\s*', ['Bottom line: ', 'To sum up: ', '']),
    (r'^To summarize,?\s*', ['In short: ', '']),
    (r'^That being said,?\s*', ['But ', 'Still, ', '']),
    (r'^It is worth noting that\s*', ['Note: ', '']),
    (r'^It should be noted that\s*', ['Note: ', '']),
    (r'^It is important to note that\s*', ['']),
    (r'^It is important to understand that\s*', ['']),
]

# Hedging patterns to remove
HEDGING_PATTERNS = [
    (r'\bcould potentially\b', 'can'),
    (r'\bmight possibly\b', 'might'),
    (r'\bperhaps potentially\b', 'maybe'),
    (r'\bone might argue that\b', 'some say'),
    (r'\bit could be said that\b', ''),
    (r'\bit could be argued that\b', 'some argue'),
    (r'\bit appears that\b', ''),
    (r'\bit seems that\b', ''),
    (r'\bit is believed that\b', 'many believe'),
    (r'\bin many cases,?\s*', 'often, '),
    (r'\bin some cases,?\s*', 'sometimes, '),
    (r'\bgenerally speaking,?\s*', ''),
    (r'\bas a general rule,?\s*', 'usually, '),
    (r'\bfor the most part,?\s*', 'mostly, '),
    (r'\bby and large,?\s*', 'mostly, '),
    (r'\bit is important to note that\s*', ''),
    (r'\bit is worth noting that\s*', ''),
    (r'\bit should be noted that\s*', ''),
    (r'\bit is important to understand that\s*', ''),
    (r'\bit is essential to recognize that\s*', ''),
    (r'\bit is crucial to understand that\s*', ''),
    (r'\bone could argue that\b', ''),
    (r'\bone might say that\b', ''),
    (r'\barguably,?\s*', ''),
    (r'\bseemingly,?\s*', ''),
    (r'\bapparently,?\s*', ''),
    (r'\bpresumably,?\s*', ''),
    (r'\bostensibly,?\s*', ''),
]

# Nominalization patterns (convert nouns back to verbs)
NOMINALIZATION_PATTERNS = [
    (r'\bmade a decision\b', 'decided'),
    (r'\bmake a decision\b', 'decide'),
    (r'\bmaking a decision\b', 'deciding'),
    (r'\bconducted an analysis\b', 'analyzed'),
    (r'\bconduct an analysis\b', 'analyze'),
    (r'\bgave consideration to\b', 'considered'),
    (r'\bgive consideration to\b', 'consider'),
    (r'\btook action\b', 'acted'),
    (r'\btake action\b', 'act'),
    (r'\bhad a discussion\b', 'discussed'),
    (r'\bhave a discussion\b', 'discuss'),
    (r'\bperformed an evaluation\b', 'evaluated'),
    (r'\bperform an evaluation\b', 'evaluate'),
    (r'\breached a conclusion\b', 'concluded'),
    (r'\breach a conclusion\b', 'conclude'),
    (r'\bprovided assistance\b', 'helped'),
    (r'\bprovide assistance\b', 'help'),
    (r'\boffered guidance\b', 'guided'),
    (r'\boffer guidance\b', 'guide'),
    (r'\bthe implementation of\b', 'implementing'),
    (r'\bthe utilization of\b', 'using'),
    (r'\bthe development of\b', 'developing'),
    (r'\bthe establishment of\b', 'establishing'),
    (r'\bthe achievement of\b', 'achieving'),
    (r'\bthe examination of\b', 'examining'),
    (r'\bthe investigation of\b', 'investigating'),
    (r'\bthe enhancement of\b', 'improving'),
    (r'\bthe optimization of\b', 'optimizing'),
    (r'\bthe facilitation of\b', 'helping'),
]


def replace_ai_words(text: str) -> str:
    """Replace AI vocabulary with human alternatives."""
    for pattern, replacements in AI_WORD_REPLACEMENTS.items():
        if isinstance(replacements, list):
            replacement = random.choice(replacements)
        else:
            replacement = replacements
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    return text


def fix_connectors(text: str) -> str:
    """Remove or replace connector abuse at sentence starts."""
    sentences = re.split(r'(?<=[.!?])\s+', text)
    fixed = []
    
    for sentence in sentences:
        for pattern, replacements in CONNECTOR_PATTERNS:
            match = re.match(pattern, sentence, re.IGNORECASE)
            if match:
                replacement = random.choice(replacements)
                sentence = re.sub(pattern, replacement, sentence, count=1, flags=re.IGNORECASE)
                break
        fixed.append(sentence)
    
    return ' '.join(fixed)


def remove_hedging(text: str) -> str:
    """Remove hedging language."""
    for pattern, replacement in HEDGING_PATTERNS:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    
    # Clean up double spaces
    text = re.sub(r'\s{2,}', ' ', text)
    return text


def add_contractions(text: str) -> str:
    """Convert formal language to contractions."""
    contractions = [
        (r'\bdo not\b', "don't"),
        (r'\bdoes not\b', "doesn't"),
        (r'\bdid not\b', "didn't"),
        (r'\bwill not\b', "won't"),
        (r'\bwould not\b', "wouldn't"),
        (r'\bcould not\b', "couldn't"),
        (r'\bshould not\b', "shouldn't"),
        (r'\bcan not\b', "can't"),
        (r'\bcannot\b', "can't"),
        (r'\bI am\b', "I'm"),
        (r'\byou are\b', "you're"),
        (r'\bthey are\b', "they're"),
        (r'\bwe are\b', "we're"),
        (r'\bit is\b', "it's"),
        (r'\bthat is\b', "that's"),
        (r'\bwhat is\b', "what's"),
        (r'\bthere is\b', "there's"),
        (r'\bhere is\b', "here's"),
        (r'\bI have\b', "I've"),
        (r'\byou have\b', "you've"),
        (r'\bthey have\b', "they've"),
        (r'\bwe have\b', "we've"),
        (r'\bI will\b', "I'll"),
        (r'\byou will\b', "you'll"),
        (r'\bthey will\b', "they'll"),
        (r'\bwe will\b', "we'll"),
        (r'\bI would\b', "I'd"),
        (r'\byou would\b', "you'd"),
        (r'\bthey would\b', "they'd"),
        (r'\bwe would\b', "we'd"),
        (r'\blet us\b', "let's"),
    ]
    
    for pattern, replacement in contractions:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    
    return text


def fix_passive_voice(text: str) -> str:
    """Fix common passive voice patterns."""
    patterns = [
        (r'\bwas conducted by\b', 'conducted'),
        (r'\bwere conducted by\b', 'conducted'),
        (r'\bwas performed by\b', 'performed'),
        (r'\bwas discovered by\b', 'discovered'),
        (r'\bhas been shown to\b', 'shows'),
        (r'\bhas been found to\b', 'shows'),
        (r'\bcan be seen\b', 'shows'),
        (r'\bis considered to be\b', 'is'),
        (r'\bwas found to be\b', 'was'),
        (r'\bit was determined that\b', 'we found'),
        (r'\bit has been established that\b', 'we know'),
        (r'\bit has been demonstrated that\b', 'research shows'),
    ]
    
    for pattern, replacement in patterns:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    
    return text


def fix_nominalizations(text: str) -> str:
    """Convert nominalizations (nouns) back to active verbs."""
    for pattern, replacement in NOMINALIZATION_PATTERNS:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    return text


def fix_dashes(text: str) -> str:
    """Replace em-dashes and excessive dashes with proper punctuation."""
    # Replace em-dash with comma or period depending on context
    # Em-dash at end of clause before continuation → comma
    text = re.sub(r'\s*—\s*', ', ', text)
    text = re.sub(r'\s*–\s*', ', ', text)  # en-dash too
    
    # Fix double dashes
    text = re.sub(r'\s*--\s*', ', ', text)
    
    # Fix multiple commas in a row
    text = re.sub(r',\s*,', ',', text)
    
    # Fix comma before period
    text = re.sub(r',\s*\.', '.', text)
    
    return text


def transform_text(text: str) -> str:
    """Apply all transformations to humanize text."""
    # Apply transformations in order of importance
    text = replace_ai_words(text)      # 1. Remove AI vocabulary
    text = fix_connectors(text)         # 2. Fix connector abuse
    text = remove_hedging(text)         # 3. Remove hedging language
    text = fix_nominalizations(text)    # 4. Denominalize (nouns→verbs)
    text = add_contractions(text)       # 5. Add contractions
    text = fix_passive_voice(text)      # 6. Fix passive voice
    text = fix_dashes(text)             # 7. Fix dash overuse
    
    # Final cleanup
    text = re.sub(r'\s{2,}', ' ', text)         # Remove double spaces
    text = re.sub(r'\s+([.,!?])', r'\1', text)  # Fix space before punctuation
    
    return text
