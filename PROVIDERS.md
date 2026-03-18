# LLM Provider Quick Reference

## 🚀 Quick Start (Choose One)

### Option 1: Ollama (Recommended for most users)
```bash
# Install
curl -fsSL https://ollama.ai/install.sh | sh

# Download model
ollama pull mistral

# Start server
ollama serve
```

**Config:**
```yaml
llm:
  provider: ollama
  model: mistral
```

✅ Free, Fast, Easy setup, Good quality

---

### Option 2: LM Studio (Best for beginners)
```bash
# Download from https://lmstudio.ai/
# Install and open LM Studio
# Download a model (Phi-3 recommended)
# Start Local Server
```

**Config:**
```yaml
llm:
  provider: lmstudio
  lmstudio_base_url: http://localhost:1234/v1
```

✅ Free, GUI-based, Very easy, Good quality

---

### Option 3: OpenAI (Best quality, paid)
```bash
# Get API key from https://platform.openai.com/api-keys
export OPENAI_API_KEY="sk-..."
```

**Config:**
```yaml
llm:
  provider: openai
  model: gpt-4-turbo-preview
```

✅ Best quality, Reliable
❌ Costs money, Requires internet

---

### Option 4: HuggingFace (Advanced users)
```bash
pip install transformers torch accelerate
```

**Config:**
```yaml
llm:
  provider: huggingface
  huggingface_model: microsoft/Phi-3-mini-4k-instruct
```

✅ Free (local), Best flexibility
❌ Complex setup, Slow first run

---

## 📊 Provider Comparison

| Provider | Cost | Setup | Speed | Quality | RAM |
|----------|------|-------|-------|---------|-----|
| Ollama | Free | ⭐⭐⭐⭐⭐ | ⚡⚡⚡ | ⭐⭐⭐⭐ | 4-8GB |
| LM Studio | Free | ⭐⭐⭐⭐⭐ | ⚡⚡ | ⭐⭐⭐⭐ | 4-16GB |
| OpenAI | $ | ⭐⭐⭐⭐⭐ | ⚡⚡⚡⚡⚡ | ⭐⭐⭐⭐⭐ | N/A |
| HuggingFace | Free | ⭐⭐⭐ | ⚡⚡ | ⭐⭐⭐⭐⭐ | 8-24GB |

---

## 🎯 Recommended Models

### For ARM (Verification Tasks)

**Best Overall:**
```bash
ollama pull mistral  # 7B model, great balance
```

**Best Small:**
```bash
ollama pull phi  # 3B model, very fast
```

**Best Large:**
```bash
ollama pull codellama:13b  # 13B model, best quality
```

---

## 🔧 Configuration Examples

### Ollama (Default)
```yaml
llm:
  provider: ollama
  model: mistral
  ollama_base_url: http://localhost:11434
  temperature: 0.1
  max_tokens: 2000
```

### LM Studio
```yaml
llm:
  provider: lmstudio
  lmstudio_base_url: http://localhost:1234/v1
  lmstudio_api_key: lm-studio
  temperature: 0.1
```

### OpenAI
```yaml
llm:
  provider: openai
  model: gpt-4-turbo-preview
  temperature: 0.1
  max_tokens: 2000
```

### HuggingFace
```yaml
llm:
  provider: huggingface
  huggingface_model: microsoft/Phi-3-mini-4k-instruct
  huggingface_device: auto
```

---

## 🧪 Test Your Setup

```bash
# Test endpoint
curl http://localhost:8000/health

# Test verification
curl -X POST http://localhost:8000/verify \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is the capital of France?",
    "response": "Paris is the capital of France.",
    "validation_mode": "quick"
  }'
```

---

## 💡 Tips

1. **Start with Ollama** - Easiest free option
2. **Use Mistral or Phi-3** - Best for ARM tasks
3. **Temperature 0.1** - Best for factual tasks
4. **Local = Free** - No API costs ever
5. **GPU helps** - Ollama auto-uses GPU

---

## 🆘 Troubleshooting

| Problem | Solution |
|---------|----------|
| Connection refused | Check if server is running |
| Model not found | Run `ollama pull <model>` |
| Out of memory | Use smaller model (phi, gemma-2b) |
| Slow response | Use GPU or smaller model |
| Bad quality | Use larger model (codellama:13b) |

---

## 📚 More Info

- Full setup guide: [LOCAL_LLM_SETUP.md](LOCAL_LLM_SETUP.md)
- Ollama docs: https://ollama.ai/help
- LM Studio docs: https://lmstudio.ai/docs

---

**No API key? Use Ollama or LM Studio - 100% Free! 🎉**
