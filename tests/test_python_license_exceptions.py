"""The Python license gate accepts known permissive labels and stays fail-closed."""

from __future__ import annotations

import pytest

from scripts import verify_dependency_licenses as licenses

# The shape pip-licenses 6.x reports for pip-api: the metadata "License" field
# carries the whole Apache-2.0 body instead of an identifier.
APACHE_LICENSE_BODY = "\n".join(
    [
        "Apache License",
        "Version 2.0, January 2004",
        "http://www.apache.org/licenses/",
        "",
        "TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION",
        *("1. Definitions." for _ in range(12)),
    ]
)


def test_psycopg_packages_are_accepted_under_lgpl_3_only():
    assert licenses._python_license_accepted("psycopg", "LGPL-3.0-only")
    assert licenses._python_license_accepted("psycopg-binary", "LGPL-3.0-only")
    assert licenses._python_license_accepted("Psycopg", "LGPL-3.0-only")


def test_another_package_under_the_same_license_still_fails():
    assert not licenses._python_license_accepted("some-other-lib", "LGPL-3.0-only")


def test_psycopg_under_a_different_license_still_fails():
    assert not licenses._python_license_accepted("psycopg", "GPL-3.0-only")
    assert not licenses._python_license_accepted("psycopg", "unknown")


def test_previously_allowed_licenses_are_unaffected():
    assert licenses._python_license_accepted("anything", "MIT")
    assert licenses._python_license_accepted(
        "psycopg2-binary", "GNU Library or Lesser General Public License (LGPL)"
    )


@pytest.mark.parametrize(
    ("package", "license_name"),
    [
        # Exact values pip-licenses 6.0.0 reported for this repository.
        ("certifi", "MPL-2.0; Mozilla Public License 2.0 (MPL 2.0)"),
        ("defusedxml", "PSFL; Python Software Foundation License"),
        ("distro", "Apache Software License; Apache License, Version 2.0"),
        ("google-auth", "Apache Software License; Apache 2.0"),
        ("pyasn1_modules", "BSD; BSD License"),
        ("sniffio", "MIT License; Apache Software License; MIT OR Apache-2.0"),
        ("bcrypt", "Apache-2.0; Apache Software License"),
    ],
)
def test_reporter_upgrade_does_not_change_the_verdict(package, license_name):
    assert licenses._python_license_accepted(package, license_name)


def test_every_descriptor_must_be_allowed_not_just_one():
    assert not licenses._python_license_accepted("anything", "MIT; BSD-4-Clause")
    assert not licenses._python_license_accepted(
        "anything", "GPL-3.0-only; GNU General Public License v3 (GPLv3)"
    )


def test_nested_expressions_are_evaluated_recursively():
    assert licenses._is_allowed_license_expr("(MIT OR CC0-1.0)")
    assert licenses._is_allowed_license_expr("MIT OR (Apache-2.0 AND BSD-3-Clause)")
    assert not licenses._is_allowed_license_expr("MIT OR GPL-3.0-only")


def test_embedded_license_bodies_are_never_read_as_identifiers():
    assert licenses._has_license_text(APACHE_LICENSE_BODY)
    assert not licenses._has_license_text("MIT")
    assert not licenses._python_license_accepted("pip-api", APACHE_LICENSE_BODY)


def _stub_reporter(monkeypatch, mixed_rows, classifier_rows):
    calls = []

    def fake_rows(source):
        calls.append(source)
        rows = mixed_rows if source == "mixed" else classifier_rows
        return [{"Name": name, "License": value} for name, value in rows]

    monkeypatch.setattr(licenses, "_pip_licenses_rows", fake_rows)
    monkeypatch.setattr(licenses.shutil, "which", lambda _name: "/usr/bin/pip-licenses")
    return calls


def test_embedded_license_bodies_fall_back_to_the_classifier(monkeypatch):
    calls = _stub_reporter(
        monkeypatch,
        mixed_rows=[("pip-api", APACHE_LICENSE_BODY), ("certifi", "MPL-2.0")],
        classifier_rows=[("pip-api", "Apache Software License")],
    )

    assert licenses._run_pip_licenses() == []
    assert calls == ["mixed", "classifier"]


def test_classifier_fallback_still_rejects_a_non_permissive_label(monkeypatch):
    _stub_reporter(
        monkeypatch,
        mixed_rows=[("copyleft-lib", APACHE_LICENSE_BODY)],
        classifier_rows=[("copyleft-lib", "GNU General Public License v3 (GPLv3)")],
    )

    findings = licenses._run_pip_licenses()

    assert [finding.package for finding in findings] == ["copyleft-lib"]
    assert "classifier" in findings[0].detail


def test_a_plain_scan_never_queries_the_classifier_source(monkeypatch):
    calls = _stub_reporter(
        monkeypatch, mixed_rows=[("certifi", "MPL-2.0")], classifier_rows=[]
    )

    assert licenses._run_pip_licenses() == []
    assert calls == ["mixed"]
