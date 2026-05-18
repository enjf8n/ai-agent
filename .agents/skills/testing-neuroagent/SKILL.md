---
name: testing-neuroagent
description: Test the NeuroAgent AI agent app end-to-end. Use when verifying agent UI, LLM chat, tool invocation, or API changes.
---

# Testing NeuroAgent

## Devin Secrets Needed
- `OPENROUTER_API` or `OPENROUTERAPIKEY` — OpenRouter API key (sk-or-v1-...) for LLM calls. Get one at https://openrouter.ai/keys. Make sure there are sufficient credits on the account.

## Setup

1. Create and activate a Python venv:
   ```bash
   python3 -m venv .venv && source .venv/bin/activate
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Create `.env` file with the API key:
   ```bash
   echo 'OPENROUTER_API_KEY=<your-key>' > .env
   echo 'OPENROUTER_MODEL=deepseek/deepseek-chat' >> .env
   echo 'AGENT_PORT=8090' >> .env
   ```
4. Start the server:
   ```bash
   python run_agent.py
   ```
5. Open browser to http://localhost:8090

## Test Cases

### 1. Status API
- `GET /api/agent/status` should return JSON with:
  - `provider: "openrouter"`, `api_configured: true`, `busy: false`
  - `tools` array with exactly 9 tools

### 2. UI Load
- Dark theme page with sidebar showing: NeuroAgent title, status (Online), 9 tools listed
- Main area: welcome message, quick-action chips (Landing page, OSINT: Domain, etc.)
- Input textarea at bottom

### 3. LLM Chat (Simple)
- Send "What is 2+2?" — expect thought bubble + answer "4"
- Verifies: SSE streaming, thought events, final_answer rendering

### 4. Tool Invocation (DNS)
- Send "Perform DNS lookup for example.com" — expect dns_lookup tool call
- Note: `dns_lookup` tool might fail if system lacks `whois`/resolver libraries. The agent should self-recover by trying `shell_exec` with `dig`, then `code_runner` with Python sockets.
- On Kali Linux with full tooling, dns_lookup should work natively.

### 5. Web Search
- Send "Search the web for Python FastAPI" — expect web_search tool call
- Note: DuckDuckGo might return empty results if rate-limited from the VM IP. Agent may adapt by using web_reader to directly fetch URLs.

### 6. File Creation
- Send "Create hello.html with Hello World" — expect file_manager tool call
- File should appear in WORKSPACE sidebar
- Verify file exists on disk at `./workspace/hello.html`

### 7. Settings Modal
- Click "Settings" button — modal should show provider, masked API key, model name, Save button

### 8. Clear History
- Click "Clear History" — chat clears, toast notification, welcome screen returns
- Workspace files should persist

## Known Issues & Workarounds

- **OpenRouter 402 errors**: Credits exhausted. Each test conversation uses ~5K-15K tokens. Ensure the API key has sufficient credits before testing multiple conversations.
- **DuckDuckGo rate limiting**: The `web_search` tool uses DuckDuckGo which may return empty results from certain IPs. This is not a code bug.
- **Missing system tools**: On minimal VMs, tools like `whois`, `dig`, `nmap` might not be installed. The agent's ReAct loop handles this by trying alternatives, but for full tool testing, install: `apt-get install dnsutils whois`
- **Port conflicts**: If port 8090 is in use, kill existing processes with `fuser -k 8090/tcp` before starting.
