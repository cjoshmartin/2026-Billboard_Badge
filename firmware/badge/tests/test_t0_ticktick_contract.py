"""T0: C-3's ticktick shape (D-45) and the TickTick fixtures recorded by the spike."""

import glob
import json
import os

from cal import contracts

FIX = os.path.join(os.path.dirname(__file__), "fixtures", "ticktick")


def _secrets(tt):
    return {"v": 1, "wifi": [], "ap_password": None, "ticktick": tt}


def test_ticktick_empty_means_not_connected():
    assert contracts.secrets_errors(_secrets({})) == []
    assert not contracts.ticktick_connected({})
    assert not contracts.ticktick_connected({"access_token": ""})


def test_ticktick_full_shape_is_valid():
    tt = {"access_token": "0b9e2f3c-1111-2222-3333-444455556666", "scope": "tasks:read",
          "obtained_at": 1797155000, "expires_at": 1812707000}
    assert contracts.secrets_errors(_secrets(tt)) == []
    assert contracts.ticktick_connected(tt)


def test_ticktick_rejects_bad_types_without_echoing_values():
    secret = "do-not-print-me"
    errs = contracts.secrets_errors(_secrets({"access_token": 12345, "scope": secret,
                                              "expires_at": secret}))
    assert any("access_token" in e for e in errs)
    assert any("expires_at" in e for e in errs)
    assert not any(secret in e for e in errs)


def test_ticktick_must_be_object():
    assert contracts.secrets_errors(_secrets([])) == ["secrets.json: ticktick must be an object"]


def test_expected_fixture_is_valid_c1():
    with open(os.path.join(FIX, "expected.json")) as f:
        doc = json.load(f)
    contracts.validate_tasks(doc)
    assert doc["tasks"] == contracts.sort_tasks(doc["tasks"])


def test_method_fixtures_hold_only_spike_tasks():
    for path in glob.glob(os.path.join(FIX, "*.json")):
        if path.endswith("expected.json"):
            continue
        with open(path) as f:
            doc = json.load(f)
        for req in doc["requests"]:
            resp = req["response"]
            tasks = resp.get("tasks", []) if isinstance(resp, dict) else resp or []
            for t in tasks:
                if "title" in t and "projectId" in t:
                    assert t["title"][:1] == "S" and t["title"][1:3].isdigit(), path
