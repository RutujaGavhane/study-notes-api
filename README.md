# Study Notes API

## What it is for
Students can save study notes and ask questions about them. The AI runs on your own computer, so there is no API key or fee, and notes stay local.

## How it works
1. `/notes` adds, reads, updates and deletes notes (stored in SQLite).
2. `/ai/ask` finds up to 3 notes with matching words and sends them to Llama with the question.
3. The answer is saved and listed at `/history`.
4. systemd keeps the app running and restarts it after a crash.

## Files
- `main.py`: the API
- `requirements.txt`: Python packages
- `install.sh`: installs packages and creates the service

## Limitations
Keyword matching misses synonyms, there is no login, and small models can give wrong answers.

## Setup (Ubuntu/Debian)
```bash
sudo apt install -y python3-venv curl
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.2:1b
bash install.sh
```

## Test
Open http://127.0.0.1:8000/docs, or:
```bash
curl -X POST localhost:8000/notes -H 'Content-Type: application/json' -d '{"title":"Test","content":"Hello"}'
curl localhost:8000/notes
curl -X PUT localhost:8000/notes/1 -H 'Content-Type: application/json' -d '{"title":"New","content":"Updated"}'
curl -X POST localhost:8000/ai/ask -H 'Content-Type: application/json' -d '{"question":"What is FastAPI?"}'
curl -X DELETE localhost:8000/notes/1
```

## Logs and auto-restart
```bash
journalctl -u ai-crud -f
sudo kill -9 $(systemctl show -p MainPID --value ai-crud)
systemctl status ai-crud   # running again after about 3 seconds
```

## Run in VS Code
1. Install Python, VS Code (with the Python extension) and Ollama.
2. Run `ollama pull llama3.2:1b`.
3. Open this folder in VS Code.
4. Press Ctrl+Shift+P, choose "Python: Create Environment", pick Venv and tick requirements.txt.
5. Press F5, then open http://127.0.0.1:8000/docs

The systemd service (install.sh) works only on Linux or WSL.
