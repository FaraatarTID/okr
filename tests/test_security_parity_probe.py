"""The security-parity probe must fail when a control is missing, not only pass when present.

A probe that reports `passed` against a stack without the control is worse than no probe:
it manufactures evidence. These tests run the probe against a simulated stack in which each
control can be switched off, and require the matching control to come back `failed`.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path
from urllib.parse import urlparse

import pytest

from scripts.security_parity_probe import (
    CONTROL_NAMES,
    Response,
    Target,
    build_document,
    capture_notes,
    main,
    run_probe,
    write_evidence,
)
from scripts.validate_security_parity import validate_security_parity
from src.utils.crypto_utils import (
    SIGNED_CONTEXT_HEADERS,
    body_digest_hex,
    canonical_signing_payload,
)
from tests import _test_credentials

WEB, BFF, BACKEND = "http://web", "http://bff", "http://backend"
PROBE_PW = _test_credentials.test_password("security_parity_probe")
SIGNING_SECRET = "secret"
TARGET = Target(
    web_url=WEB,
    username="admin",
    password=PROBE_PW,
    bff_url=BFF,
    backend_url=BACKEND,
    service_token="tok",
    signing_secret=SIGNING_SECRET,
    max_burst=100,
)


class FakeStack:
    """A stack that behaves like the released one unless a control is disabled."""

    def __init__(self, **disabled: bool) -> None:
        self.off = {name for name, value in disabled.items() if value}
        self.limit = 60
        self.hits: dict[str, int] = {}

    def __call__(
        self, method: str, url: str, headers: dict[str, str], body: bytes | None
    ) -> Response:
        h = {k.lower(): v for k, v in headers.items()}
        if url.startswith(BACKEND):
            return self._backend(method, url, body, h)
        if url.startswith(BFF):
            return self._bff(url, h)
        return self._web(method, url, h)

    def _origin_refused(self, h: dict[str, str]) -> bool:
        if "origin" in self.off:
            return False
        if "originstrict" in self.off and h.get("cookie"):
            # a guard that also blocks same-origin state changes made with a session
            return True
        if "sec-fetch-site" in h:
            return h["sec-fetch-site"] not in {"same-origin", "none"}
        return "origin" in h and h["origin"] != "http://web"

    def _web(self, method: str, url: str, h: dict[str, str]) -> Response:
        path = url[len(WEB) :]
        if method != "GET" and self._origin_refused(h):
            # An unrelated 403 (a WAF, say) must not be mistaken for the origin guard.
            code = "FORBIDDEN" if "origincode" in self.off else "INVALID_ORIGIN"
            return Response(403, body={"code": code})
        if "gatewaydown" in self.off:
            return Response(502, body={"error": "BFF request failed."})
        if path == "/api/session/login":
            return self._login(h)
        if path.startswith("/api/backend/"):
            return self._backend_route(method, path[len("/api/backend") :], h)
        return Response(404)

    def _login(self, h: dict[str, str]) -> Response:
        key = h.get("x-okr-client-ip", "")
        if key:
            if "globallimit" in self.off:
                key = "shared"  # one bucket for everyone, so a burst throttles all clients
            self.hits[key] = self.hits.get(key, 0) + 1
            if "ratelimit" not in self.off and self.hits[key] > self.limit:
                headers = {} if "retryafter" in self.off else {"retry-after": "30"}
                return Response(429, headers=headers, body={"code": "RATE_LIMITED"})
        return Response(401, body={"code": "AUTH_INVALID_CREDENTIALS"})

    def _backend_route(self, method: str, path: str, h: dict[str, str]) -> Response:
        listed_out = path.startswith("/v1/not-a-route") or (
            path.startswith("/v1/state/") and "allowlist" not in self.off
        )
        if listed_out:
            code = (
                "FORBIDDEN" if "allowlistcode" in self.off else "ROUTE_NOT_ALLOWLISTED"
            )
            return Response(403, body={"code": code})
        if method == "POST" and "csrf" not in self.off:
            token = h.get("x-xsrf-token", "")
            if "csrfstrict" in self.off or not token or token != "csrf-value":
                code = "FORBIDDEN" if "csrfcode" in self.off else "INVALID_CSRF_TOKEN"
                return Response(403, body={"code": code})
        return Response(422, body={"code": "HTTP_422"})

    def _bff(self, url: str, h: dict[str, str]) -> Response:
        actor = h.get("x-okr-actor")
        if "actorstrict" in self.off:  # refuses even the session's own actor
            return Response(403, body={"code": "INVALID_ACTOR_HEADER"})
        if actor and actor != "admin" and "actor" not in self.off:
            code = "FORBIDDEN" if "actorcode" in self.off else "INVALID_ACTOR_HEADER"
            return Response(403, body={"code": code})
        return Response(422, body={"code": "HTTP_422"})

    def _backend(
        self,
        method: str,
        url: str,
        body: bytes | None,
        h: dict[str, str],
    ) -> Response:
        if "signing" in self.off:
            return Response(200, body={})
        if h.get("x-okr-service-token") != "tok":
            return Response(401, body={"detail": "Unauthorized service token."})
        if not h.get("x-okr-signature"):
            return Response(401, body={"detail": "Missing signed request headers."})
        if not self._signature_valid(method, url, body, h):
            return Response(401, body={"detail": "Invalid request signature."})
        # A correct signature is not a 200 on this route. /v1/read/query is actor-bound,
        # so the real backend refuses a signature-valid request that carries no session
        # with a *different* 401. Modelled here because the probe must not mistake that
        # later refusal for a signature rejection — a real run caught exactly that.
        return Response(
            401, body={"detail": "Actor-bound route requires a signed actor."}
        )

    def _signature_valid(
        self, method: str, url: str, body: bytes | None, h: dict[str, str]
    ) -> bool:
        """Recompute the expected signature from what the request actually carries.

        `signingcontext` is the control. With it off, the stack behaves like the backend
        before the fix: it verifies only the method, path and body, so a correctly signed
        request whose forwarded context headers were tampered with is still accepted and
        the probe's tamper checks fail. With it on, the context headers are folded into
        the payload, so tampering is refused — which is what the probe detects.

        Recomputation rather than a marker header, because the probe must not be handed
        the answer: it proves the property only if the stack derives it independently.

        `signingquery` is the second control, for the same reason. With it off the stack
        verifies the method, path and body but not the query, which is the backend before
        the query-string fix: a signed request whose query was rewritten is still
        accepted there. Modelled separately from `signingcontext` because the two slots
        were added by different fixes and either could regress alone.
        """
        payload = canonical_signing_payload(
            method=method,
            path=urlparse(url).path,
            query="" if "signingquery" in self.off else urlparse(url).query,
            timestamp=h.get("x-okr-timestamp", ""),
            nonce=h.get("x-okr-nonce", ""),
            body_digest=body_digest_hex(body or b""),
            context=(
                None
                if "signingcontext" in self.off
                else {
                    name: h[name]
                    for name in SIGNED_CONTEXT_HEADERS
                    if h.get(name) is not None
                }
            ),
        )
        expected = hmac.new(
            b"secret", payload.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, h.get("x-okr-signature", ""))


class LoginAwareStack(FakeStack):
    """Same, but a good login issues cookies, as the real BFF does."""

    def _login(self, h: dict[str, str]) -> Response:
        if h.get("x-okr-client-ip"):
            return super()._login(h)
        flags = ["HttpOnly", "SameSite=Lax", "Max-Age=3600"]
        for gone, flag in (
            ("nohttponly", "HttpOnly"),
            ("nosamesite", "SameSite=Lax"),
            ("nomaxage", "Max-Age=3600"),
        ):
            if gone in self.off:
                flags.remove(flag)
        attrs = "".join(f"; {flag}" for flag in flags)
        return Response(
            200,
            set_cookies=[
                f"okr_spa_session=sess{attrs}",
                "okr_csrf_token=csrf-value; SameSite=Strict; Max-Age=3600",
            ],
            body={"success": True},
        )


def _statuses(stack: FakeStack, target: Target = TARGET) -> dict[str, str]:
    return {c["name"]: c["status"] for c in run_probe(target, stack)}


def test_a_stack_with_every_control_passes_every_control() -> None:
    statuses = _statuses(LoginAwareStack())
    assert list(statuses) == list(CONTROL_NAMES)
    assert set(statuses.values()) == {"passed"}


@pytest.mark.parametrize(
    ("disabled", "control"),
    [
        ("nohttponly", "session_cookie_protection"),
        ("nosamesite", "session_cookie_protection"),
        ("nomaxage", "session_cookie_protection"),
        ("origin", "csrf_and_origin_controls"),
        ("originstrict", "csrf_and_origin_controls"),
        ("origincode", "csrf_and_origin_controls"),
        ("csrf", "csrf_and_origin_controls"),
        ("csrfstrict", "csrf_and_origin_controls"),
        ("csrfcode", "csrf_and_origin_controls"),
        ("actor", "actor_binding"),
        ("actorstrict", "actor_binding"),
        ("actorcode", "actor_binding"),
        ("signing", "request_signing"),
        ("signingcontext", "request_signing"),
        ("signingquery", "request_signing"),
        ("allowlist", "route_allowlisting"),
        ("allowlistcode", "route_allowlisting"),
        ("ratelimit", "rate_limiting"),
        ("retryafter", "rate_limiting"),
        ("globallimit", "rate_limiting"),
    ],
)
def test_a_missing_control_is_reported_failed(disabled: str, control: str) -> None:
    """Break exactly one behaviour: exactly its control fails and nothing else does."""
    statuses = _statuses(LoginAwareStack(**{disabled: True}))
    assert statuses[control] == "failed", f"{disabled} off but {control} did not fail"
    others = {name: status for name, status in statuses.items() if name != control}
    assert set(others.values()) == {"passed"}, f"{disabled} bled into: {others}"


def test_an_unreachable_stack_does_not_pass() -> None:
    def down(*_: object) -> Response:
        return Response(502, body={"error": "BFF request failed."})

    statuses = _statuses(down)  # type: ignore[arg-type]
    assert "passed" not in statuses.values()


def test_a_control_whose_target_is_missing_is_not_observed_not_passed() -> None:
    bare = Target(web_url=WEB, username="admin", password=PROBE_PW, max_burst=100)
    statuses = _statuses(LoginAwareStack(), bare)
    assert statuses["actor_binding"] == "not_observed"
    assert statuses["request_signing"] == "not_observed"
    assert statuses["rate_limiting"] == "passed"


def test_a_missing_service_token_keeps_the_token_checks_but_drops_the_signature_ones() -> (
    None
):
    no_token = Target(
        web_url=WEB,
        username="admin",
        password=PROBE_PW,
        bff_url=BFF,
        backend_url=BACKEND,
        max_burst=100,
    )
    controls = {c["name"]: c for c in run_probe(no_token, LoginAwareStack())}
    checks = [c["check"] for c in controls["request_signing"]["checks"]]
    assert len(checks) == 2
    assert not any("signature" in check for check in checks)


def _capture(tmp_path: Path) -> Path:
    document = build_document(
        run_probe(TARGET, LoginAwareStack()),
        release_id="release-test",
        operator="test-operator",
        topology="bff",
        notes=["a note"],
        captured_at="2026-01-01T00:00:00Z",
    )
    write_evidence(
        document,
        evidence_dir=tmp_path,
        artifact_dir="security-test",
        summary="security-parity-test.json",
    )
    return tmp_path / "security-parity-test.json"


def test_the_signed_envelope_checks_cover_every_signed_context_header() -> None:
    """Three checks per header in the signed slot, plus one positive control.

    Derived from `SIGNED_CONTEXT_HEADERS`, so a header added to the payload later is
    probed without a second edit here — the probe cannot fall behind the contract it is
    supposed to observe.
    """
    controls = {c["name"]: c for c in run_probe(TARGET, LoginAwareStack())}
    names = [c["check"] for c in controls["request_signing"]["checks"]]

    for header in SIGNED_CONTEXT_HEADERS:
        assert any(
            f"signed with {header} and sent with the same value" in name
            for name in names
        )
        assert f"adding {header} after signing is refused" in names
        assert f"rewriting {header} after signing is refused" in names

    assert "a correctly signed request gets past the signature check" in names
    # The query slot, which a unit test can only prove the builder covers.
    assert (
        "a request signed with a query and sent with the same query is accepted"
        in names
    )
    assert "adding a query part after signing is refused" in names
    assert "rewriting a signed query value is refused" in names
    assert "the same query parts in a different order are accepted" in names

    # Token check, missing-signature check, forged-signature check, one control, three
    # rows per signed header, and four for the query.
    assert len(names) == 4 + 1 + 3 * len(SIGNED_CONTEXT_HEADERS) + 4


def test_the_probe_notices_a_backend_that_does_not_sign_the_query() -> None:
    """The `signingquery` control: pre-#304 behaviour must not pass.

    Finding #2 was that `_verify_request_signature` signed `request.url.path` only, so
    filters and scope parameters on a GET could be rewritten on the hop without
    invalidating the signature. The fix is in, and a unit test pins the payload builder.
    Neither of those would notice a backend that stopped comparing the slot, which is
    what `signingquery` models.

    Note which rows carry the evidence: `adding a query part` fails because the tampered
    request is accepted outright. The rewriting row also fails, and deliberately — it is
    only credited when the matching-query request was accepted, so the refusal a pre-fix
    backend produces for the wrong reason is not counted as detection.
    """
    controls = {
        c["name"]: c for c in run_probe(TARGET, LoginAwareStack(signingquery=True))
    }
    signing = controls["request_signing"]

    assert signing["status"] == "failed"
    failing = {c["check"] for c in signing["checks"] if not c["passed"]}
    assert "adding a query part after signing is refused" in failing
    assert "rewriting a signed query value is refused" in failing
    # And the proof it is a real blind spot rather than a stricter backend: a correctly
    # signed query-less request still passes, so nothing but the query row is implicated.
    assert "a correctly signed request gets past the signature check" not in failing


def test_a_reordered_query_is_accepted_so_a_proxy_does_not_look_like_a_tamper() -> None:
    """Sorting encoded pairs is the normalisation; a raw-string compare would fail here.

    If the probe demanded byte-identical query strings it would report a regression on
    any proxy that reorders equivalent parameters, which is a false positive rather than
    a security finding.
    """
    controls = {c["name"]: c for c in run_probe(TARGET, LoginAwareStack())}
    checks = {c["check"]: c for c in controls["request_signing"]["checks"]}
    reordered = checks["the same query parts in a different order are accepted"]
    assert reordered["passed"], reordered["actual"]


def test_the_signing_secret_reaches_the_target_from_its_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`--signing-secret-file` has to reach the checks, not just be parsed.

    A flag that is accepted and then dropped is the failure mode that matters here: the
    probe would quietly fall back to the weaker coverage and still report success. The
    file is passed as a path so the secret never appears in a process list.
    """
    secret_file = tmp_path / "signing-secret"
    secret_file.write_text(SIGNING_SECRET + "\n", encoding="utf-8")
    token_file = tmp_path / "service-token"
    token_file.write_text("tok\n", encoding="utf-8")
    password_file = tmp_path / "password"
    password_file.write_text(PROBE_PW, encoding="utf-8")

    captured: dict[str, Target] = {}

    def _capture_target(target: Target, send: object = None) -> list[dict[str, object]]:
        captured["target"] = target
        return []

    monkeypatch.setattr("scripts.security_parity_probe.run_probe", _capture_target)
    exit_code = main(
        [
            "--web-url",
            WEB,
            "--bff-url",
            BFF,
            "--backend-url",
            BACKEND,
            "--username",
            "admin",
            "--password-file",
            str(password_file),
            "--service-token-file",
            str(token_file),
            "--signing-secret-file",
            str(secret_file),
            "--release-id",
            "release-test",
            "--operator",
            "test-operator",
        ]
    )

    assert exit_code == 0
    target = captured["target"]
    # Trailing whitespace from the file must not end up in the payload.
    assert target.signing_secret == SIGNING_SECRET
    assert target.service_token == "tok"


def test_a_regression_exits_1_and_a_blind_spot_exits_3(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A caller must be able to tell "a control regressed" from "I could not look".

    `request_signing` is `not_observed` whenever no backend address is configured, and
    the backend binds to loopback by default, so that is the ordinary case for a hosted
    runner rather than an exotic one. Collapsing both into exit 1 would make every such
    run red for a reason that is not a defect, and would drain the signal out of the
    case that is one.
    """
    password_file = tmp_path / "password"
    password_file.write_text(PROBE_PW, encoding="utf-8")
    monkeypatch.setattr(
        "scripts.security_parity_probe._read_password", lambda args: PROBE_PW
    )

    blind = Target(web_url=WEB, username="admin", password=PROBE_PW, max_burst=100)
    assert blind.backend_url == "", "the blind spot must come from a missing backend"
    monkeypatch.setattr(
        "scripts.security_parity_probe.run_probe",
        lambda t, send=None: run_probe(t, LoginAwareStack()),  # type: ignore[arg-type]
    )
    assert (
        main(
            [
                "--web-url",
                WEB,
                "--username",
                "admin",
                "--password-file",
                str(password_file),
                "--release-id",
                "r",
                "--operator",
                "o",
            ]
        )
        == 3
    ), "a blind spot must not read as a regression"

    # Same stack, but the tampered context is accepted: a real regression.
    monkeypatch.setattr(
        "scripts.security_parity_probe.run_probe",
        lambda t, send=None: run_probe(
            t,
            LoginAwareStack(signingcontext=True),  # type: ignore[arg-type]
        ),
    )
    assert (
        main(
            [
                "--web-url",
                WEB,
                "--username",
                "admin",
                "--password-file",
                str(password_file),
                "--backend-url",
                BACKEND,
                "--service-token-file",
                str(_write(tmp_path / "tok", "t")),
                "--signing-secret-file",
                str(_write(tmp_path / "sec", SIGNING_SECRET)),
                "--release-id",
                "r",
                "--operator",
                "o",
            ]
        )
        == 1
    ), "a regression must exit 1"


def _write(path: Path, value: str) -> Path:
    path.write_text(value, encoding="utf-8")
    return path


def test_every_target_address_missing_is_a_setup_problem_not_a_verdict(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Exit 2, because nothing was measured: a verdict would be invented."""
    password_file = tmp_path / "password"
    password_file.write_text(PROBE_PW, encoding="utf-8")
    monkeypatch.setattr(
        "scripts.security_parity_probe.run_probe",
        lambda t, send=None: [
            {
                "name": "request_signing",
                "status": "not_observed",
                "observed": [],
                "checks": [],
            }
        ],
    )
    assert (
        main(
            [
                "--web-url",
                WEB,
                "--username",
                "admin",
                "--password-file",
                str(password_file),
                "--release-id",
                "r",
                "--operator",
                "o",
            ]
        )
        == 2
    )


def test_the_probe_notices_a_backend_that_does_not_sign_the_forwarded_context() -> None:
    """The regression the checks exist for.

    A backend that verifies the method, path and body but not the forwarded context
    headers is modelled by `signingcontext`. Against it the probe must report failure
    rather than pass, otherwise it would certify the very gap it was added to observe.

    What each row does there is worth being precise about, because otherwise the
    rewriting row would be read as detection:

    - `adding` fails because the backend accepts the tampered request outright: it
      compared nothing. This is the row that catches the defect directly.
    - `signed with ... and sent with the same value` also fails, because the probe's
      signature covers a context slot a pre-fix backend never expected, so every such
      request is refused.
    - `rewriting` therefore also fails, and deliberately: the probe only counts that row
      as caught when the same-value row was accepted, so a refusal produced by the
      backend not recognising the slot is not mistaken for a successful comparison.
    """
    controls = {
        c["name"]: c for c in run_probe(TARGET, LoginAwareStack(signingcontext=True))
    }
    signing = controls["request_signing"]

    assert signing["status"] == "failed"
    failing = {c["check"] for c in signing["checks"] if not c["passed"]}
    for header in SIGNED_CONTEXT_HEADERS:
        # The real detection: the tampered request was accepted.
        assert f"adding {header} after signing is refused" in failing
        # And the proof that the backend does not accept the slot at all, which is why
        # the rewriting row cannot be credited to a comparison.
        assert (
            f"a request signed with {header} and sent with the same value is accepted"
            in failing
        )
        assert f"rewriting {header} after signing is refused" in failing
    # The positive control still passes on the empty slot, so the failure is about the
    # forwarded headers rather than a backend that refuses everything.
    assert "a correctly signed request is accepted" not in failing
    # A clean stack passes all of it, which is what makes the failure meaningful.
    clean = {c["name"]: c for c in run_probe(TARGET, LoginAwareStack())}
    assert clean["request_signing"]["status"] == "passed"


def test_without_a_signing_secret_the_envelope_checks_are_absent_and_noted() -> None:
    no_secret = Target(
        web_url=WEB,
        username="admin",
        password=PROBE_PW,
        bff_url=BFF,
        backend_url=BACKEND,
        service_token="tok",
        max_burst=100,
    )
    controls = {c["name"]: c for c in run_probe(no_secret, LoginAwareStack())}
    names = [c["check"] for c in controls["request_signing"]["checks"]]

    assert len(names) == 4
    assert not any("signing is refused" in name for name in names)
    # The limit is recorded, not left to be inferred from a missing check.
    note = capture_notes(no_secret, [])
    assert any("No signing secret was given" in line for line in note)


def test_a_passing_capture_satisfies_the_repository_validator(tmp_path: Path) -> None:
    summary = _capture(tmp_path)
    evidence = json.loads(summary.read_text(encoding="utf-8"))
    assert validate_security_parity(evidence, base_dir=tmp_path) == []


def test_a_failing_capture_is_refused_by_the_repository_validator(
    tmp_path: Path,
) -> None:
    document = build_document(
        run_probe(TARGET, LoginAwareStack(ratelimit=True)),
        release_id="release-test",
        operator="test-operator",
        topology="bff",
        notes=[],
        captured_at="2026-01-01T00:00:00Z",
    )
    write_evidence(
        document,
        evidence_dir=tmp_path,
        artifact_dir="security-test",
        summary="security-parity-test.json",
    )
    evidence = json.loads((tmp_path / "security-parity-test.json").read_text("utf-8"))
    errors = validate_security_parity(evidence, base_dir=tmp_path)
    assert "control rate_limiting status must be passed" in errors


def test_the_capture_records_no_credential_cookie_or_body(tmp_path: Path) -> None:
    summary = _capture(tmp_path)
    text = summary.read_text(encoding="utf-8") + "".join(
        path.read_text(encoding="utf-8")
        for path in (tmp_path / "security-test").glob("*.json")
    )
    for secret in ("csrf-value", "sess", "pw", "tok"):
        assert f'"{secret}"' not in text
    assert "csrf-value" not in text
    assert "okr_spa_session=sess" not in text


def test_a_gateway_error_never_counts_as_getting_past_a_gate() -> None:
    from scripts.security_parity_probe import _refuse

    bad_gateway = Response(502, body={"error": "BFF request failed."})
    assert not _refuse("x", bad_gateway, not_code="INVALID_ORIGIN").passed
    assert _refuse("x", Response(422, body={"code": "HTTP_422"}), not_code="A").passed
    assert not _refuse("x", Response(403, body={"code": "A"}), not_code="A").passed


def test_every_artifact_records_the_status_the_probe_observed(tmp_path: Path) -> None:
    document = build_document(
        run_probe(TARGET, LoginAwareStack(ratelimit=True)),
        release_id="release-test",
        operator="test-operator",
        topology="bff",
        notes=[],
        captured_at="2026-01-01T00:00:00Z",
    )
    write_evidence(
        document,
        evidence_dir=tmp_path,
        artifact_dir="security-test",
        summary="security-parity-test.json",
    )
    summary = json.loads((tmp_path / "security-parity-test.json").read_text("utf-8"))
    for control in summary["controls"]:
        artifact = json.loads((tmp_path / control["artifact"]).read_text("utf-8"))
        assert artifact["status"] == control["status"], control["name"]
        assert artifact["control"] == control["name"]
    statuses = {c["name"]: c["status"] for c in summary["controls"]}
    assert statuses["rate_limiting"] == "failed"


def test_the_capture_time_is_when_the_probe_ran_not_a_fixed_date() -> None:
    from datetime import UTC, datetime

    before = datetime.now(UTC).replace(microsecond=0)
    document = build_document(
        [], release_id="r", operator="o", topology="bff", notes=[]
    )
    after = datetime.now(UTC)
    stamped = datetime.fromisoformat(document["captured_at"].replace("Z", "+00:00"))
    assert before <= stamped <= after


def test_the_capture_states_what_the_checks_could_not_observe() -> None:
    from scripts.security_parity_probe import capture_notes

    text = " ".join(capture_notes(TARGET, ["operator note"]))
    assert "operator note" in text
    assert "plain HTTP" in text and "Secure cookie attribute was not observed" in text
    assert "X-OKR-Client-IP" in text
    https = Target(
        web_url="https://web",
        username="a",
        password=PROBE_PW,
        bff_url=BFF,
        backend_url=BACKEND,
        service_token="t",
    )
    assert "plain HTTP" not in " ".join(capture_notes(https, []))
    bare = Target(web_url="https://web", username="a", password=PROBE_PW)
    joined = " ".join(capture_notes(bare, []))
    assert "actor_binding was not observed" in joined
    assert "request_signing was not observed" in joined


def test_written_evidence_uses_lf_line_endings(tmp_path: Path) -> None:
    """The repository is LF. Python writes CRLF on Windows unless told otherwise."""
    summary = _capture(tmp_path)
    for path in [summary, *(tmp_path / "security-test").glob("*.json")]:
        assert b"\r" not in path.read_bytes(), path.name
