#!/bin/sh
# SERVE_MOCK_INTERNAL=1 runs the kit mock tools on loopback only, so /admin/* is never public.
if [ "$SERVE_MOCK_INTERNAL" = "1" ]; then
  (cd /srv/mock && exec uvicorn app:app --host 127.0.0.1 --port 8081) &
fi
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
