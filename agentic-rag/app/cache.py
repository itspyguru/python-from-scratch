import hashlib
import json
import os
import time

import redis

client = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379"))


def cached(kind, question, function):
    start = time.perf_counter()
    key = kind + ":" + hashlib.sha256(question.strip().lower().encode()).hexdigest()
    saved = client.get(key)
    if saved:
        result = json.loads(saved) | {"cached": True, "cost": 0}
    else:
        result = function(question) | {"cached": False}
        client.set(key, json.dumps(result), ex=24 * 3600)
    result["ms"] = round((time.perf_counter() - start) * 1000)
    print(f"{kind} ms={result['ms']} cost={result['cost']} cached={result['cached']} q={question!r}")
    return result
