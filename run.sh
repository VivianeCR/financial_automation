
#!/usr/bin/env bash
set -euo pipefail
export PYTHONPATH=.
if [ "${1-}" = "dev" ]; then
  uvicorn app.main:app --reload &
  python -m app.bot.run &
  wait
else
  uvicorn app.main:app --host 0.0.0.0 --port 8000 &
  python -m app.bot.run
fi
