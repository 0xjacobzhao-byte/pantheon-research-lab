# Pantheon Research Lab API

The [standalone package](../README.md#python-toolkit) works without FastAPI. For the optional web workspace, run these commands from the repository root in a Python 3.11 or 3.12 virtual environment.

```sh
cd backend
python -m pip install -r requirements.txt
python -m pytest -q
python -m uvicorn main:app --reload --port 8100
```

Start the [frontend](../frontend/README.md) in a separate terminal. The API serves [OpenAPI docs](http://127.0.0.1:8100/docs), [the synthetic audit](http://127.0.0.1:8100/api/research-audit) and [cached cases](http://127.0.0.1:8100/api/llm/cases). From the repository root run `BASE=http://127.0.0.1:8100 bash scripts/judge_smoke.sh` with curl and jq for historical endpoint checks.

Leave `.env` absent for offline samples. The older Qwen and DeepSeek integrations can incur charges when configured for live operation. The research audit uses no provider calls.
