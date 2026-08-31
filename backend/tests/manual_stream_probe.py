"""Probe: measure SSE chunk arrival spread through the public ingress."""
import json
import os
import time

import requests
from dotenv import dotenv_values

BASE = (os.environ.get("REACT_APP_BACKEND_URL")
        or dotenv_values("/app/frontend/.env")["REACT_APP_BACKEND_URL"]).rstrip("/")

t0 = time.time()
times = []
with requests.post(f"{BASE}/api/ai/chat",
                   json={"message": "List 3 storage tips for tomatoes"},
                   stream=True, timeout=120) as r:
    print("status", r.status_code, r.headers.get("content-type"), "transfer-encoding:", r.headers.get("transfer-encoding"))
    for raw in r.iter_lines(decode_unicode=True):
        if raw and raw.startswith("data:"):
            obj = json.loads(raw[5:])
            times.append((round(time.time() - t0, 3), list(obj.keys())))

print("total frames:", len(times))
print("first 5:", times[:5])
print("last 3:", times[-3:])
spread = times[-1][0] - times[0][0] if times else 0
print(f"arrival spread = {spread:.3f}s -> {'STREAMED incrementally' if spread > 0.4 else 'BUFFERED (all at once)'}")
