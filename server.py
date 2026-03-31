#!/usr/bin/env python3
"""
codex-mcp — Codex CLI as an MCP server.

Exposes OpenAI Codex CLI as MCP tools so any MCP client (Claude Code,
Cursor, Windsurf, etc.) can dispatch coding tasks to GPT-5.4.

Tools:
  codex_build   — Run Codex full-auto on a task in any directory
  codex_review  — Run Codex code review on a repo
  codex_query   — Ask Codex a question (read-only, no file writes)
  codex_resume  — Resume a previous Codex session by ID
  codex_sessions — List recent Codex sessions
  codex_skills  — List/search Codex skills
  codex_memories — List Codex memories for a project

Install:
  pip install mcp
  Add to claude_desktop_config.json or .mcp.json:
  {
    "codex": {
      "command": "python3",
      "args": ["/path/to/codex-mcp/server.py"]
    }
  }
"""

import json
import os
import subprocess
import time
from pathlib import Path

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

app = Server("codex-mcp")

CODEX_BIN = os.getenv("CODEX_BIN", "codex")
DEFAULT_MODEL = os.getenv("CODEX_MODEL", "gpt-5.4")
DEFAULT_TIMEOUT = int(os.getenv("CODEX_TIMEOUT", "600"))


def _run_codex(args: list[str], cwd: str | None = None, timeout: int = DEFAULT_TIMEOUT) -> str:
    """Run codex CLI and return output."""
    try:
        output_file = f"/tmp/codex-mcp-{int(time.time())}.txt"
        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=cwd or os.getcwd(),
        )
        output = result.stdout or ""
        if result.returncode != 0:
            err = result.stderr[:2000] if result.stderr else "no stderr"
            return f"codex failed (exit {result.returncode}):\n{err}"
        return output[:8000] if output else "Done (no output)"
    except subprocess.TimeoutExpired:
        return f"Error: Codex timed out after {timeout}s"
    except FileNotFoundError:
        return "Error: codex not found. Install: npm install -g @openai/codex"
    except Exception as e:
        return f"Error: {e}"


@app.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="codex_build",
            description=(
                "Run OpenAI Codex (GPT-5.4) full-auto to build features, fix bugs, "
                "or write code in any directory. Codex reads the codebase, plans, "
                "writes files, runs tests. Best for: feature implementation, bug fixes, "
                "refactoring, test writing."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": "What to build or fix. Be specific — include file paths, requirements, and context.",
                    },
                    "cwd": {
                        "type": "string",
                        "description": "Working directory (repo root). Codex will read and write files here.",
                    },
                    "model": {
                        "type": "string",
                        "description": f"Model to use (default: {DEFAULT_MODEL}). Options: gpt-5.4, o3, o4-mini",
                        "default": DEFAULT_MODEL,
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "Max seconds to wait (default: 600)",
                        "default": 600,
                    },
                },
                "required": ["prompt", "cwd"],
            },
        ),
        Tool(
            name="codex_review",
            description=(
                "Run Codex code review on a repository. Analyzes code quality, "
                "bugs, security issues, and suggests improvements. Read-only."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "cwd": {
                        "type": "string",
                        "description": "Repository root to review",
                    },
                    "focus": {
                        "type": "string",
                        "description": "Optional: specific focus area (e.g. 'security', 'performance', 'auth.py')",
                    },
                    "model": {
                        "type": "string",
                        "description": f"Model to use (default: {DEFAULT_MODEL})",
                        "default": DEFAULT_MODEL,
                    },
                },
                "required": ["cwd"],
            },
        ),
        Tool(
            name="codex_query",
            description=(
                "Ask Codex a question with read-only access to a codebase. "
                "No file writes — pure analysis and reasoning. Good for: "
                "explaining code, architecture questions, debugging help."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": "Question or analysis request",
                    },
                    "cwd": {
                        "type": "string",
                        "description": "Directory to give Codex read access to (optional)",
                    },
                    "model": {
                        "type": "string",
                        "description": f"Model to use (default: {DEFAULT_MODEL})",
                        "default": DEFAULT_MODEL,
                    },
                },
                "required": ["prompt"],
            },
        ),
        Tool(
            name="codex_resume",
            description=(
                "Resume a previous Codex session by session ID. "
                "Useful for continuing interrupted builds or adding to previous work."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "session_id": {
                        "type": "string",
                        "description": "Session ID to resume (get from codex_sessions)",
                    },
                    "prompt": {
                        "type": "string",
                        "description": "Additional instructions for the resumed session",
                    },
                    "cwd": {
                        "type": "string",
                        "description": "Working directory",
                    },
                },
                "required": ["session_id", "cwd"],
            },
        ),
        Tool(
            name="codex_sessions",
            description="List recent Codex sessions with their IDs, timestamps, and summaries.",
            inputSchema={
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Number of sessions to return (default: 10)",
                        "default": 10,
                    },
                },
            },
        ),
        Tool(
            name="codex_skills",
            description=(
                "List or search Codex skills — reusable task templates stored in ~/.codex/skills/. "
                "Skills help Codex perform consistent, high-quality work on repeated task types."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "search": {
                        "type": "string",
                        "description": "Optional search term to filter skills",
                    },
                },
            },
        ),
        Tool(
            name="codex_memories",
            description=(
                "List Codex project memories for a directory. "
                "Memories are persistent notes Codex stores about a codebase."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "cwd": {
                        "type": "string",
                        "description": "Project directory to list memories for",
                    },
                },
                "required": ["cwd"],
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    result = _dispatch(name, arguments)
    return [TextContent(type="text", text=result)]


def _dispatch(name: str, args: dict) -> str:
    if name == "codex_build":
        return _codex_build(
            prompt=args["prompt"],
            cwd=args["cwd"],
            model=args.get("model", DEFAULT_MODEL),
            timeout=args.get("timeout", DEFAULT_TIMEOUT),
        )
    elif name == "codex_review":
        return _codex_review(
            cwd=args["cwd"],
            focus=args.get("focus"),
            model=args.get("model", DEFAULT_MODEL),
        )
    elif name == "codex_query":
        return _codex_query(
            prompt=args["prompt"],
            cwd=args.get("cwd"),
            model=args.get("model", DEFAULT_MODEL),
        )
    elif name == "codex_resume":
        return _codex_resume(
            session_id=args["session_id"],
            cwd=args["cwd"],
            prompt=args.get("prompt"),
        )
    elif name == "codex_sessions":
        return _codex_sessions(limit=args.get("limit", 10))
    elif name == "codex_skills":
        return _codex_skills(search=args.get("search"))
    elif name == "codex_memories":
        return _codex_memories(cwd=args["cwd"])
    else:
        return f"Unknown tool: {name}"


def _codex_build(prompt: str, cwd: str, model: str = DEFAULT_MODEL, timeout: int = DEFAULT_TIMEOUT) -> str:
    if not os.path.isdir(cwd):
        return f"Error: directory not found: {cwd}"
    output_file = f"/tmp/codex-mcp-{int(time.time())}.txt"
    cmd = [
        CODEX_BIN, "exec",
        "--dangerously-bypass-approvals-and-sandbox",
        "-m", model,
        "-C", cwd,
        "-o", output_file,
        prompt,
    ]
    start = time.time()
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
        duration = round(time.time() - start, 1)
        output = ""
        if os.path.exists(output_file):
            output = Path(output_file).read_text()[:6000]
            os.unlink(output_file)
        if not output:
            output = (result.stdout or "")[:6000]
        if result.returncode != 0 and not output:
            return f"codex failed (exit {result.returncode}, {duration}s):\n{(result.stderr or '')[:2000]}"
        return f"codex_build completed in {duration}s (model: {model})\n\n{output}"
    except subprocess.TimeoutExpired:
        return f"Timed out after {timeout}s"
    except FileNotFoundError:
        return "codex not found. Install: npm install -g @openai/codex"
    except Exception as e:
        return f"Error: {e}"


def _codex_review(cwd: str, focus: str | None = None, model: str = DEFAULT_MODEL) -> str:
    if not os.path.isdir(cwd):
        return f"Error: directory not found: {cwd}"
    cmd = [CODEX_BIN, "exec", "review", "-m", model, "-C", cwd]
    if focus:
        cmd += ["--", focus]
    return _run_codex(cmd, cwd=cwd, timeout=300)


def _codex_query(prompt: str, cwd: str | None = None, model: str = DEFAULT_MODEL) -> str:
    cmd = [
        CODEX_BIN, "exec",
        "-m", model,
        "-c", "sandbox_permissions=[\"disk-full-read-access\"]",
        "--skip-git-repo-check",
        prompt,
    ]
    return _run_codex(cmd, cwd=cwd or "/tmp", timeout=120)


def _codex_resume(session_id: str, cwd: str, prompt: str | None = None) -> str:
    cmd = [
        CODEX_BIN, "exec", "resume",
        "--dangerously-bypass-approvals-and-sandbox",
        "-C", cwd,
        session_id,
    ]
    if prompt:
        cmd += [prompt]
    return _run_codex(cmd, cwd=cwd, timeout=DEFAULT_TIMEOUT)


def _codex_sessions(limit: int = 10) -> str:
    sessions_dir = Path.home() / ".codex" / "sessions"
    if not sessions_dir.exists():
        return "No sessions found."
    sessions = sorted(sessions_dir.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)[:limit]
    lines = []
    for s in sessions:
        mtime = time.strftime("%Y-%m-%d %H:%M", time.localtime(s.stat().st_mtime))
        # Try to read first line of session for summary
        summary = ""
        try:
            files = list(s.iterdir()) if s.is_dir() else []
            for f in files:
                if f.suffix in (".json", ".jsonl"):
                    content = f.read_text()[:500]
                    if content:
                        summary = content[:100].replace("\n", " ")
                    break
        except Exception:
            pass
        lines.append(f"{s.name} | {mtime} | {summary}")
    return "\n".join(lines) if lines else "No sessions found."


def _codex_skills(search: str | None = None) -> str:
    skills_dir = Path.home() / ".codex" / "skills"
    if not skills_dir.exists():
        return "No skills directory found at ~/.codex/skills/"
    skills = list(skills_dir.rglob("*.md")) + list(skills_dir.rglob("*.txt"))
    if search:
        search_lower = search.lower()
        skills = [s for s in skills if search_lower in s.name.lower() or
                  search_lower in (s.read_text()[:200].lower() if s.exists() else "")]
    if not skills:
        return f"No skills found{f' matching {search!r}' if search else ''}."
    lines = []
    for skill in sorted(skills)[:20]:
        # Read first line as description
        try:
            first_line = skill.read_text().split("\n")[0].strip("# ").strip()
        except Exception:
            first_line = ""
        lines.append(f"{skill.stem}: {first_line}")
    return "\n".join(lines)


def _codex_memories(cwd: str) -> str:
    memories_dir = Path.home() / ".codex" / "memories"
    if not memories_dir.exists():
        return "No memories directory."
    # Codex stores memories keyed by repo path hash or name
    cwd_path = Path(cwd).resolve()
    results = []
    for f in memories_dir.rglob("*.md"):
        try:
            content = f.read_text()
            if str(cwd_path) in content or cwd_path.name in content:
                results.append(f"=== {f.name} ===\n{content[:1000]}")
        except Exception:
            pass
    if not results:
        # Return all memories if no match
        all_mem = list(memories_dir.rglob("*.md"))[:5]
        if not all_mem:
            return "No memories found."
        results = [f"=== {f.name} ===\n{f.read_text()[:500]}" for f in all_mem]
    return "\n\n".join(results)


if __name__ == "__main__":
    import asyncio
    asyncio.run(stdio_server(app))
