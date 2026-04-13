# AI Code Review Agent

LangGraph-based PR review agent. Reviews a GitHub pull request diff with a local Ollama model, posts inline comments, a summary, and a check-run status.

## Example 

<img width="721" height="356" alt="image" src="https://github.com/user-attachments/assets/03868d08-441e-4847-b652-a5e23fdb2e26" />




## Quickstart (local dry-run)

```bash
# 1. Install Ollama + pull a code model
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen2.5-coder:7b
ollama serve &

# 2. Install the agent
pip install -e .

# 3. Review a local diff without touching GitHub
git diff main...HEAD > /tmp/sample.diff
review --diff /tmp/sample.diff --dry-run
```

## Review a GitHub PR

```bash
export GITHUB_TOKEN=ghp_...
export GITHUB_REPOSITORY=owner/repo
review --pr 123
```

## GitHub Action

`.github/workflows/review.yml` runs the agent on every PR. Note: installing + pulling an Ollama model on GH-hosted runners is slow; for production use a self-hosted runner with the model pre-pulled.

## Swap the LLM provider

`src/code_review_agent/llm/base.py` defines the `LLMProvider` protocol. To add Anthropic/OpenAI later, implement `chat()` and wire it up in `cli.py`. No agent/graph changes required.

## Tests

```bash
pip install -e ".[dev]"
pytest
```
