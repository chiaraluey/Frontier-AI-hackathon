#!/usr/bin/env python3
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path


LOG_DIR = Path(os.environ.get("MARGIN_AGENT_LOG_DIR", "/logs/margin-designer"))


def extract_html(text):
    text = re.sub(r"<think\b[^>]*>.*?</think\s*>", "", text or "", flags=re.S | re.I)
    blocks = re.findall(r"```html\s*(.*?)```", text, re.S | re.I)
    if blocks:
        return blocks[-1].strip()
    match = re.search(r"<!doctype html.*?</html\s*>", text, re.S | re.I)
    if match:
        return match.group(0)
    match = re.search(r"<html\b.*?</html\s*>", text, re.S | re.I)
    return match.group(0) if match else None


def save_json(name, value):
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    (LOG_DIR / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def error_report(message):
    path = os.environ.get("VALKYRIE_ERROR_PATH")
    if path:
        Path(path).write_text(f"AgentError: {message[:1500]}\n", encoding="utf-8")


def fetch_model_ids(base_url, api_key):
    request = urllib.request.Request(
        base_url.rstrip("/") + "/models",
        headers={"Authorization": f"Bearer {api_key}"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return [entry.get("id") for entry in payload.get("data", []) if isinstance(entry, dict)]
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {exc}"}


def call_api(base_url, api_key, body):
    encoded = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=encoded,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    last_error = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body_text = exc.read().decode("utf-8", errors="replace")
            last_error = f"HTTP {exc.code}: {body_text[:1000]}"
            if exc.code in (400, 404):
                model_ids = fetch_model_ids(base_url, api_key)
                save_json("model_ids.json", {"model_ids": model_ids})
                print("model IDs:", json.dumps(model_ids, ensure_ascii=False), flush=True)
                raise RuntimeError(last_error) from exc
            if exc.code < 500 and exc.code != 429:
                raise RuntimeError(last_error) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = f"{type(exc).__name__}: {exc}"
        if attempt < 3:
            time.sleep(2 ** attempt)
    raise RuntimeError(last_error or "request failed")


def message_text(response):
    content = response["choices"][0]["message"].get("content", "")
    if isinstance(content, list):
        return "".join(part.get("text", "") for part in content if isinstance(part, dict))
    return content if isinstance(content, str) else ""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("problem_statement_path", type=Path)
    parser.add_argument("task_id")
    parser.add_argument("--model", required=True)
    parser.add_argument("--base-url", default="https://api.anthropic.com/v1")
    parser.add_argument("--max-tokens", type=int, default=16000)
    args = parser.parse_args()
    started = time.perf_counter()
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        error_report("OPENAI_API_KEY is missing")
        raise SystemExit(1)

    prompt = args.problem_statement_path.read_text(encoding="utf-8")
    body = {
        "model": args.model,
        "max_tokens": args.max_tokens,
        "messages": [{"role": "user", "content": prompt}],
    }
    try:
        response = call_api(args.base_url, api_key, body)
        reply = message_text(response)
        html = extract_html(reply)
        usage = response.get("usage", {})
        elapsed = time.perf_counter() - started
        (LOG_DIR / "raw_reply.txt").write_text(reply, encoding="utf-8")
        save_json("response.json", response)
        save_json("usage.json", {"usage": usage, "latency_seconds": elapsed, "model": args.model})
        if not html:
            error_report("model reply did not contain a complete HTML document")
            raise RuntimeError("model reply did not contain a complete HTML document")
        output = Path("/app/dashboard.html")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(html, encoding="utf-8")
    except Exception as exc:
        save_json("error.json", {"error": f"{type(exc).__name__}: {exc}", "model": args.model})
        error_report(f"{type(exc).__name__}: {exc}")
        print(f"AgentError: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
