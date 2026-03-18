# Local LLM Setup Guide

This guide shows how to use ARM with **free local LLM models** (no API keys required).

---

## 🎯 Quick Comparison

| Provider | Setup Difficulty | Speed | Quality | RAM Required |
|----------|-----------------|-------|---------|--------------|
| **Ollama** | ⭐ Easy | ⚡⚡⚡ Fast | ⭐⭐⭐⭐ Good | 4-8 GB |
| **LM Studio** | ⭐⭐ Medium | ⚡⚡ Medium | ⭐⭐⭐⭐ Good | 4-16 GB |
| **HuggingFace** | ⭐⭐⭐ Advanced | ⚡ Slow | ⭐⭐⭐⭐⭐ Best | 8-24 GB |

---

## Option 1: Ollama (Recommended ⭐)

**Easiest setup, good performance**

### Step 1: Install Ollama

**Windows:**
```powershell
# Download from https://ollama.ai/download
# Run the installer
```

**Linux/Mac:**
```bash
curl -fsSL https://ollama.ai/install.sh | sh
```

### Step 2: Download a Model

```bash
# Small model (4GB RAM) - Fast, decent quality
ollama pull llama2

# Medium model (7GB RAM) - Good balance
ollama pull mistral

# Large model (13GB RAM) - Best quality
ollama pull codellama:13b

# Tiny model (2GB RAM) - Very fast, lower quality
ollama pull phi
```

### Step 3: Start Ollama Server

```bash
ollama serve
```

Server runs at: `http://localhost:11434`

### Step 4: Configure ARM

Edit `config/config.yaml`:

```yaml
llm:
  provider: ollama
  model: llama2  # or mistral, codellama, phi
  ollama_base_url: http://localhost:11434
  temperature: 0.1
```

### Step 5: Run ARM

```bash
python -m uvicorn arm.main:app --reload
```

**Done! No API key needed! 🎉**

---

## Option 2: LM Studio

**User-friendly GUI, good for beginners**

### Step 1: Install LM Studio

Download from: https://lmstudio.ai/

### Step 2: Download a Model

1. Open LM Studio
2. Click "Discover" tab
3. Search for a model (e.g., "Phi-3", "Llama-3", "Mistral")
4. Click Download

**Recommended models:**
- `microsoft/Phi-3-mini-4k-instruct` (3.8GB) - Great for ARM
- `meta-llama/Llama-3-8B-Instruct` (4.7GB) - Excellent quality
- `mistralai/Mistral-7B-Instruct-v0.3` (4.1GB) - Good balance

### Step 3: Start Local Server

1. Go to "Local Server" tab
2. Select your downloaded model
3. Click "Start Server"
4. Server runs at: `http://localhost:1234`

### Step 4: Configure ARM

Edit `config/config.yaml`:

```yaml
llm:
  provider: lmstudio
  lmstudio_base_url: http://localhost:1234/v1
  lmstudio_api_key: lm-studio  # Any key works
  temperature: 0.1
```

### Step 5: Run ARM

```bash
python -m uvicorn arm.main:app --reload
```

---

## Option 3: HuggingFace Transformers

**Best quality, requires more setup**

### Step 1: Install Dependencies

```bash
pip install transformers torch accelerate sentencepiece
```

### Step 2: (Optional) Get HuggingFace Token

For some models, you need a token:
1. Create account at https://huggingface.co
2. Go to Settings → Access Tokens
3. Create new token (read access)

### Step 3: Configure ARM

Edit `config/config.yaml`:

```yaml
llm:
  provider: huggingface
  huggingface_model: microsoft/Phi-3-mini-4k-instruct
  huggingface_device: auto  # or 'cuda' for GPU, 'cpu' for CPU
  # huggingface_token: hf_xxx  # Optional: for some models
```

### Step 4: Run ARM

```bash
python -m uvicorn arm.main:app --reload
```

**Note:** First run will download the model (can take 5-30 minutes depending on model size).

---

## 📊 Recommended Models by Hardware

### Low-End (4-8 GB RAM)
| Model | Size | Quality | Speed |
|-------|------|---------|-------|
| Phi-3-mini | 3.8 GB | ⭐⭐⭐⭐ | ⚡⚡⚡ |
| Gemma-2B | 2 GB | ⭐⭐⭐ | ⚡⚡⚡⚡ |
| TinyLlama-1.1B | 1 GB | ⭐⭐ | ⚡⚡⚡⚡⚡ |

### Mid-Range (8-16 GB RAM)
| Model | Size | Quality | Speed |
|-------|------|---------|-------|
| Llama-3-8B | 4.7 GB | ⭐⭐⭐⭐⭐ | ⚡⚡⚡ |
| Mistral-7B | 4.1 GB | ⭐⭐⭐⭐⭐ | ⚡⚡⚡ |
| Phi-3-small | 7 GB | ⭐⭐⭐⭐ | ⚡⚡ |

### High-End (16-32 GB RAM)
| Model | Size | Quality | Speed |
|-------|------|---------|-------|
| Llama-3-70B | 35 GB | ⭐⭐⭐⭐⭐+ | ⚡ |
| Mixtral-8x7B | 26 GB | ⭐⭐⭐⭐⭐ | ⚡⚡ |
| Command-R+ | 30 GB | ⭐⭐⭐⭐⭐ | ⚡ |

---

## 🔧 Troubleshooting

### Ollama Connection Refused

```bash
# Check if Ollama is running
ollama list

# Restart Ollama
ollama serve
```

### Model Not Found

```bash
# Pull the model
ollama pull llama2

# Or update config to use available model
```

### Out of Memory

1. Use a smaller model (Phi-3, Gemma-2B)
2. Close other applications
3. Reduce context length in config

### Slow Performance

1. Use GPU if available (Ollama auto-detects)
2. Use smaller models
3. Enable quantization (e.g., `llama2:7b-q4_0`)

---

## 📈 Performance Tips

### For Best Speed
```yaml
llm:
  provider: ollama
  model: phi  # Smallest, fastest
  temperature: 0.1
```

### For Best Quality
```yaml
llm:
  provider: ollama
  model: codellama:13b  # Larger, better quality
  temperature: 0.1
```

### Balanced (Recommended)
```yaml
llm:
  provider: ollama
  model: mistral  # Good balance
  temperature: 0.1
```

---

## 🧪 Testing Your Setup

```bash
# Test with a simple query
curl -X POST http://localhost:8000/verify \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is 2+2?",
    "response": "2+2 equals 4.",
    "validation_mode": "quick"
  }'
```

---

## 💡 Pro Tips

1. **Ollama is recommended** - Easiest setup, good performance
2. **Start small** - Use Phi-3 or Mistral first, upgrade later
3. **GPU helps** - Ollama auto-uses GPU if available
4. **Quantized models** - Use `-q4_0` or `-q5_0` versions for less RAM
5. **Keep models warm** - Run a test query after starting server

---

## 🆘 Need Help?

- **Ollama docs:** https://ollama.ai/help
- **LM Studio docs:** https://lmstudio.ai/docs
- **HuggingFace docs:** https://huggingface.co/docs

---

**No API keys. No costs. 100% Free. 🎉**
