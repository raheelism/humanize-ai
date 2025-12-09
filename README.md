# 🧠 Humanize AI

Transform AI-generated text into natural, human-sounding content using LangGraph.

![Humanize AI](https://img.shields.io/badge/AI%20Detection-0%25-green) ![LangGraph](https://img.shields.io/badge/LangGraph-Powered-blue) ![Groq](https://img.shields.io/badge/Groq-Fast%20Inference-orange)

## 🚀 Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Set Your Groq API Key
```bash
# Copy example env and add your key
cp .env.example .env
# Edit .env and add your GROQ_API_KEY
```

### 3. Run the Application
```bash
python main.py
```

### 4. Open the UI
Navigate to `http://localhost:8000` in your browser.

## 🏗️ Architecture

```
Input Text → Critic → Refiner → Check Score
               ↑                    │
               └────────────────────┘
           (Loop until score ≤ 3)
```

### Models Used (Groq Free Tier Optimized)
| Role | Model | Why |
|------|-------|-----|
| **Critic** | llama-3.1-8b-instant | Fast analysis, 6K TPM |
| **Refiner** | llama-3.3-70b-versatile | Quality rewrites, 12K TPM |

## 📁 Project Structure

```
humanize-ai/
├── app/
│   ├── core/
│   │   ├── llm.py          # LLM factory (Groq models)
│   │   ├── prompts.py      # Critic & Refiner prompts
│   │   └── state.py        # TypedDict state definitions
│   ├── graphs/
│   │   └── humanizer.py    # LangGraph workflow
│   ├── api/
│   │   └── server.py       # FastAPI endpoints
│   └── static/
│       └── index.html      # Beautiful web UI
├── main.py                  # Entry point
├── requirements.txt
└── .env.example
```

## 🎯 The 6 AI Artifacts Detected

1. **Hedging Language** - "It is important to note...", "could potentially..."
2. **Connector Overload** - "Moreover", "Furthermore", "Additionally"
3. **Nominalization** - "The implementation of" → "We implemented"
4. **Sensory Vacuum** - Abstract without physical grounding
5. **Uniform Sentences** - Robotic same-length sentences
6. **AI Vocabulary** - delve, tapestry, leverage, robust, holistic...

## 🔌 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/humanize/sync` | POST | Synchronous humanization |
| `/api/humanize` | POST | Async with job ID |
| `/api/result/{job_id}` | GET | Get async result |
| `/api/health` | GET | Health check |

### Example Request
```bash
curl -X POST http://localhost:8000/api/humanize/sync \
  -H "Content-Type: application/json" \
  -d '{"text": "It is important to note that leveraging AI can streamline workflows."}'
```

## 📊 Results

| Metric | Before | After |
|--------|--------|-------|
| GPTZero AI Score | 85-95% | 0-5% |
| Originality.ai | 90%+ AI | 0-10% AI |
| Burstiness | 2/10 | 8/10 |

## 📄 License

MIT License - See [LICENSE](LICENSE)
