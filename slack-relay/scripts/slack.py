#!/usr/bin/env python3
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

CONFIG_PATH = Path(os.environ.get("SLACK_RELAY_CONFIG", Path.home() / ".config" / "slack-relay" / "config.json"))
CHUNK_LIMIT = 3900
HISTORY_LIMIT = 200
FATAL_ERRORS = {"invalid_auth", "not_authed", "token_revoked", "token_expired", "account_inactive"}
ACCEPTED_SUBTYPES = {None, "file_share", "thread_broadcast"}


class RelayError(Exception):
    pass


def load_config():
    stored = {}
    if CONFIG_PATH.exists():
        stored = json.loads(CONFIG_PATH.read_text())
    token = os.environ.get("SLACK_BOT_TOKEN") or stored.get("token")
    if not token:
        raise RelayError(f"no bot token: set SLACK_BOT_TOKEN or add \"token\" to {CONFIG_PATH}")
    return {
        "token": token,
        "user_ids": list(stored.get("user_ids", [])),
        "channel_ids": list(stored.get("channel_ids", [])),
        "workspaces": stored.get("workspaces", {}),
    }


def call_api(token, method, params=None, timeout=30):
    data = urllib.parse.urlencode({k: v for k, v in (params or {}).items() if v is not None}).encode()
    request = urllib.request.Request(
        f"https://slack.com/api/{method}",
        data=data,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/x-www-form-urlencoded"},
    )
    for _ in range(3):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = json.load(response)
        except urllib.error.HTTPError as err:
            if err.code == 429:
                time.sleep(int(err.headers.get("Retry-After", "5")) + 1)
                continue
            raise RelayError(f"http {err.code}")
        except (urllib.error.URLError, TimeoutError, OSError) as err:
            raise RelayError(f"network: {getattr(err, 'reason', err)}")
        if not body.get("ok"):
            raise RelayError(body.get("error", "request_failed"))
        return body
    raise RelayError("rate_limited")


def dm_channel(cfg, user_id):
    return call_api(cfg["token"], "conversations.open", {"users": user_id})["channel"]["id"]


def allowed_channels(cfg):
    return set(cfg["channel_ids"]) | {dm_channel(cfg, user_id) for user_id in cfg["user_ids"]}


def home_channel(cfg):
    if cfg["user_ids"]:
        return dm_channel(cfg, cfg["user_ids"][0])
    if cfg["channel_ids"]:
        return cfg["channel_ids"][0]
    raise RelayError("no user_ids or channel_ids configured: run `slack.py discover` and edit the config")


def split_text(text):
    chunks = []
    while len(text) > CHUNK_LIMIT:
        cut = text.rfind("\n", 0, CHUNK_LIMIT)
        if cut < CHUNK_LIMIT // 2:
            cut = CHUNK_LIMIT
        chunks.append(text[:cut])
        text = text[cut:].lstrip("\n")
    chunks.append(text)
    return chunks


def now_ts():
    return f"{time.time():.6f}"


def parse_cursor(value):
    if value == "now":
        return now_ts()
    span = re.fullmatch(r"(\d+)([hm])", value)
    if span:
        seconds = int(span.group(1)) * (3600 if span.group(2) == "h" else 60)
        return f"{time.time() - seconds:.6f}"
    Decimal(value)
    return value


def clean_text(text, bot_user_id):
    text = re.sub(rf"^\s*<@{bot_user_id}(\|[^>]*)?>[:,]?\s*", "", text or "")
    text = re.sub(r"<(https?://[^|>]+)\|[^>]*>", r"\1", text)
    text = re.sub(r"<(https?://[^>]+)>", r"\1", text)
    return text.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&").strip()


def is_authorized(cfg, message):
    if message.get("bot_id") or message.get("subtype") not in ACCEPTED_SUBTYPES:
        return False
    return message.get("user") in cfg["user_ids"]


def describe(message, channel, bot_user_id):
    thread_ts = message.get("thread_ts")
    files = message.get("files") or []
    return {
        "ts": message["ts"],
        "channel": channel,
        "channelType": "dm" if channel.startswith("D") else "channel",
        "threadTs": thread_ts if thread_ts and thread_ts != message["ts"] else None,
        "senderId": message["user"],
        "date": datetime.fromtimestamp(float(message["ts"]), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "text": clean_text(message.get("text"), bot_user_id),
        "attachment": files[0].get("filetype", "file") if files else None,
    }


def fetch_messages(token, channel, thread_ts, oldest):
    if thread_ts:
        body = call_api(token, "conversations.replies", {"channel": channel, "ts": thread_ts, "oldest": oldest, "limit": HISTORY_LIMIT})
    else:
        body = call_api(token, "conversations.history", {"channel": channel, "oldest": oldest, "limit": HISTORY_LIMIT})
    return body.get("messages", [])


def cmd_whoami(cfg, args):
    auth = call_api(cfg["token"], "auth.test")
    return {
        "bot": auth.get("user"),
        "botUserId": auth.get("user_id"),
        "workspace": auth.get("team"),
        "userIds": cfg["user_ids"],
        "channelIds": cfg["channel_ids"],
        "homeChannel": home_channel(cfg) if (cfg["user_ids"] or cfg["channel_ids"]) else None,
        "workspaces": cfg["workspaces"],
    }


def cmd_discover(cfg, args):
    body = call_api(
        cfg["token"],
        "users.conversations",
        {"types": "im,public_channel,private_channel", "exclude_archived": "true", "limit": 200},
    )
    return {
        "conversations": [
            {"id": c["id"], "name": c.get("name"), "isDm": bool(c.get("is_im")), "userId": c.get("user")}
            for c in body.get("channels", [])
        ]
    }


def cmd_send(cfg, args):
    if args.text is not None:
        text = args.text
    elif args.file:
        text = Path(args.file).read_text()
    else:
        text = sys.stdin.read()
    text = text.strip()
    if not text:
        raise RelayError("empty message")
    channel = args.channel or home_channel(cfg)
    if args.channel and channel not in allowed_channels(cfg):
        raise RelayError(f"channel {channel} is not in the configured allowlist")
    last = None
    for chunk in split_text(text):
        last = call_api(
            cfg["token"],
            "chat.postMessage",
            {"channel": channel, "text": chunk, "thread_ts": args.thread_ts, "unfurl_links": "false", "unfurl_media": "false"},
        )
    return {"channel": channel, "ts": last["ts"]}


def cmd_wait(cfg, args):
    token = cfg["token"]
    bot_user_id = call_api(token, "auth.test")["user_id"]
    cursor = parse_cursor(args.after)
    channels = sorted(allowed_channels(cfg))
    threads = [tuple(spec.split(":", 1)) for spec in args.thread]
    sources = [(channel, None) for channel in channels] + threads
    deadline = time.monotonic() + args.max_wait
    failures = 0
    while True:
        accepted = {}
        newest = Decimal(cursor)
        try:
            for channel, thread_ts in sources:
                for message in fetch_messages(token, channel, thread_ts, cursor):
                    ts = Decimal(message["ts"])
                    if ts <= Decimal(cursor):
                        continue
                    newest = max(newest, ts)
                    if is_authorized(cfg, message):
                        described = describe(message, channel, bot_user_id)
                        if described["text"] or described["attachment"]:
                            accepted[(channel, message["ts"])] = described
            failures = 0
        except RelayError as err:
            failures += 1
            if str(err) in FATAL_ERRORS or failures >= 5:
                raise
            time.sleep(min(30, 2 ** failures))
            continue
        cursor = str(newest)
        if accepted:
            ordered = sorted(accepted.values(), key=lambda m: Decimal(m["ts"]))
            return {"messages": ordered, "cursor": cursor, "timedOut": False}
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return {"messages": [], "cursor": cursor, "timedOut": True}
        time.sleep(min(args.interval, remaining))


PRICES = {
    "claude-fable-5-2": (8, 40, 0.025, (16, 80)),
    "claude-mythos-5-2": (8, 40, 0.025, (16, 80)),
    "claude-fable-5-1": (10, 50, 0.025, None),
    "claude-mythos-5-1": (10, 50, 0.025, None),
    "claude-fable-5": (10, 50, 0.1, None),
    "claude-mythos-5": (10, 50, 0.1, None),
    "claude-opus-5-6": (4, 20, 0.05, (8, 40)),
    "claude-opus-5-5": (4, 20, 0.05, (8, 40)),
    "claude-opus-5": (5, 25, 0.1, (10, 50)),
    "claude-opus-4-8": (5, 25, 0.1, None),
    "claude-opus-4-7": (5, 25, 0.1, None),
    "claude-opus-4-6": (5, 25, 0.1, None),
    "claude-opus-4-5": (5, 25, 0.1, None),
    "claude-opus-4-1": (15, 75, 0.1, None),
    "claude-opus-4": (15, 75, 0.1, None),
    "claude-sonnet-5-6": (2, 10, 0.05, None),
    "claude-sonnet-5-5": (2, 10, 0.05, None),
    "claude-sonnet-5": (2, 10, 0.1, None),
    "claude-sonnet-4-6": (3, 15, 0.1, None),
    "claude-sonnet-4-5": (3, 15, 0.1, None),
    "claude-sonnet-4": (3, 15, 0.1, None),
    "claude-haiku-5-5": (0.1, 0.5, 0.1, None),
    "claude-haiku-4-5": (1, 5, 0.1, None),
}
HAIKU_LONG_PROMPT = ("claude-haiku-5-5", 100000, (0.5, 2.5))
WEB_SEARCH_USD = 0.01
US_GEO_MULTIPLIER = 1.1
TOKEN_BUCKETS = ("input", "cache_write_5m", "cache_write_1h", "cache_read", "output")


def project_dir_for(cwd):
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude")) / "projects"
    return base / re.sub(r"[^A-Za-z0-9]", "-", str(cwd))


def latest_transcript(cwd):
    folder = project_dir_for(cwd)
    candidates = sorted(folder.glob("*.jsonl"), key=lambda path: path.stat().st_mtime)
    if not candidates:
        raise RelayError(f"no Claude Code transcript in {folder}")
    return candidates[-1]


def transcript_files(transcript):
    files = [transcript]
    files.extend(sorted((transcript.parent / transcript.stem).glob("**/*.jsonl")))
    return files


def parse_time(value):
    if not value:
        return None
    text = value.strip()
    if re.fullmatch(r"\d+(\.\d+)?", text):
        return datetime.fromtimestamp(float(text), tz=timezone.utc)
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.astimezone()
    return parsed.astimezone(timezone.utc)


def price_for(model):
    for prefix in sorted(PRICES, key=len, reverse=True):
        if model.startswith(prefix):
            return PRICES[prefix]
    return None


def split_usage(usage):
    created = usage.get("cache_creation") or {}
    write_5m = created.get("ephemeral_5m_input_tokens")
    write_1h = created.get("ephemeral_1h_input_tokens")
    if write_5m is None and write_1h is None:
        write_5m, write_1h = usage.get("cache_creation_input_tokens") or 0, 0
    return {
        "input": usage.get("input_tokens") or 0,
        "cache_write_5m": write_5m or 0,
        "cache_write_1h": write_1h or 0,
        "cache_read": usage.get("cache_read_input_tokens") or 0,
        "output": usage.get("output_tokens") or 0,
    }


def usage_cost(model, usage, tokens):
    price = price_for(model)
    if price is None:
        return None
    base_in, base_out, read_multiplier, fast = price
    if usage.get("speed") == "fast" and fast:
        base_in, base_out = fast
    long_model, threshold, long_price = HAIKU_LONG_PROMPT
    prompt = tokens["input"] + tokens["cache_write_5m"] + tokens["cache_write_1h"] + tokens["cache_read"]
    if model.startswith(long_model) and prompt > threshold:
        base_in, base_out = long_price
    dollars = (
        tokens["input"] * base_in
        + tokens["cache_write_5m"] * base_in * 1.25
        + tokens["cache_write_1h"] * base_in * 2
        + tokens["cache_read"] * base_in * read_multiplier
        + tokens["output"] * base_out
    ) / 1_000_000
    if usage.get("inference_geo") == "us":
        dollars *= US_GEO_MULTIPLIER
    return dollars


def billable_parts(model, usage):
    iterations = [item for item in usage.get("iterations") or [] if item.get("model")]
    if not iterations:
        return [(model, usage)]
    parts = []
    for item in iterations:
        merged = dict(item)
        for key in ("speed", "inference_geo"):
            merged.setdefault(key, usage.get(key))
        parts.append((item["model"], merged))
    return parts


def assistant_usages(files, since, until):
    seen = set()
    for path in files:
        for line in path.read_text().splitlines():
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if entry.get("type") != "assistant":
                continue
            message = entry.get("message") or {}
            model = message.get("model") or ""
            usage = message.get("usage")
            key = message.get("id") or entry.get("requestId") or entry.get("uuid")
            if not usage or model.startswith("<") or key in seen:
                continue
            stamp = parse_time(entry.get("timestamp"))
            if stamp is None or (since and stamp < since) or (until and stamp >= until):
                continue
            seen.add(key)
            yield model, usage


def cmd_cost(cfg, args):
    transcript = Path(args.transcript).expanduser() if args.transcript else latest_transcript(Path.cwd())
    since, until = parse_time(args.since), parse_time(args.until)
    totals = dict.fromkeys(TOKEN_BUCKETS, 0)
    by_model = {}
    unknown = {}
    messages = 0
    searches = 0
    dollars = 0.0
    for model, usage in assistant_usages(transcript_files(transcript), since, until):
        messages += 1
        searches += (usage.get("server_tool_use") or {}).get("web_search_requests") or 0
        for part_model, part_usage in billable_parts(model, usage):
            tokens = split_usage(part_usage)
            for bucket in TOKEN_BUCKETS:
                totals[bucket] += tokens[bucket]
            cost = usage_cost(part_model, part_usage, tokens)
            if cost is None:
                unknown[part_model] = unknown.get(part_model, 0) + sum(tokens.values())
                continue
            dollars += cost
            by_model[part_model] = by_model.get(part_model, 0.0) + cost
    dollars += searches * WEB_SEARCH_USD
    return {
        "costUsd": round(dollars, 4),
        "estimate": True,
        "messages": messages,
        "webSearches": searches,
        "tokens": totals,
        "byModel": {model: round(cost, 4) for model, cost in by_model.items()},
        "unknownModels": unknown,
        "transcript": str(transcript),
        "since": since.isoformat() if since else None,
        "until": until.isoformat() if until else None,
    }


COMMANDS = {"whoami": cmd_whoami, "discover": cmd_discover, "send": cmd_send, "wait": cmd_wait, "cost": cmd_cost}


def build_parser():
    parser = argparse.ArgumentParser(prog="slack.py")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("whoami")
    sub.add_parser("discover")
    send = sub.add_parser("send")
    send.add_argument("--channel")
    send.add_argument("--thread-ts")
    send.add_argument("--text")
    send.add_argument("--file")
    wait = sub.add_parser("wait")
    wait.add_argument("--after", default="now")
    wait.add_argument("--max-wait", type=int, default=1800)
    wait.add_argument("--interval", type=int, default=4)
    wait.add_argument("--thread", action="append", default=[])
    cost = sub.add_parser("cost")
    cost.add_argument("--since")
    cost.add_argument("--until")
    cost.add_argument("--transcript")
    return parser


def main():
    args = build_parser().parse_args()
    try:
        cfg = None if args.command == "cost" else load_config()
        result = COMMANDS[args.command](cfg, args)
    except (RelayError, ValueError, OSError, json.JSONDecodeError) as err:
        print(json.dumps({"error": str(err)}))
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
