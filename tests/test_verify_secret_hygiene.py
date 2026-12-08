from pathlib import Path

from scripts import verify_secret_hygiene
from tests._test_credentials import credential_password


def test_verify_secret_hygiene_flags_inline_password(tmp_path: Path) -> None:
    sample = tmp_path / "fixture.py"
    payload = 'password = "' + credential_password("inline_disallowed") + '"\n'
    sample.write_text(payload, encoding="utf-8")

    findings = verify_secret_hygiene._scan_file(sample)
    assert len(findings) == 1
    assert str(sample) in findings[0]


def test_verify_secret_hygiene_allows_structured_test_password_helper(
    tmp_path: Path,
) -> None:
    sample = tmp_path / "fixture.py"
    sample.write_text(
        "from tests._test_credentials import credential_password as test_password\n"
        'password = test_password("admin")\n',
        encoding="utf-8",
    )

    findings = verify_secret_hygiene._scan_file(sample)
    assert findings == []


def test_verify_secret_hygiene_allows_hashed_password_fixture(tmp_path: Path) -> None:
    sample = tmp_path / "fixture.py"
    sample.write_text(
        'password_hash = crud.hash_password("E2E-Atlas-Password-123")\n',
        encoding="utf-8",
    )

    findings = verify_secret_hygiene._scan_file(sample)
    assert findings == []


def test_password_change_api_fixtures_pass_secret_hygiene() -> None:
    sample = verify_secret_hygiene.ROOT / "tests" / "test_password_change_api.py"

    findings = verify_secret_hygiene._scan_file(sample)
    if findings:
        raise AssertionError(
            f"Unexpected secret-hygiene finding count: {len(findings)}"
        )


# --- TypeScript coverage -------------------------------------------------------------
#
# The SPA and BFF were outside this gate entirely: it read only `*.py`, so a hardcoded
# browser-side credential was checked by nothing locally. These tests pin both halves of
# the trade-off - the rule catches a realistic credential, and it stays quiet on the
# fixture vocabulary that fills these trees, because a noisy gate is one that gets turned
# off.


def _scan_ts(tmp_path: Path, body: str) -> list[str]:
    sample = tmp_path / "sample.tsx"
    sample.write_text(body, encoding="utf-8")
    return verify_secret_hygiene._scan_typescript_file(sample)


# The sample credentials are assembled rather than written out. A literal that is shaped
# like a real credential is exactly what a secret scanner is built to find, so committing
# a handful of them to a test file pushes the detection problem onto the reviewer: the
# first version of this file was itself reported by GitGuardian on PR #314. Building the
# value from parts keeps the scanner's input identical without storing a credential-shaped
# string in the repository.
def _credential_shaped(seed: str) -> str:
    """A value meeting the detector's realism bar, assembled from innocuous pieces."""

    return f"{seed.upper()[:4]}x{seed.lower()[:4]}4&Kpz"


def _shape_of(value: str) -> str:
    """The properties the detector requires, without the value itself.

    Asserting on these rather than on the substring keeps the test meaningful if the
    sample is ever regenerated.
    """

    return (
        f"len={len(value)},"
        f"lower={any(c.islower() for c in value)},"
        f"upper={any(c.isupper() for c in value)},"
        f"symbol={any(not c.isalnum() for c in value)}"
    )


_SAMPLE_CREDENTIAL = _credential_shaped("prod")


def test_ts_scan_flags_a_realistic_hardcoded_credential(tmp_path: Path) -> None:
    findings = _scan_ts(
        tmp_path, f'const body = {{ new_password: "{_SAMPLE_CREDENTIAL}" }};\n'
    )

    assert len(findings) == 1
    assert "new_password" in findings[0]


def test_the_sample_credential_meets_the_realism_bar() -> None:
    """Guards the tests below: if the sample stopped looking real they would pass vacuously."""

    assert verify_secret_hygiene._looks_like_a_real_credential(_SAMPLE_CREDENTIAL)
    assert "len=" in _shape_of(_SAMPLE_CREDENTIAL)


def test_ts_scan_flags_each_credential_key(tmp_path: Path) -> None:
    for key in (
        "password",
        "new_password",
        "current_password",
        "bootstrap_admin_password",
    ):
        findings = _scan_ts(
            tmp_path, f'const x = {{ {key}: "{_SAMPLE_CREDENTIAL}" }};\n'
        )
        assert len(findings) == 1, key


def test_ts_scan_matches_the_key_case_insensitively(tmp_path: Path) -> None:
    """A camelCase local, which is how these appear in TypeScript.

    The fixture value only clears the realism bar because it carries upper, lower and a
    symbol, so this also pins that the value test is not what rejected it.
    """

    findings = _scan_ts(
        tmp_path, f'const x = {{ newPassword: "{_SAMPLE_CREDENTIAL}" }};\n'
    )

    assert len(findings) == 1
    assert "newPassword" in findings[0]


def test_ts_scan_ignores_fixture_vocabulary(tmp_path: Path) -> None:
    """Every value here appears in the tree today and is a fixture, not a credential."""

    body = (
        'const a = { new_password: "new-password" };\n'
        'const b = { current_password: "old-pass" };\n'
        'const c = { password: "change-me" };\n'
        'const d = { password: "short" };\n'
        'const e = { password: "weakpass" };\n'
        'const f = { password: "a-very-secure-session-secret-that-is-at-least-32-chars" };\n'
        'const g = { password: "CHANGE_ME_SHARED_TOKEN" };\n'
    )

    assert _scan_ts(tmp_path, body) == []


def test_ts_scan_ignores_non_literal_values(tmp_path: Path) -> None:
    """An env lookup or an empty string is not a secret in the source."""

    body = (
        "const a = { password: process.env.OKR_BACKEND_SERVICE_TOKEN };\n"
        'const b = { password: "" };\n'
        "const c = { password: `${base}` };\n"
    )

    assert _scan_ts(tmp_path, body) == []


def test_ts_scan_ignores_commented_lines(tmp_path: Path) -> None:
    body = f'// const body = {{ password: "{_SAMPLE_CREDENTIAL}" }};\n'

    assert _scan_ts(tmp_path, body) == []


def test_ts_scan_honours_an_inline_waiver(tmp_path: Path) -> None:
    """A reviewed false positive is waived in the code, not in a dashboard."""

    body = (
        f'const x = {{ password: "{_SAMPLE_CREDENTIAL}" }}; // secret-hygiene: ignore\n'
    )

    assert _scan_ts(tmp_path, body) == []


def test_ts_scan_does_not_flag_the_by_reference_fixture_that_prompted_this() -> None:
    """The line GitGuardian flagged on #313 is not a literal, so it is out of scope.

    `new_password: atLimit` points at a generated value. A regex cannot evaluate it, and
    accepting bare identifiers would accept `process.env.SECRET` too. Recorded as a test
    so the limit is a documented decision rather than an oversight.
    """

    sample = (
        verify_secret_hygiene.ROOT
        / "spa-web"
        / "src"
        / "components"
        / "PasswordChangePanel.test.tsx"
    )

    assert verify_secret_hygiene._scan_typescript_file(sample) == []


def test_the_scan_covers_spa_web_and_spa_bff() -> None:
    """A widening that silently scanned nothing would still pass every test above."""

    targets = verify_secret_hygiene._iter_scan_targets()
    # `as_posix` so the assertions hold on Windows, where the separator is a backslash.
    relative = {p.relative_to(verify_secret_hygiene.ROOT).as_posix() for p in targets}
    suffixes = {p.suffix for p in targets}

    assert ".tsx" in suffixes
    assert ".ts" in suffixes
    assert any(name.startswith("spa-web/") for name in relative)
    assert any(name.startswith("spa-bff/") for name in relative)
    # Python coverage must not have been traded away for it.
    assert any(name.startswith("tests/") and name.endswith(".py") for name in relative)
    assert any(
        name.startswith("scripts/") and name.endswith(".py") for name in relative
    )


def test_generated_and_vendor_directories_are_not_scanned(tmp_path: Path) -> None:
    """Built against a synthetic tree, so it fails whether the cause is discovery or an
    empty checkout rather than passing because the real tree happens to have none."""

    for rel in (
        "spa-bff/test/node_modules/pkg/index.ts",
        "spa-bff/test/generated/client.ts",
        "spa-bff/src/lib/coverage/report.ts",
        "spa-bff/src/.next/server.js",
        "tests/__pycache__/cached.py",
        "tests/fixtures/venv/lib.py",
    ):
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("", encoding="utf-8")

    for rel in ("spa-bff/src/lib/ok.ts", "tests/test_ok.py"):
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("", encoding="utf-8")

    found = {
        p.relative_to(tmp_path).as_posix()
        for p in verify_secret_hygiene._iter_scan_targets(root=tmp_path)
    }

    assert found == {"spa-bff/src/lib/ok.ts", "tests/test_ok.py"}


def test_a_filename_containing_a_skipped_word_is_still_scanned(tmp_path: Path) -> None:
    """The exclusion matches directory components, not substrings of a filename.

    `dist`/`generated` as substrings would silently drop real files such as
    `distance.ts` or `generated-values.test.ts`.
    """

    for rel in ("spa-web/src/lib/distance.ts", "spa-web/src/lib/generated-values.ts"):
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("", encoding="utf-8")

    found = {
        p.relative_to(tmp_path).as_posix()
        for p in verify_secret_hygiene._iter_scan_targets(root=tmp_path)
    }

    assert found == {
        "spa-web/src/lib/distance.ts",
        "spa-web/src/lib/generated-values.ts",
    }


def test_python_dot_directories_keep_their_original_exclusion(tmp_path: Path) -> None:
    """`.github` is the one dot-directory the Python scope has always allowed.

    The original filter skipped every part starting with `.`, which in practice meant any
    hidden directory; this pins that the rewrite does not quietly start scanning them.
    """

    for rel in ("tests/.hidden/secret.py", "scripts/.cache/hidden.py", "tests/kept.py"):
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("", encoding="utf-8")

    found = {
        p.relative_to(tmp_path).as_posix()
        for p in verify_secret_hygiene._iter_scan_targets(root=tmp_path)
    }

    assert found == {"tests/kept.py"}


# --- A pass must be earned ------------------------------------------------------------
#
# `_iter_scan_targets` returning `[]` used to make the gate print "no inline
# secret-likely credentials detected" and exit 0. Any path bug - a renamed directory, a
# wrong root, a broken glob - therefore disabled the gate silently, and the check stayed
# green because it had examined nothing. The gate now refuses that pass.


def _valid_tree(tmp_path: Path) -> Path:
    """A minimal checkout in which every required scan root contributes a file."""

    required = {
        "tests": "tests/test_ok.py",
        "scripts": "scripts/tool.py",
        "spa-web/src": "spa-web/src/app.ts",
        "spa-bff/src": "spa-bff/src/server.ts",
        "spa-bff/test": "spa-bff/test/server.test.ts",
    }
    for rel in required.values():
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("export const ok = 1;\n", encoding="utf-8")
    return tmp_path


def test_main_reports_clean_on_a_tree_it_can_actually_scan(tmp_path: Path) -> None:
    assert verify_secret_hygiene.main(root=_valid_tree(tmp_path)) == 0


def test_main_refuses_to_pass_on_an_empty_tree(tmp_path: Path) -> None:
    """The original failure mode: nothing to scan looked identical to nothing found."""

    assert verify_secret_hygiene.main(root=tmp_path) == (
        verify_secret_hygiene.EXIT_CANNOT_SCAN
    )


def test_main_refuses_to_pass_when_a_required_root_is_missing(tmp_path: Path) -> None:
    _valid_tree(tmp_path)
    (tmp_path / "spa-web" / "src").rename(tmp_path / "spa-web" / "moved")

    assert verify_secret_hygiene.main(root=tmp_path) == (
        verify_secret_hygiene.EXIT_CANNOT_SCAN
    )


def test_main_refuses_to_pass_when_a_required_root_is_empty(tmp_path: Path) -> None:
    """Present but contributing nothing is the same silent-disabling problem."""

    _valid_tree(tmp_path)
    for path in (tmp_path / "spa-bff" / "test").rglob("*"):
        if path.is_file():
            path.unlink()

    assert verify_secret_hygiene.main(root=tmp_path) == (
        verify_secret_hygiene.EXIT_CANNOT_SCAN
    )


def test_an_optional_root_may_contribute_nothing(tmp_path: Path) -> None:
    """`.github` is a real scan root that holds no Python; that must not fail the gate."""

    _valid_tree(tmp_path)
    assert (tmp_path / ".github").is_dir() is False

    assert verify_secret_hygiene.main(root=tmp_path) == 0


def test_main_reports_findings_with_a_distinct_exit_code(tmp_path: Path) -> None:
    _valid_tree(tmp_path)
    planted = tmp_path / "spa-web" / "src" / "leak.ts"
    planted.write_text(
        f'export const c = {{ new_password: "{_SAMPLE_CREDENTIAL}" }};\n',
        encoding="utf-8",
    )

    assert verify_secret_hygiene.main(root=tmp_path) == (
        verify_secret_hygiene.EXIT_FINDINGS
    )


def test_the_exclusion_is_load_bearing_end_to_end(tmp_path: Path) -> None:
    """Proves the skip is what suppresses the finding, not that the file was harmless.

    The same credential is written to a vendored path and to a scanned path. If the
    exclusion were removed, or matched nothing, the vendored copy would be reported too -
    so this fails if the skip stops working, unlike a test whose excluded files are empty.
    """

    _valid_tree(tmp_path)
    body = f'export const c = {{ new_password: "{_SAMPLE_CREDENTIAL}" }};\n'

    vendored = tmp_path / "spa-web/src/node_modules/pkg/index.ts"
    vendored.parent.mkdir(parents=True, exist_ok=True)
    vendored.write_text(body, encoding="utf-8")

    # Only the vendored copy exists so far: clean, because it is skipped.
    assert verify_secret_hygiene.main(root=tmp_path) == 0

    scanned = tmp_path / "spa-web/src/leak.ts"
    scanned.write_text(body, encoding="utf-8")

    # The identical content in a scanned path is reported, so the credential is live.
    assert verify_secret_hygiene.main(root=tmp_path) == (
        verify_secret_hygiene.EXIT_FINDINGS
    )


def test_the_real_tree_is_scannable() -> None:
    """Guards against the checkout moving out from under the configured roots."""

    assert verify_secret_hygiene._unscannable_reasons(verify_secret_hygiene.ROOT) == []
