"""LLM factory functions - Optimized model selection based on Groq rate limits.

Model Selection Strategy:
┌─────────────────────────────────────────────────────────────────────────────┐
│ TASK          │ MODEL                    │ TPM   │ REASON                   │
├─────────────────────────────────────────────────────────────────────────────┤
│ Critic        │ llama-4-maverick-17b     │ 6K    │ Best reasoning for analysis│
│ Refiner       │ gpt-oss-120b             │ 8K    │ Highest quality rewrites  │
│ Evaluator     │ qwen3-32b                │ 6K    │ Strong evaluation skills  │
│ Backup        │ kimi-k2-instruct         │ 10K   │ Alternative high-quality  │
└─────────────────────────────────────────────────────────────────────────────┘
"""
import os
import httpx
from langchain_groq import ChatGroq
from dotenv import load_dotenv

load_dotenv()

# Disable SSL verification for corporate networks
http_client = httpx.Client(verify=False)


def get_critic_model() -> ChatGroq:
    """Llama 4 Maverick 17B - Best reasoning for AI artifact detection.
    
    Best for: Deep analysis and diagnosis (128 experts)
    """
    return ChatGroq(
        model="meta-llama/llama-4-maverick-17b-128e-instruct",
        temperature=0.1,
        api_key=os.getenv("GROQ_API_KEY"),
        max_tokens=2000,
        http_client=http_client
    )


def get_refiner_model() -> ChatGroq:
    """GPT-OSS 120B - Highest quality for text rewriting.
    
    Best for: Creative rewrites with maximum quality.
    Higher temperature (0.9) for more human-like, varied output.
    """
    return ChatGroq(
        model="openai/gpt-oss-120b",
        temperature=0.9,
        api_key=os.getenv("GROQ_API_KEY"),
        max_tokens=8000,
        http_client=http_client
    )


def get_refiner_model_backup() -> ChatGroq:
    """Kimi K2 Instruct - Backup high-quality refiner.
    
    Use when primary model fails or for variety. (10K TPM)
    """
    return ChatGroq(
        model="moonshotai/kimi-k2-instruct",
        temperature=0.9,
        api_key=os.getenv("GROQ_API_KEY"),
        max_tokens=8000,
        http_client=http_client
    )


def get_evaluator_model() -> ChatGroq:
    """Qwen3 32B - Strong evaluation and scoring.
    
    Best for: Accurate AI detection scoring (6K TPM)
    """
    return ChatGroq(
        model="qwen/qwen3-32b",
        temperature=0.1,
        api_key=os.getenv("GROQ_API_KEY"),
        max_tokens=500,
        http_client=http_client
    )


# =============================================================================
# LEGACY ALIASES (for backward compatibility)
# =============================================================================
def get_vocab_critic() -> ChatGroq:
    return get_critic_model()

def get_structure_critic() -> ChatGroq:
    return get_critic_model()

def get_hedging_critic() -> ChatGroq:
    return get_critic_model()

def get_quality_critic() -> ChatGroq:
    return get_critic_model()

def get_coherence_critic() -> ChatGroq:
    return get_critic_model()

def get_optimizer_model() -> ChatGroq:
    return get_refiner_model()
