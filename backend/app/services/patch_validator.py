"""Isolated Temp-Dir Patch Validator with scrubbed subprocess environments."""

from __future__ import annotations

import ast
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from app.core.config import get_settings

_DRIVE_PREFIX_RE = re.compile(r"^[A-Za-z]:")
_MAX_FILES_PER_PATCH = 50
_MAX_FILE_BYTES = 512 * 1024
_MAX_TOTAL_BYTES = 2 * 1024 * 1024
_DISALLOWED_CONTROL_FILENAMES = frozenset(
    {
        "conftest.py",
        "pyproject.toml",
        "setup.cfg",
        "tox.ini",
        "pytest.ini",
        "ruff.toml",
        ".ruff.toml",
        "sitecustomize.py",
        "usercustomize.py",
    }
)
_WINDOWS_RESERVED_DEVICES = frozenset(
    {
        "con",
        "prn",
        "aux",
        "nul",
        *(f"com{i}" for i in range(1, 10)),
        *(f"lpt{i}" for i in range(1, 10)),
    }
)
_JS_TS_EXTS = frozenset({".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"})
_JS_EXEC_EXTS = frozenset({".js", ".mjs", ".cjs"})
_BINARY_EXTENSIONS = frozenset(
    {
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".ico",
        ".pdf",
        ".zip",
        ".gz",
        ".tar",
        ".exe",
        ".dll",
        ".so",
        ".dylib",
        ".pyc",
        ".pyo",
        ".wasm",
        ".bin",
        ".woff",
        ".woff2",
        ".ttf",
        ".eot",
    }
)


def _is_binary_content(content: str, raw_path: str) -> tuple[bool, str]:
    """Detect binary extensions, null bytes, replacement chars, or dense control characters."""
    suffix = Path(raw_path).suffix.lower()
    if suffix in _BINARY_EXTENSIONS:
        return True, f"Binary file extension '{suffix}' rejected."
    if "\x00" in content:
        return True, "Null byte detected in patch content (binary payload rejected)."
    if "\ufffd" in content:
        return True, "Corrupted UTF-8 replacement character detected in patch content."
    if content:
        ctrl_count = sum(1 for ch in content if ord(ch) < 32 and ch not in ("\n", "\r", "\t"))
        if ctrl_count > 0 and (ctrl_count / len(content)) > 0.02:
            return True, "Binary control character sequence detected in patch content."
    return False, ""

_SAFE_ENV_PASSTHROUGH = (
    "PATH",
    "SYSTEMROOT",
    "COMSPEC",
    "PATHEXT",
    "WINDIR",
    "LANG",
    "LC_ALL",
)


def build_scrubbed_env(temp_dir: Path) -> dict[str, str]:
    """Construct a secret-free subprocess environment isolated to temp_dir."""
    env: dict[str, str] = {}
    for key in _SAFE_ENV_PASSTHROUGH:
        val = os.environ.get(key)
        if val:
            env[key] = val

    temp_str = str(temp_dir.resolve())
    env["HOME"] = temp_str
    env["USERPROFILE"] = temp_str
    env["TMP"] = temp_str
    env["TEMP"] = temp_str
    env["TMPDIR"] = temp_str
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = temp_str
    return env


def _normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _resolve_tool_executable(name: str) -> str | None:
    venv_dir = Path(sys.executable).resolve().parent
    for candidate_name in (f"{name}.exe", name):
        candidate = venv_dir / candidate_name
        if candidate.is_file():
            return str(candidate)
    return shutil.which(name)


def _check_balanced_js_ts(content: str) -> tuple[bool, str]:
    """Verify non-empty JS/TS source and balanced delimiters outside strings/comments."""
    if not content.strip():
        return False, "File content is empty."

    pairs = {"(": ")", "[": "]", "{": "}"}
    closing = {")": "(", "]": "[", "}": "{"}
    stack: list[str] = []
    i = 0
    n = len(content)
    in_line_comment = False
    in_block_comment = False
    quote: str | None = None

    while i < n:
        ch = content[i]
        nxt = content[i + 1] if i + 1 < n else ""

        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
            i += 1
            continue
        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue
        if quote is not None:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue

        if ch == "/" and nxt == "/":
            in_line_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            i += 1
            continue
        if ch in pairs:
            stack.append(ch)
        elif ch in closing:
            if not stack or stack[-1] != closing[ch]:
                return False, f"Unbalanced closing delimiter '{ch}'."
            stack.pop()
        i += 1

    if quote is not None:
        return False, "Unterminated string literal."
    if in_block_comment:
        return False, "Unterminated block comment."
    if stack:
        return False, f"Unclosed delimiter '{stack[-1]}'."
    return True, "Balanced JS/TS delimiters."


def _validate_relative_path(raw_path: str, temp_root: Path) -> tuple[bool, str, Path | None]:
    if not raw_path or "\x00" in raw_path:
        return False, "Empty or null-byte path.", None

    unquoted = unquote(unquote(raw_path))
    if "\x00" in unquoted:
        return False, f"Encoded null byte rejected: '{raw_path}'.", None

    cleaned = raw_path.replace("\\", "/")
    cleaned_decoded = unquoted.replace("\\", "/")
    if cleaned != cleaned_decoded and (
        ".." in cleaned_decoded or cleaned_decoded.startswith("/") or _DRIVE_PREFIX_RE.match(cleaned_decoded)
    ):
        return False, f"Encoded path traversal rejected: '{raw_path}'.", None

    lower_cleaned = cleaned.lower()
    if "%2e" in lower_cleaned or "%2f" in lower_cleaned or "%5c" in lower_cleaned:
        return False, f"Percent-encoded path rejected: '{raw_path}'.", None
    if cleaned.startswith("/") or _DRIVE_PREFIX_RE.match(cleaned):
        return False, f"Absolute path rejected: '{raw_path}'.", None

    parts = [p for p in cleaned.split("/") if p != ""]
    if not parts:
        return False, f"Invalid empty relative path: '{raw_path}'.", None

    for idx, part in enumerate(parts):
        if part in (".", ".."):
            return False, f"Path traversal component rejected in '{raw_path}'.", None
        lower = part.lower()
        stem = lower.split(".", 1)[0]
        if stem in _WINDOWS_RESERVED_DEVICES:
            return False, f"Reserved device filename rejected in '{raw_path}'.", None
        if lower in {".git", ".github"}:
            return False, f"Protected repository control path '{part}' rejected in '{raw_path}'.", None
        if lower == ".env" or lower.startswith(".env."):
            return False, f".env file access rejected in '{raw_path}'.", None
        if idx == len(parts) - 1 and lower in _DISALLOWED_CONTROL_FILENAMES:
            return False, f"Untrusted config/hook file '{part}' rejected in sandbox.", None

    root_resolved = temp_root.resolve()
    target = temp_root.joinpath(*parts)

    # Check symlink escapes on any existing ancestor or target before writing
    probe = target
    while True:
        if probe.exists() and probe.is_symlink():
            return False, f"Symlink component rejected in '{raw_path}'.", None
        if probe == temp_root or probe.parent == probe:
            break
        probe = probe.parent

    resolved = target.resolve()
    if not resolved.is_relative_to(root_resolved):
        return False, f"Resolved path escapes temporary sandbox: '{raw_path}'.", None

    return True, "/".join(parts), resolved


class PatchValidator:
    """Validates generated code patches and tests inside an isolated TemporaryDirectory."""

    @staticmethod
    def validate(
        *,
        files_diff: list[dict[str, Any]],
        generated_tests: list[dict[str, Any]] | None = None,
        base_files: dict[str, str] | None = None,
        timeout_seconds: int | None = None,
        run_linters: bool = True,
        expected_head_sha: str | None = None,
        actual_head_sha: str | None = None,
        expected_base_sha: str | None = None,
        actual_base_sha: str | None = None,
    ) -> dict[str, Any]:
        """Run path safety, overwrite safety, SHA/binary checks, AST/syntax, and scrubbed linters."""
        timeout = (
            timeout_seconds
            if timeout_seconds is not None
            else get_settings().PATCH_VALIDATION_TIMEOUT_SECONDS
        )
        tests_list = generated_tests or []
        checks: list[dict[str, Any]] = []
        stdout_parts: list[str] = []
        stderr_parts: list[str] = []

        path_safety_ok = True
        overwrite_ok = True
        ast_ok = True
        binary_ok = True
        sha_ok = True
        ruff_ok: bool | None = None
        pytest_ok: bool | None = None
        eslint_ok: bool | None = None

        if expected_head_sha and actual_head_sha:
            if expected_head_sha != actual_head_sha:
                sha_ok = False
                overwrite_ok = False
                checks.append(
                    {
                        "name": "target_sha_verification",
                        "status": "failed",
                        "detail": (
                            f"Stale PR head SHA: expected {expected_head_sha[:12]}, "
                            f"actual {actual_head_sha[:12]}."
                        ),
                    }
                )
            else:
                checks.append(
                    {
                        "name": "target_sha_verification",
                        "status": "passed",
                        "detail": f"Verified target head SHA {actual_head_sha[:12]}.",
                    }
                )
        elif expected_head_sha or actual_head_sha:
            checks.append(
                {
                    "name": "target_sha_verification",
                    "status": "skipped",
                    "detail": "Only one side of target head SHA comparison was available.",
                    "skipped_reason": "partial sha context",
                }
            )

        if expected_base_sha and actual_base_sha and expected_base_sha != actual_base_sha:
            sha_ok = False
            overwrite_ok = False
            checks.append(
                {
                    "name": "base_sha_verification",
                    "status": "failed",
                    "detail": (
                        f"Stale base branch SHA: expected {expected_base_sha[:12]}, "
                        f"actual {actual_base_sha[:12]}."
                    ),
                }
            )

        if len(files_diff) + len(tests_list) > _MAX_FILES_PER_PATCH:
            checks.append(
                {
                    "name": "size_limit",
                    "status": "failed",
                    "detail": f"Patch touches {len(files_diff) + len(tests_list)} files (limit {_MAX_FILES_PER_PATCH}).",
                }
            )
            return {
                "validation_status": "failed",
                "ast_ok": False,
                "path_safety_ok": False,
                "overwrite_ok": False,
                "binary_ok": True,
                "sha_ok": sha_ok,
                "ruff_ok": None,
                "pytest_ok": None,
                "eslint_ok": None,
                "checks": checks,
                "stdout": "",
                "stderr": f"Patch exceeds maximum file count ({_MAX_FILES_PER_PATCH}).",
            }

        total_bytes = sum(
            len(str(item.get("after_code", "")).encode("utf-8", errors="ignore"))
            for item in files_diff
        ) + sum(
            len(str(item.get("content", "")).encode("utf-8", errors="ignore"))
            for item in tests_list
        )
        if total_bytes > _MAX_TOTAL_BYTES:
            checks.append(
                {
                    "name": "size_limit",
                    "status": "failed",
                    "detail": f"Patch size {total_bytes} bytes exceeds limit {_MAX_TOTAL_BYTES}.",
                }
            )
            return {
                "validation_status": "failed",
                "ast_ok": False,
                "path_safety_ok": False,
                "overwrite_ok": False,
                "binary_ok": True,
                "sha_ok": sha_ok,
                "ruff_ok": None,
                "pytest_ok": None,
                "eslint_ok": None,
                "checks": checks,
                "stdout": "",
                "stderr": f"Patch exceeds total byte limit ({_MAX_TOTAL_BYTES}).",
            }

        normalized_base: dict[str, str] | None = (
            {k.replace("\\", "/").lstrip("/"): _normalize_newlines(v) for k, v in base_files.items()}
            if base_files is not None
            else None
        )

        with tempfile.TemporaryDirectory(prefix="rg_patch_") as tmp_dir_str:
            temp_root = Path(tmp_dir_str)
            scrubbed_env = build_scrubbed_env(temp_root)

            # Materialize base snapshot files if provided so tests/imports resolve cleanly
            if normalized_base:
                for rel_path, base_content in normalized_base.items():
                    ok, norm_or_err, dest = _validate_relative_path(rel_path, temp_root)
                    if ok and dest is not None:
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        dest.write_text(base_content, encoding="utf-8")

            written_code_paths: list[Path] = []
            written_test_paths: list[Path] = []

            # Check 1 & Check 2: Path safety + overwrite safety on all patches & tests
            for item in files_diff:
                raw_path = str(item.get("file_path", ""))
                action = str(item.get("action", "modify"))
                before_code = str(item.get("before_code", ""))
                after_code = str(item.get("after_code", ""))

                ok, norm_or_err, dest = _validate_relative_path(raw_path, temp_root)
                if not ok or dest is None:
                    path_safety_ok = False
                    checks.append(
                        {"name": f"path_safety:{raw_path}", "status": "failed", "detail": norm_or_err}
                    )
                    continue
                norm_path = norm_or_err

                is_bin_after, bin_reason_after = _is_binary_content(after_code, norm_path)
                is_bin_before, bin_reason_before = _is_binary_content(before_code, norm_path)
                if is_bin_after or is_bin_before:
                    binary_ok = False
                    ast_ok = False
                    checks.append(
                        {
                            "name": f"binary_rejection:{norm_path}",
                            "status": "failed",
                            "detail": bin_reason_after or bin_reason_before,
                        }
                    )
                    continue

                if action == "create":
                    if normalized_base is not None and norm_path in normalized_base:
                        overwrite_ok = False
                        checks.append(
                            {
                                "name": f"overwrite_safety:{norm_path}",
                                "status": "failed",
                                "detail": "Cannot create file that already exists in base snapshot.",
                            }
                        )
                        continue
                elif action == "modify":
                    if normalized_base is not None:
                        if norm_path not in normalized_base:
                            overwrite_ok = False
                            checks.append(
                                {
                                    "name": f"overwrite_safety:{norm_path}",
                                    "status": "failed",
                                    "detail": "Target file for modify does not exist in base snapshot.",
                                }
                            )
                            continue
                        expected_base = _normalize_newlines(before_code).strip("\n")
                        actual_base = normalized_base[norm_path].strip("\n")
                        actual_padded = f"\n{actual_base}\n"
                        expected_padded = f"\n{expected_base}\n"
                        if not expected_base or (
                            expected_base != actual_base and expected_padded not in actual_padded
                        ):
                            overwrite_ok = False
                            checks.append(
                                {
                                    "name": f"overwrite_safety:{norm_path}",
                                    "status": "failed",
                                    "detail": "before_code does not match whole-line block in base snapshot.",
                                }
                            )
                            continue
                else:
                    overwrite_ok = False
                    checks.append(
                        {
                            "name": f"overwrite_safety:{norm_path}",
                            "status": "failed",
                            "detail": f"Unsupported file action '{action}'.",
                        }
                    )
                    continue

                if len(after_code.encode("utf-8", errors="ignore")) > _MAX_FILE_BYTES:
                    overwrite_ok = False
                    checks.append(
                        {
                            "name": f"size_limit:{norm_path}",
                            "status": "failed",
                            "detail": f"File exceeds {_MAX_FILE_BYTES} bytes limit.",
                        }
                    )
                    continue

                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(after_code, encoding="utf-8")
                written_code_paths.append(dest)

            written_code_rel = {p.relative_to(temp_root).as_posix() for p in written_code_paths}
            for test_item in tests_list:
                raw_path = str(test_item.get("file_path", ""))
                content = str(test_item.get("content", ""))
                ok, norm_or_err, dest = _validate_relative_path(raw_path, temp_root)
                if not ok or dest is None:
                    path_safety_ok = False
                    checks.append(
                        {
                            "name": f"path_safety:{raw_path}",
                            "status": "failed",
                            "detail": norm_or_err,
                        }
                    )
                    continue
                if norm_or_err in written_code_rel or (
                    normalized_base is not None and norm_or_err in normalized_base
                ):
                    overwrite_ok = False
                    checks.append(
                        {
                            "name": f"overwrite_safety:{norm_or_err}",
                            "status": "failed",
                            "detail": "Generated test cannot overwrite an existing base or patched file.",
                        }
                    )
                    continue
                is_bin_test, bin_reason_test = _is_binary_content(content, norm_or_err)
                if is_bin_test:
                    binary_ok = False
                    ast_ok = False
                    checks.append(
                        {
                            "name": f"binary_rejection:{norm_or_err}",
                            "status": "failed",
                            "detail": bin_reason_test,
                        }
                    )
                    continue
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(content, encoding="utf-8")
                written_test_paths.append(dest)

            if path_safety_ok:
                checks.append(
                    {
                        "name": "path_safety",
                        "status": "passed",
                        "detail": "All paths validated inside temporary directory.",
                    }
                )
            if overwrite_ok:
                checks.append(
                    {
                        "name": "overwrite_safety",
                        "status": "passed",
                        "detail": "Create/modify actions match base expectations.",
                    }
                )

            all_written = written_code_paths + written_test_paths

            # Check 3: AST & Syntax validation
            py_files: list[Path] = []
            js_ts_files: list[Path] = []
            for file_path in all_written:
                suffix = file_path.suffix.lower()
                rel = file_path.relative_to(temp_root).as_posix()
                try:
                    text = file_path.read_text(encoding="utf-8")
                except UnicodeDecodeError as exc:
                    binary_ok = False
                    ast_ok = False
                    checks.append(
                        {
                            "name": f"binary_rejection:{rel}",
                            "status": "failed",
                            "detail": f"Non-UTF-8 binary file rejected: {exc}",
                        }
                    )
                    continue

                if suffix == ".py":
                    py_files.append(file_path)
                    try:
                        ast.parse(text, filename=rel)
                        checks.append(
                            {"name": f"ast_python:{rel}", "status": "passed", "detail": "Valid AST."}
                        )
                    except SyntaxError as exc:
                        ast_ok = False
                        checks.append(
                            {
                                "name": f"ast_python:{rel}",
                                "status": "failed",
                                "detail": f"SyntaxError line {exc.lineno}: {exc.msg}",
                            }
                        )
                elif suffix == ".json":
                    try:
                        json.loads(text)
                        checks.append(
                            {"name": f"json_syntax:{rel}", "status": "passed", "detail": "Valid JSON."}
                        )
                    except json.JSONDecodeError as exc:
                        ast_ok = False
                        checks.append(
                            {
                                "name": f"json_syntax:{rel}",
                                "status": "failed",
                                "detail": f"JSONDecodeError line {exc.lineno}: {exc.msg}",
                            }
                        )
                elif suffix in _JS_TS_EXTS:
                    js_ts_files.append(file_path)
                    balanced, detail = _check_balanced_js_ts(text)
                    if not balanced:
                        ast_ok = False
                        checks.append(
                            {"name": f"js_ts_syntax:{rel}", "status": "failed", "detail": detail}
                        )
                    else:
                        checks.append(
                            {"name": f"js_ts_syntax:{rel}", "status": "passed", "detail": detail}
                        )

            # Check 4: Scrubbed subprocess checks with shared wall-clock deadline
            deadline = time.monotonic() + max(1, int(timeout))

            def _remaining_timeout() -> float:
                rem = deadline - time.monotonic()
                if rem <= 0.05:
                    raise subprocess.TimeoutExpired(cmd="patch_validator", timeout=timeout)
                return rem

            if run_linters and js_ts_files:
                node_bin = shutil.which("node")
                js_exec_files = [p for p in js_ts_files if p.suffix.lower() in _JS_EXEC_EXTS]
                if js_exec_files:
                    if node_bin:
                        for js_file in js_exec_files:
                            rel = js_file.relative_to(temp_root).as_posix()
                            try:
                                proc = subprocess.run(
                                    [node_bin, "--check", str(js_file)],
                                    check=False,
                                    cwd=str(temp_root),
                                    env=scrubbed_env,
                                    capture_output=True,
                                    text=True,
                                    timeout=_remaining_timeout(),
                                )
                                stdout_parts.append(proc.stdout)
                                stderr_parts.append(proc.stderr)
                                if proc.returncode != 0:
                                    ast_ok = False
                                    checks.append(
                                        {
                                            "name": f"node_check:{rel}",
                                            "status": "failed",
                                            "detail": proc.stderr.strip() or "node --check failed",
                                        }
                                    )
                                else:
                                    checks.append(
                                        {
                                            "name": f"node_check:{rel}",
                                            "status": "passed",
                                            "detail": "node --check passed.",
                                        }
                                    )
                            except subprocess.TimeoutExpired:
                                ast_ok = False
                                stderr_parts.append(f"node --check timed out after {timeout}s.")
                                checks.append(
                                    {
                                        "name": f"node_check:{rel}",
                                        "status": "failed",
                                        "detail": f"Timed out after {timeout}s.",
                                    }
                                )
                    else:
                        checks.append(
                            {
                                "name": "node_check",
                                "status": "skipped",
                                "detail": "Node.js binary not available in container.",
                                "skipped_reason": "node binary not installed",
                            }
                        )

                eslint_bin = shutil.which("eslint")
                if eslint_bin:
                    try:
                        proc = subprocess.run(
                            [eslint_bin, "--no-config-lookup", *[str(p) for p in js_ts_files]],
                            check=False,
                            cwd=str(temp_root),
                            env=scrubbed_env,
                            capture_output=True,
                            text=True,
                            timeout=_remaining_timeout(),
                        )
                        stdout_parts.append(proc.stdout)
                        stderr_parts.append(proc.stderr)
                        eslint_ok = proc.returncode == 0
                        checks.append(
                            {
                                "name": "eslint",
                                "status": "passed" if eslint_ok else "failed",
                                "detail": (proc.stdout + proc.stderr).strip() or "eslint finished.",
                            }
                        )
                    except subprocess.TimeoutExpired:
                        eslint_ok = False
                        stderr_parts.append(f"eslint timed out after {timeout}s.")
                        checks.append(
                            {
                                "name": "eslint",
                                "status": "failed",
                                "detail": f"Timed out after {timeout}s.",
                            }
                        )
                else:
                    checks.append(
                        {
                            "name": "eslint",
                            "status": "skipped",
                            "detail": "ESLint not available in backend test environment.",
                            "skipped_reason": "eslint binary not installed",
                        }
                    )

            if run_linters and py_files and path_safety_ok and overwrite_ok and ast_ok:
                ruff_bin = _resolve_tool_executable("ruff")
                if ruff_bin:
                    try:
                        proc = subprocess.run(
                            [ruff_bin, "check", "--no-cache", *[str(p) for p in py_files]],
                            check=False,
                            cwd=str(temp_root),
                            env=scrubbed_env,
                            capture_output=True,
                            text=True,
                            timeout=_remaining_timeout(),
                        )
                        stdout_parts.append(proc.stdout)
                        stderr_parts.append(proc.stderr)
                        ruff_ok = proc.returncode == 0
                        checks.append(
                            {
                                "name": "ruff",
                                "status": "passed" if ruff_ok else "failed",
                                "detail": (proc.stdout + proc.stderr).strip() or "ruff check passed.",
                            }
                        )
                    except subprocess.TimeoutExpired:
                        ruff_ok = False
                        stderr_parts.append(f"ruff timed out after {timeout}s.")
                        checks.append(
                            {
                                "name": "ruff",
                                "status": "failed",
                                "detail": f"Timed out after {timeout}s.",
                            }
                        )
                else:
                    checks.append(
                        {
                            "name": "ruff",
                            "status": "skipped",
                            "detail": "ruff binary not found.",
                            "skipped_reason": "ruff binary not installed",
                        }
                    )

                py_tests = [p for p in written_test_paths if p.suffix.lower() == ".py"]
                if py_tests:
                    pytest_bin = _resolve_tool_executable("pytest")
                    cmd = (
                        [pytest_bin, "-q", "-o", "cache_dir=.pytest_cache", *[str(p) for p in py_tests]]
                        if pytest_bin
                        else [sys.executable, "-m", "pytest", "-q", *[str(p) for p in py_tests]]
                    )
                    try:
                        proc = subprocess.run(
                            cmd,
                            check=False,
                            cwd=str(temp_root),
                            env=scrubbed_env,
                            capture_output=True,
                            text=True,
                            timeout=_remaining_timeout(),
                        )
                        stdout_parts.append(proc.stdout)
                        stderr_parts.append(proc.stderr)
                        pytest_ok = proc.returncode == 0
                        checks.append(
                            {
                                "name": "pytest",
                                "status": "passed" if pytest_ok else "failed",
                                "detail": (proc.stdout + proc.stderr).strip() or "pytest finished.",
                            }
                        )
                    except subprocess.TimeoutExpired:
                        pytest_ok = False
                        stderr_parts.append(f"pytest timed out after {timeout}s.")
                        checks.append(
                            {
                                "name": "pytest",
                                "status": "failed",
                                "detail": f"Timed out after {timeout}s.",
                            }
                        )
                else:
                    checks.append(
                        {
                            "name": "pytest",
                            "status": "skipped",
                            "detail": "No Python test files generated.",
                            "skipped_reason": "no python test files generated",
                        }
                    )

        overall_passed = (
            path_safety_ok
            and overwrite_ok
            and ast_ok
            and binary_ok
            and sha_ok
            and (ruff_ok is not False)
            and (pytest_ok is not False)
            and (eslint_ok is not False)
        )
        return {
            "validation_status": "passed" if overall_passed else "failed",
            "ast_ok": ast_ok,
            "path_safety_ok": path_safety_ok,
            "overwrite_ok": overwrite_ok,
            "binary_ok": binary_ok,
            "sha_ok": sha_ok,
            "ruff_ok": ruff_ok,
            "pytest_ok": pytest_ok,
            "eslint_ok": eslint_ok,
            "checks": checks,
            "stdout": "\n".join(part for part in stdout_parts if part).strip(),
            "stderr": "\n".join(part for part in stderr_parts if part).strip(),
        }


    @classmethod
    async def validate_async(cls, **kwargs: Any) -> dict[str, Any]:
        """Run PatchValidator.validate off the asyncio event loop via asyncio.to_thread."""
        return await asyncio.to_thread(cls.validate, **kwargs)


def validate_patch_isolated(
    *,
    files_diff: list[dict[str, Any]],
    generated_tests: list[dict[str, Any]] | None = None,
    base_files: dict[str, str] | None = None,
    timeout_seconds: int | None = None,
    run_linters: bool = True,
    expected_head_sha: str | None = None,
    actual_head_sha: str | None = None,
    expected_base_sha: str | None = None,
    actual_base_sha: str | None = None,
) -> dict[str, Any]:
    """Convenience function calling PatchValidator.validate."""
    return PatchValidator.validate(
        files_diff=files_diff,
        generated_tests=generated_tests,
        base_files=base_files,
        timeout_seconds=timeout_seconds,
        run_linters=run_linters,
        expected_head_sha=expected_head_sha,
        actual_head_sha=actual_head_sha,
        expected_base_sha=expected_base_sha,
        actual_base_sha=actual_base_sha,
    )
