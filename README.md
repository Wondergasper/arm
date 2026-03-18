# AI Reliability Middleware (ARM)

**Multi-Stage Response Validation System for AI Reliability**

ARM is a production-ready middleware that sits between your application and AI models, providing comprehensive validation, hallucination detection, and confidence scoring for AI-generated responses.

## 🎯 Features

- **Multi-Stage Response Validation (MSRV)**: 5-stage pipeline for comprehensive verification
- **Claim Extraction**: Automatically extract verifiable claims from AI responses
- **Evidence Retrieval**: Multi-source evidence gathering (Wikipedia, vector DB, knowledge graphs)
- **Semantic Verification**: Embedding-based consistency checking
- **Confidence Calibration**: Multi-signal confidence scoring
- **Self-Critique**: LLM-based self-review for error detection
- **Production-Ready**: Docker, monitoring, caching, circuit breakers

## 🚀 Quick Start

### Prerequisites

- Python 3.10+
- Docker & Docker Compose (for full stack)
- LLM Provider (choose one):
  - **OpenAI API key** (or other cloud providers)
  - **Ollama** (free, local - recommended)
  - **LM Studio** (free, local with GUI)
  - **HuggingFace** (free/paid, local or cloud)

See [LOCAL_LLM_SETUP.md](LOCAL_LLM_SETUP.md) for free local model setup.

### Installation

1. **Clone the repository**
```bash
git clone <repository-url>
cd arm
```

2. **Install dependencies**
```bash
# Using Poetry (recommended)
poetry install

# Or using pip
pip install -e .
```

3. **Set up environment**
```bash
# Copy example env file
cp .env.example .env

# Add your API keys
export OPENAI_API_KEY="your-key-here"
```

4. **Run with Docker Compose**
```bash
docker-compose up -d
```

The API will be available at `http://localhost:8000`

### Basic Usage

```python
import httpx

# Verify an AI response
response = httpx.post(
    "http://localhost:8000/verify",
    json={
        "query": "Who discovered penicillin?",
        "response": "Penicillin was discovered by Alexander Fleming in 1928.",
        "validation_mode": "standard"
    }
)

result = response.json()
print(f"Confidence: {result['overall_confidence']}")
print(f"Status: {result['overall_status']}")
```

## 📚 API Documentation

### POST /verify

Verify an AI-generated response.

**Request Body:**
```json
{
  "query": "string",
  "response": "string",
  "validation_mode": "quick|standard|deep",
  "context": {},
  "stream": false
}
```

**Response:**
```json
{
  "original_response": "string",
  "verified_response": "string",
  "overall_status": "verified|uncertain|flagged|unverified",
  "overall_confidence": 0.92,
  "claim_verifications": [...],
  "validation_mode": "standard",
  "processing_time_ms": 2340.5,
  "warnings": [],
  "metadata": {}
}
```

### GET /health

Health check endpoint.

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2024-01-15T10:30:00Z",
  "components": {
    "pipeline": true,
    "llm": true,
    "cache": true,
    "database": true
  },
  "version": "0.1.0"
}
```

### GET /metrics

System metrics endpoint.

## 🔧 Configuration

Configuration is managed via `config/config.yaml`:

```yaml
msrv:
  confidence_thresholds:
    high: 0.85
    medium: 0.60
  semantic_similarity:
    verified: 0.85
    uncertain: 0.60
  validation_mode: standard

evidence:
  sources:
    - wikipedia_api
    - vector_db
    - knowledge_graph
  max_sources_per_claim: 3
  timeout_seconds: 5

llm:
  provider: openai
  model: gpt-4-turbo-preview
  temperature: 0.1
```

See `config/config.yaml` for all available options.

## 🏗️ Architecture

ARM implements the Multi-Stage Response Validation (MSRV) pipeline:

```
User Query → AI Model → ARM Pipeline → Verified Response
                           ↓
            [Claim Extraction]
                           ↓
            [Evidence Retrieval]
                           ↓
            [Semantic Verification]
                           ↓
            [Confidence Calibration]
                           ↓
            [Self-Critique]
```

Each stage can be configured independently, and the system supports three validation modes:

- **Quick** (~500ms): Claim extraction + semantic check only
- **Standard** (~2-3s): Full MSRV pipeline (default)
- **Deep** (~5-8s): Full pipeline + cross-model validation

## 🧪 Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=arm --cov-report=html

# Run specific test file
pytest tests/test_msrv_pipeline.py
```

## 🚢 Deployment

### Docker

```bash
# Build image
docker build -t arm:latest .

# Run container
docker run -p 8000:8000 \
  -e OPENAI_API_KEY=$OPENAI_API_KEY \
  arm:latest
```

### Docker Compose (Full Stack)

```bash
docker-compose up -d
```

Includes:
- ARM service (port 8000)
- Redis cache (port 6379)
- PostgreSQL database (port 5432)
- Prometheus monitoring (port 9090)
- Grafana dashboard (port 3000)

### Kubernetes

```bash
kubectl apply -f k8s/
```

## 📊 Monitoring

ARM includes built-in monitoring with Prometheus metrics:

- `arm_verification_requests_total`: Total verification requests
- `arm_verification_duration_seconds`: Request duration histogram
- `arm_confidence_score`: Confidence score distribution
- `arm_claim_status`: Claim verification status counts

Access Grafana at `http://localhost:3000` (admin/admin) for dashboards.

## 🔐 Security

- API authentication via JWT tokens
- Prompt injection detection
- Rate limiting (configurable)
- PII redaction in logs
- TLS 1.3 support

## 📈 Performance

Target metrics (standard mode):
- **Latency**: <2s average
- **Hallucination Detection**: >98% accuracy
- **False Positive Rate**: <5%
- **Cache Hit Rate**: >40%

## 🤝 Contributing

Contributions welcome! Please see CONTRIBUTING.md for guidelines.

## 📝 License

MIT License - see LICENSE file for details.

## 🔗 Links

- **Documentation**: See `ARCHITECTURE.md` for detailed system design
- **API Docs**: http://localhost:8000/docs (Swagger UI)
- **Issues**: GitHub Issues
- **Discussions**: GitHub Discussions

## 💡 Example Use Cases

- **Chatbots**: Verify responses before showing to users
- **Content Generation**: Ensure generated content is factually accurate
- **Search Results**: Validate AI-enhanced search summaries
- **Medical/Legal**: High-confidence validation for critical domains
- **Education**: Fact-check AI tutoring responses

## 🛠️ Development

```bash
# Install dev dependencies
poetry install --with dev

# Run linting
ruff check src/

# Format code
black src/

# Type checking
mypy src/
```

## 📞 Support

For issues, questions, or feedback:
- GitHub Issues for bugs
- GitHub Discussions for questions
- Email: support@arm-project.com

---

**Built with ❤️ for AI Safety and Reliability**
