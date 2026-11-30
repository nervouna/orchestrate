#!/usr/bin/env python3

import argparse
from datetime import datetime
import glob
import json
import os
import sys

ANTIGRAVITY_HOME = "~/.gemini"

DEFAULT_PI_AGENT_DIR = "~/.pi/agent"

ANTIGRAVITY_TOKEN_FIELDS = (
    "input_tokens",
    "cache_read_tokens",
    "output_tokens",
)

PI_USAGE_FIELDS = (
    "input",
    "cacheRead",
    "cacheWrite",
    "output",
)


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Summarize token usage, tool calls, models and duration of Pi sessions "
            "and Antigravity conversations as JSON."
        ),
    )
    parser.add_argument(
        "--app-data-dir",
        help=(
            "Antigravity app data directory (the one holding brain/). Default: every "
            "directory under ~/.gemini that has a brain/ subdirectory, such as "
            "~/.gemini/antigravity (IDE) and ~/.gemini/antigravity-cli (agy)."
        ),
    )
    parser.add_argument(
        "--pi-agent-dir",
        help="Pi agent directory. Default: $PI_CODING_AGENT_DIR, else ~/.pi/agent.",
    )
    parser.add_argument(
        "--pi-session-dir",
        help=(
            "Pi session directory. Default: $PI_CODING_AGENT_SESSION_DIR, else the "
            "sessionDir setting (project .pi/settings.json over <agent dir>/settings.json), "
            "else <agent dir>/sessions."
        ),
    )
    parser.add_argument(
        "--cwd",
        help=(
            "Directory the Pi session was started in: only sessions recorded for it match "
            "an ID, and its .pi/settings.json is read for sessionDir. Default for settings: "
            "the current directory."
        ),
    )
    parser.add_argument(
        "--allow-missing",
        action="store_true",
        help="Report targets that cannot be found under \"missing\" instead of failing.",
    )
    parser.add_argument(
        "targets",
        nargs="+",
        help=(
            "Pi session ID (or unique prefix), Antigravity conversation ID, or the path "
            "of a session or transcript .jsonl file."
        ),
    )
    return parser.parse_args()


def expand(path, base_dir=None):
    expanded = os.path.expanduser(path)
    if base_dir is not None and not os.path.isabs(expanded):
        expanded = os.path.join(base_dir, expanded)
    return os.path.abspath(expanded)


def candidate_app_data_dirs(app_data_dir):
    if app_data_dir:
        return [expand(app_data_dir)]
    root = expand(ANTIGRAVITY_HOME)
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return []
    return [
        os.path.join(root, name)
        for name in names
        if os.path.isdir(os.path.join(root, name, "brain"))
    ]


def resolve_pi_agent_dir(pi_agent_dir):
    if pi_agent_dir:
        return expand(pi_agent_dir)
    env_dir = os.environ.get("PI_CODING_AGENT_DIR")
    if env_dir:
        return expand(env_dir)
    return expand(DEFAULT_PI_AGENT_DIR)


def read_session_dir_setting(path):
    try:
        with open(path, encoding="utf-8-sig") as handle:
            settings = json.load(handle)
    except (OSError, ValueError):
        return None
    value = settings.get("sessionDir") if isinstance(settings, dict) else None
    return value if isinstance(value, str) and value else None


def resolve_pi_session_dir(pi_session_dir, agent_dir, cwd):
    """Return (directory, flat). Pi keeps a custom session dir flat and the
    default one grouped in one subfolder per working directory."""
    if pi_session_dir:
        return expand(pi_session_dir, cwd), True
    env_dir = os.environ.get("PI_CODING_AGENT_SESSION_DIR")
    if env_dir:
        return expand(env_dir, cwd), True
    configured = read_session_dir_setting(os.path.join(cwd, ".pi", "settings.json"))
    if configured is None:
        configured = read_session_dir_setting(os.path.join(agent_dir, "settings.json"))
    if configured is not None:
        return expand(configured, cwd), True
    return os.path.join(agent_dir, "sessions"), False


def read_pi_session_header(path):
    try:
        with open(path, encoding="utf-8") as handle:
            header = json.loads(handle.readline())
    except (OSError, ValueError):
        return None
    if not isinstance(header, dict) or header.get("type") != "session":
        return None
    return header


def extract_pi_session_id(path):
    stem = os.path.splitext(os.path.basename(path))[0]
    if "_" in stem:
        return stem.split("_", 1)[1]
    return stem


def list_pi_session_files(session_dir, flat):
    pattern = "*.jsonl" if flat else os.path.join("*", "*.jsonl")
    return sorted(
        candidate
        for candidate in glob.glob(os.path.join(session_dir, pattern))
        if os.path.isfile(candidate)
    )


def same_dir(left, right):
    return os.path.realpath(left) == os.path.realpath(right)


def describe_matches(matches):
    return "; ".join(f"{path} (cwd {cwd or 'unknown'})" for _, path, cwd in matches)


def resolve_pi_session_path(target, session_dir, flat, filter_cwd):
    exact_matches = []
    prefix_matches = []
    for candidate in list_pi_session_files(session_dir, flat):
        header = read_pi_session_header(candidate)
        session_id = header.get("id") if header else None
        if not isinstance(session_id, str) or not session_id:
            session_id = extract_pi_session_id(candidate)
        session_cwd = header.get("cwd") if header else None
        if filter_cwd and not (session_cwd and same_dir(session_cwd, filter_cwd)):
            continue
        match = (session_id, candidate, session_cwd)
        if session_id == target or os.path.basename(candidate) == target:
            exact_matches.append(match)
        elif session_id.startswith(target):
            prefix_matches.append(match)

    hint = "pass --cwd <session directory> or the session file path"
    if len(exact_matches) == 1:
        return exact_matches[0][:2]
    if len(exact_matches) > 1:
        raise FileNotFoundError(
            f"Ambiguous Pi session ID {target}: {describe_matches(exact_matches)}; {hint}"
        )
    if len(prefix_matches) == 1:
        return prefix_matches[0][:2]
    if len(prefix_matches) > 1:
        raise FileNotFoundError(
            f"Ambiguous Pi session ID prefix {target}: {describe_matches(prefix_matches)}; {hint}"
        )
    return None


def resolve_transcript_path(target, args):
    if os.path.isfile(target):
        return os.path.basename(target), target
    for base_dir in candidate_app_data_dirs(args.app_data_dir):
        candidate = os.path.join(
            base_dir,
            "brain",
            target,
            ".system_generated",
            "logs",
            "transcript.jsonl",
        )
        if os.path.isfile(candidate):
            return target, candidate
    cwd = expand(args.cwd) if args.cwd else os.getcwd()
    agent_dir = resolve_pi_agent_dir(args.pi_agent_dir)
    session_dir, flat = resolve_pi_session_dir(args.pi_session_dir, agent_dir, cwd)
    pi_match = resolve_pi_session_path(
        target, session_dir, flat, cwd if args.cwd else None
    )
    if pi_match is not None:
        return pi_match
    raise FileNotFoundError(
        f"Transcript or Pi session not found for {target} (Pi sessions searched in {session_dir})"
    )


def parse_timestamp(raw_value):
    if not raw_value:
        return None
    normalized = raw_value
    if raw_value.endswith("Z"):
        normalized = raw_value[:-1] + "+00:00"
    return datetime.fromisoformat(normalized)


def read_int(mapping, key):
    value = mapping.get(key)
    if value is None:
        return 0
    return int(value)


def has_any_field(mapping, fields):
    for field in fields:
        if field in mapping:
            return True
    return False


def load_jsonl(path):
    records = []
    with open(path, encoding="utf-8") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line:
                continue
            records.append(json.loads(line))
    return records


def is_pi_session(records):
    if not records:
        return False
    first = records[0]
    if first.get("type") == "session":
        return True
    for record in records:
        record_type = record.get("type")
        if record_type == "message" and isinstance(record.get("message"), dict):
            return True
        if record_type == "usage" and isinstance(record.get("usage"), dict):
            return True
    return False


def update_time_bounds(raw_timestamp, bounds):
    parsed_time = parse_timestamp(raw_timestamp)
    if parsed_time is None:
        return
    if bounds["earliest"] is None or parsed_time < bounds["earliest"]:
        bounds["earliest"] = parsed_time
        bounds["started_at"] = raw_timestamp
    if bounds["latest"] is None or parsed_time > bounds["latest"]:
        bounds["latest"] = parsed_time
        bounds["ended_at"] = raw_timestamp


def format_duration(bounds):
    if bounds["earliest"] is None or bounds["latest"] is None:
        return 0.0
    return round((bounds["latest"] - bounds["earliest"]).total_seconds(), 1)


def summarize_antigravity_transcript(conversation_id, records):
    models = []
    turns = 0
    tool_calls = 0
    input_tokens = 0
    cache_read_tokens = 0
    cache_write_tokens = 0
    output_tokens = 0
    last_context_tokens = 0
    bounds = {
        "earliest": None,
        "latest": None,
        "started_at": None,
        "ended_at": None,
    }

    for step in records:
        update_time_bounds(step.get("created_at"), bounds)

        if step.get("source") != "MODEL":
            continue

        model_name = step.get("model")
        if model_name and model_name not in models:
            models.append(model_name)

        step_tool_calls = step.get("tool_calls")
        if isinstance(step_tool_calls, list):
            tool_calls += len(step_tool_calls)

        if has_any_field(step, ANTIGRAVITY_TOKEN_FIELDS):
            turns += 1
            step_input = read_int(step, "input_tokens")
            step_cache_read = read_int(step, "cache_read_tokens")
            step_output = read_int(step, "output_tokens")
            input_tokens += step_input
            cache_read_tokens += step_cache_read
            output_tokens += step_output
            last_context_tokens = step_input + step_cache_read

    total_tokens = input_tokens + cache_read_tokens + cache_write_tokens + output_tokens
    return {
        "conversation_id": conversation_id,
        "models": models,
        "turns": turns,
        "tool_calls": tool_calls,
        "input_tokens": input_tokens,
        "cache_read_tokens": cache_read_tokens,
        "cache_write_tokens": cache_write_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens,
        "last_context_tokens": last_context_tokens,
        "started_at": bounds["started_at"],
        "ended_at": bounds["ended_at"],
        "duration_seconds": format_duration(bounds),
    }


def summarize_pi_session(conversation_id, records):
    resolved_id = conversation_id
    models = []
    turns = 0
    tool_calls = 0
    input_tokens = 0
    cache_read_tokens = 0
    cache_write_tokens = 0
    output_tokens = 0
    last_context_tokens = 0
    bounds = {
        "earliest": None,
        "latest": None,
        "started_at": None,
        "ended_at": None,
    }

    for entry in records:
        update_time_bounds(entry.get("timestamp"), bounds)
        entry_type = entry.get("type")

        if entry_type == "session":
            header_id = entry.get("id")
            if header_id:
                resolved_id = header_id
            continue

        if entry_type == "message":
            message = entry.get("message")
            if not isinstance(message, dict) or message.get("role") != "assistant":
                continue

            model_name = message.get("model")
            if model_name and model_name not in models:
                models.append(model_name)

            content = message.get("content")
            if isinstance(content, list):
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "toolCall":
                        tool_calls += 1

            usage = message.get("usage")
            if isinstance(usage, dict) and has_any_field(usage, PI_USAGE_FIELDS):
                turns += 1
                step_input = read_int(usage, "input")
                step_cache_read = read_int(usage, "cacheRead")
                step_cache_write = read_int(usage, "cacheWrite")
                step_output = read_int(usage, "output")
                input_tokens += step_input
                cache_read_tokens += step_cache_read
                cache_write_tokens += step_cache_write
                output_tokens += step_output
                last_context_tokens = step_input + step_cache_read + step_cache_write
            continue

        if entry_type in ("usage", "compaction"):
            model_name = entry.get("model")
            if model_name and model_name not in models:
                models.append(model_name)

            usage = entry.get("usage")
            if isinstance(usage, dict) and has_any_field(usage, PI_USAGE_FIELDS):
                input_tokens += read_int(usage, "input")
                cache_read_tokens += read_int(usage, "cacheRead")
                cache_write_tokens += read_int(usage, "cacheWrite")
                output_tokens += read_int(usage, "output")

    total_tokens = input_tokens + cache_read_tokens + cache_write_tokens + output_tokens
    return {
        "conversation_id": resolved_id,
        "models": models,
        "turns": turns,
        "tool_calls": tool_calls,
        "input_tokens": input_tokens,
        "cache_read_tokens": cache_read_tokens,
        "cache_write_tokens": cache_write_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens,
        "last_context_tokens": last_context_tokens,
        "started_at": bounds["started_at"],
        "ended_at": bounds["ended_at"],
        "duration_seconds": format_duration(bounds),
    }


def summarize_transcript(conversation_id, path):
    records = load_jsonl(path)
    if is_pi_session(records):
        return summarize_pi_session(conversation_id, records)
    return summarize_antigravity_transcript(conversation_id, records)


def build_aggregate(summaries):
    models = []
    turns = 0
    tool_calls = 0
    input_tokens = 0
    cache_read_tokens = 0
    cache_write_tokens = 0
    output_tokens = 0
    total_tokens = 0
    duration_seconds = 0.0

    for summary in summaries:
        for model_name in summary["models"]:
            if model_name not in models:
                models.append(model_name)
        turns += summary["turns"]
        tool_calls += summary["tool_calls"]
        input_tokens += summary["input_tokens"]
        cache_read_tokens += summary["cache_read_tokens"]
        cache_write_tokens += summary["cache_write_tokens"]
        output_tokens += summary["output_tokens"]
        total_tokens += summary["total_tokens"]
        duration_seconds += summary["duration_seconds"]

    return {
        "models": models,
        "turns": turns,
        "tool_calls": tool_calls,
        "input_tokens": input_tokens,
        "cache_read_tokens": cache_read_tokens,
        "cache_write_tokens": cache_write_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens,
        "duration_seconds": round(duration_seconds, 1),
    }


def main():
    args = parse_args()
    summaries = []
    missing = []
    seen_paths = set()
    for target in args.targets:
        try:
            conversation_id, path = resolve_transcript_path(target, args)
        except FileNotFoundError as error:
            if not args.allow_missing:
                print(str(error), file=sys.stderr)
                sys.exit(1)
            missing.append({"target": target, "error": str(error)})
            continue
        # The same session named twice (by ID and by path, or by two jobs) is counted once.
        real_path = os.path.realpath(path)
        if real_path in seen_paths:
            continue
        seen_paths.add(real_path)
        summaries.append(summarize_transcript(conversation_id, path))

    payload = {
        "conversations": summaries,
        "aggregate": build_aggregate(summaries),
    }
    if args.allow_missing:
        payload["missing"] = missing
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
