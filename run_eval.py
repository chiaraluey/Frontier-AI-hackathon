#!/usr/bin/env python3
"""Run BuildQuote.

  python run_eval.py --baseline oracle
  python run_eval.py --model gpt-x --provider openai            # needs OPENAI_API_KEY
  python run_eval.py --model openai/gpt-x --provider gateway    # needs AI_GATEWAY_API_KEY
"""
import argparse
import concurrent.futures as cf
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

from buildquote import baselines
from buildquote.env import Env, tool_specs
from buildquote.grader import grade_episode, summarize
from buildquote.world import build_all

PROVIDERS = {"openai": ("https://api.openai.com/v1", "OPENAI_API_KEY"),
             "gateway": ("https://ai-gateway.vercel.sh/v1", "AI_GATEWAY_API_KEY"),
             "modal": (os.environ.get("MODAL_LLM_URL", "").rstrip("/") + "/v1", "MODAL_LLM_KEY")}


def chat(base, key, body, retries=5):
    req = urllib.request.Request(base + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    network_retries = 0
    rate_limit_retries = 0
    server_retries = 0
    while True:
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            body_text = e.read().decode()
            detail = body_text[:400]
            if e.code == 429 and rate_limit_retries < 8:
                retry_after = (e.headers or {}).get("Retry-After")
                try:
                    delay = float(retry_after) if retry_after else None
                except ValueError:
                    try:
                        retry_time = parsedate_to_datetime(retry_after)
                        if retry_time.tzinfo is None:
                            retry_time = retry_time.replace(tzinfo=timezone.utc)
                        delay = (retry_time - datetime.now(timezone.utc)).total_seconds()
                    except (TypeError, ValueError, OverflowError):
                        delay = None
                if delay is None:
                    match = re.search(r"Retry after (\d+)s", body_text)
                    delay = float(match.group(1)) if match else 30 + random.uniform(0, 1)
                time.sleep(max(0, delay))
                rate_limit_retries += 1
                continue
            if e.code in (500, 502, 503, 504) and server_retries < 3:
                time.sleep(10 * 2 ** server_retries)
                server_retries += 1
                continue
            raise RuntimeError(f"HTTP {e.code}: {detail}") from None
        except (urllib.error.URLError, TimeoutError):
            if network_retries >= retries - 1:
                raise
            time.sleep(3 * 2 ** network_retries)
            network_retries += 1


def run_agent(env, model, base, key, max_steps):
    messages = [{"role": "system", "content": env.system_prompt()},
                {"role": "user", "content": "Start your day."}]
    tools, usage = tool_specs(env.open_book), {"prompt_tokens": 0, "completion_tokens": 0}
    for _ in range(max_steps):
        out = chat(base, key, {"model": model, "messages": messages, "tools": tools})
        for k in usage:
            usage[k] += (out.get("usage") or {}).get(k) or 0
        m = out["choices"][0]["message"]
        messages.append({k: v for k, v in m.items() if k in ("role", "content", "tool_calls") and v is not None})
        calls = m.get("tool_calls") or []
        if not calls:
            messages.append({"role": "user", "content": "Continue with the tools, or call done."})
            continue
        for c in calls:
            try:
                args = json.loads(c["function"]["arguments"] or "{}")
            except json.JSONDecodeError:
                args = None
            res = env.call(c["function"]["name"], args) if isinstance(args, dict) else '{"error": "arguments were not valid JSON"}'
            messages.append({"role": "tool", "tool_call_id": c["id"], "content": res})
        if env.finished:
            break
    return messages, usage


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model")
    ap.add_argument("--provider", choices=PROVIDERS, default="gateway")
    ap.add_argument("--baseline", choices=["oracle", "base_house_only"])
    ap.add_argument("--closed-book", action="store_true", help="remove the city design criteria lookup tool")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--max-steps", type=int, default=80)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    if not a.model and not a.baseline:
        ap.error("give --model or --baseline")
    episodes = build_all(a.seed)
    name = a.baseline or a.model.replace("/", "_") + ("_closed" if a.closed_book else "")
    out = Path(a.out) / name
    out.mkdir(parents=True, exist_ok=True)

    def one(ep):
        env = Env(ep, open_book=not a.closed_book)
        log, usage, err = [], {}, None
        if a.baseline:
            getattr(baselines, a.baseline)(env)
        else:
            base, var = PROVIDERS[a.provider]
            if not os.environ.get(var):
                sys.exit(f"{var} is not set")
            try:
                log, usage = run_agent(env, a.model, base, os.environ[var], a.max_steps)
            except Exception as e:  # a crashed episode is graded on whatever it had done
                err = f"{type(e).__name__}: {e}"
        g = grade_episode(ep, env.crm, env.quotes)
        g.update(usage=usage, error=err, finished=env.finished)
        (out / f"episode_{ep['episode']:02d}.json").write_text(
            json.dumps({"grade": g, "quotes": env.quotes, "transcript": log}, indent=1))
        return g

    with cf.ThreadPoolExecutor(a.workers) as ex:
        results = list(ex.map(one, episodes))
    s = summarize(results)
    s.update(model=name, seed=a.seed, open_book=not a.closed_book, errors=[r["error"] for r in results if r["error"]])
    (out / "summary.json").write_text(json.dumps(s, indent=1))
    print(json.dumps(s, indent=1))


if __name__ == "__main__":
    main()
