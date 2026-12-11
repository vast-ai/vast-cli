"""
scripts/data/api_scopes.json lives in a PUBLIC repo, so it may hold only
public routes. These tests run on every PR that touches scripts/ (the
`sdk` paths filter in vast-sdk-testing.yml), so a snapshot regenerated with a
private route in it fails CI before it can merge, not just when the docs
generator happens to run.

The example routes below are invented. Never paste a real private route into
this file: it is public too.
"""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"


def _load_generator():
    spec = importlib.util.spec_from_file_location(
        "generate_cli_sdk_docs", SCRIPTS_DIR / "generate_cli_sdk_docs.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


gen = _load_generator()


def test_committed_snapshot_has_only_public_routes():
    raw = json.loads(gen.SCOPE_DATA_PATH.read_text())

    assert gen.snapshot_violations(raw["endpoints"]) == 0
    gen.ScopeIndex.load()  # the loader enforces the same rule


@pytest.mark.parametrize("url, methods", [
    ("/api/v0/widgets/", {"GET": "admin_read_new"}),          # internal scope
    ("/api/v0/widgets/", {"GET": "user_read", "PUT": "lower_admin"}),  # one method internal
    ("/api/v0/widgets/", {"POST": "some_scope_added_next_month"}),     # unclassified scope
    ("/api/v0/admin/widgets/", {"GET": "misc"}),               # admin path, public scope
    ("/api/ab12cd/widgets/", {"GET": "misc"}),                 # hex obfuscated prefix
    ("/api/qz7xkw/widgets/", {"GET": "misc"}),                 # non-hex obfuscated prefix
])
def test_non_public_routes_are_rejected(url, methods):
    assert gen.snapshot_violations({url: methods}) == 1


@pytest.mark.parametrize("url", [
    "/api/v0/instances/",
    "/api/v1/instances/",
    "/api/daemon/status/",       # 6 letters, no digit: a real name, not a prefix
    "/api/controller/disks/",
])
def test_public_routes_are_accepted(url):
    assert gen.snapshot_violations({url: {"GET": "instance_read"}}) == 0


def test_loader_error_does_not_name_the_route(tmp_path):
    """CI logs on a public repo are public; the error must give a count only."""
    secret = "/api/qz7xkw/widgets/"
    snap = tmp_path / "api_scopes.json"
    snap.write_text(json.dumps({
        "_meta": {"internal_scopes": []},
        "endpoints": {secret: {"GET": "misc"}},
    }))

    with pytest.raises(ValueError) as err:
        gen.ScopeIndex.load(snap)

    assert "qz7xkw" not in str(err.value)
    assert "1 route" in str(err.value)
