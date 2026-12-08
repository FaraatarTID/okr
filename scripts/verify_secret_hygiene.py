from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


SENSITIVE_KEY_RE = re.compile(
    r"""
    (?:
        ["'](?P<key>password|new_password|bootstrap_admin_password)["']\s*:\s*
        ["'](?P<value>[^"']+)["']
        |
        (?<!def\s)(?<!class\s)\b(?P<assign_key>password|new_password|bootstrap_admin_password)\b\s*=\s*
        ["'](?P<assign_value>[^"']+)["']
    )
    """,
    re.IGNORECASE | re.VERBOSE,
)

# The TypeScript surface is scanned with a narrower rule than the Python one, on purpose.
#
# A broad "password-ish key assigned a string" rule was measured against the existing
# `spa-web` and `spa-bff` trees before this was written: it matched 108 lines, essentially
# all of them legitimate fixtures (`new_password: "new-password"`, `password: "change-me"`,
# the `config.test.ts` env-var table). A gate that fires on a hundred correct lines is one
# someone turns off, which is worse than no gate. So this rule only reports a literal that
# *looks like a credential someone actually uses* - long enough to matter, mixed case, with
# a digit or symbol - and ignores the fixture vocabulary the Python rule also allowlists.
#
# The same measurement is why the quoted-literal requirement stays: an over-long password
# fixture passed by reference (`new_password: atLimit`) cannot be found by a regex, and
# teaching the regex to accept it would mean accepting every expression, including
# `process.env.SECRET`. That value is not a secret in the source, so the honest answer is
# that this gate cannot see it and GitGuardian's heuristic is the control for it.
TS_SENSITIVE_KEY_RE = re.compile(
    r"""["']?(?P<key>password|new_password|current_password|bootstrap_admin_password)["']?
        \s*[:=]\s*
        ["'](?P<value>[^"'\n]{1,200})["']""",
    re.IGNORECASE | re.VERBOSE,
)

# Too short to be a credential, or a value made only of one character class.
_TS_MIN_SECRET_LENGTH = 12

# Words that mark a value as a fixture rather than a credential. Measured: every literal in
# the current tree that this rule would otherwise flag contains one of these.
_TS_FIXTURE_MARKERS = (
    "test",
    "password",
    "passwd",
    "old-pass",
    "new-pass",
    "wrong",
    "example",
    "sample",
    "dummy",
    "fake",
    "change-me",
    "changeme",
    "placeholder",
    "secret",
    "redacted",
    "todo",
)

ALLOWLIST_SUBSTRINGS = (
    "weakpass",
    "please-change",
    "placeholder",
    "CHANGE_ME_STRONG_BOOTSTRAP_PASSWORD",
    "unit-test",
    "e2e-atlas-password",
    "test-signing-secret",
    "super-secret-signing-key",
    "runtime-smoke",
    "smoke-secret",
    "session-secret",
    "signing-secret",
)


def _looks_like_a_real_credential(value: str) -> bool:
    """True for a literal that resembles a credential someone actually uses.

    Deliberately conservative: the cost of a false positive here is a gate that gets
    disabled, so an ambiguous value is left alone and GitGuardian covers the rest.
    """

    if len(value) < _TS_MIN_SECRET_LENGTH:
        return False
    if any(marker in value.lower() for marker in _TS_FIXTURE_MARKERS):
        return False
    has_lower = any(c.islower() for c in value)
    has_upper = any(c.isupper() for c in value)
    has_digit_or_symbol = any((not c.isalpha()) for c in value)
    return has_lower and has_upper and has_digit_or_symbol


def _is_allowed_key(key: str, value: str, line: str) -> bool:
    lowered = value.lower()
    if "test_password(" in line:
        return True
    if "change" in key:
        return True
    if re.search(r"\bnew_password\b\s*=", line):
        return True
    if "hash_password" in line:
        return True
    if any(token in lowered for token in ALLOWLIST_SUBSTRINGS):
        return True
    return False


def _scan_file(path: Path) -> list[str]:
    findings: list[str] = []
    text = path.read_text(encoding="utf-8", errors="replace").splitlines()
    for i, raw_line in enumerate(text, start=1):
        line = raw_line.strip()
        if "# secret-hygiene: ignore" in line:
            continue
        match = SENSITIVE_KEY_RE.search(raw_line)
        if not match:
            continue
        key = match.group("key") or match.group("assign_key")
        value = match.group("value") or match.group("assign_value")
        if _is_allowed_key(key, value, line):
            continue
        findings.append(f"{path}:{i}:{line}")
    return findings


def _scan_typescript_file(path: Path) -> list[str]:
    """Report a TypeScript line that assigns a realistic credential literal.

    Only a literal that `_looks_like_a_real_credential` accepts is reported; see the note
    on `TS_SENSITIVE_KEY_RE` for why this is narrower than the Python rule.
    """

    findings: list[str] = []
    text = path.read_text(encoding="utf-8", errors="replace").splitlines()
    for i, raw_line in enumerate(text, start=1):
        line = raw_line.strip()
        if "secret-hygiene: ignore" in line:
            continue
        if line.startswith("//") or line.startswith("*") or line.startswith("/*"):
            continue
        match = TS_SENSITIVE_KEY_RE.search(raw_line)
        if not match:
            continue
        if not _looks_like_a_real_credential(match.group("value")):
            continue
        findings.append(f"{path}:{i}:{line}")
    return findings


# Python trees keep their original scan scope. TypeScript is added because the SPA and BFF
# were outside every local secret check: this gate read only `*.py`, and the finding that
# prompted this came from GitGuardian rather than from the repository.
_PYTHON_SCAN_ROOTS = ("tests", "scripts", ".github")
_TYPESCRIPT_SCAN_ROOTS = ("spa-web/src", "spa-bff/src", "spa-bff/test")

# Directory names never descended into, for either language. Matched as exact path
# components so `spa-web/src/lib/generated-name.ts` is still scanned while `generated/`
# is not - a substring test would have skipped legitimate files whose names merely
# contain one of these words.
_SKIPPED_DIRECTORIES = frozenset(
    {
        "venv",
        ".venv",
        ".git",
        ".next",
        "node_modules",
        "generated",
        "coverage",
        "dist",
        "build",
        "__pycache__",
    }
)


def _iter_scan_targets(root: Path | None = None) -> list[Path]:
    """Every file this gate scans, in a stable order.

    `root` is injectable so the scope and the exclusions can be tested directly without
    depending on what happens to be in the checkout.
    """

    base = root or ROOT
    target_files: list[Path] = []

    def _skip(path: Path) -> bool:
        # Exact component match, plus any dot-directory other than `.github`, which the
        # Python scope has always included and this must not narrow.
        for part in path.parts:
            if part in _SKIPPED_DIRECTORIES:
                return True
            if part.startswith(".") and part != ".github":
                return True
        return False

    for pattern in _PYTHON_SCAN_ROOTS:
        scan_root = base / pattern
        if not scan_root.is_dir():
            continue
        for path in sorted(scan_root.rglob("*.py")):
            if _skip(path.relative_to(base)):
                continue
            target_files.append(path)

    for pattern in _TYPESCRIPT_SCAN_ROOTS:
        scan_root = base / pattern
        if not scan_root.is_dir():
            continue
        for path in sorted(scan_root.rglob("*")):
            if path.suffix not in (".ts", ".tsx"):
                continue
            if _skip(path.relative_to(base)):
                continue
            target_files.append(path)

    return target_files


def main() -> int:
    issues: list[str] = []
    for file in _iter_scan_targets():
        if file.suffix in (".ts", ".tsx"):
            issues.extend(_scan_typescript_file(file))
        else:
            issues.extend(_scan_file(file))

    if issues:
        print("[SECRET-HYGIENE] Disallowed inline test/fixture credentials detected:")
        for item in issues:
            print(f" - {item}")
        print(
            "Remediation: replace hardcoded credential values with "
            "tests._test_credentials.test_password(...) or environment-driven fixtures. "
            "A reviewed false positive can be waived with a `secret-hygiene: ignore` comment "
            "on the line, which records the decision in the code rather than in a dashboard."
        )
        return 1

    print("[SECRET-HYGIENE] No inline secret-likely credentials detected.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
