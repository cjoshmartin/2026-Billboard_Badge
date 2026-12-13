"""T1 cal/ticktick.py: T0's call sequence against a fake API, errors (AuthError /
FetchError), retries, the token in C-3, never logging the token, and the hook
main.py uses."""

import json
import os

import pytest

from cal import config, contracts as C, log, tasks, ticktick, tz

FX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "ticktick")
TODAY = (2026, 12, 13, 12, 0, 6)
NOW = 1797155465  # T0's fetched_at, 2026-12-13 09:51 UTC
MATAMOROS = tz.posix_for("America/Matamoros")
TOKEN = "0a1b2c3d-4e5f-6a7b-8c9d-0e1f2a3b4c5d"


def load(name):
    with open(os.path.join(FX, name + ".json")) as f:
        return json.load(f)


PROJECTS = load("project-data")["requests"][0]["response"]
FILTER_ALL = load("filter-all")["requests"][0]["response"]
EXPECTED = load("expected")["tasks"]


@pytest.fixture(autouse=True)
def logs(monkeypatch, tmp_path):
    lines = []
    monkeypatch.setattr(log, "echo", False)
    monkeypatch.setattr(log, "_buf", lines)
    monkeypatch.setattr(log, "flush", lambda: None)
    monkeypatch.setattr(log, "_secrets_loaded", True)
    monkeypatch.setattr(log, "_secrets", [])
    return lines


class Api:
    """A fake api.ticktick.com: path -> list of (status, body) replies, used in turn."""

    def __init__(self, routes):
        self.routes = {k: list(v) for k, v in routes.items()}
        self.calls = []

    def __call__(self, method, path, token, body):
        self.calls.append((method, path, token, json.loads(body) if body else None))
        replies = self.routes[path]
        r = replies.pop(0) if len(replies) > 1 else replies[0]
        if isinstance(r, Exception):
            raise r
        st, doc = r
        return st, doc if isinstance(doc, bytes) else json.dumps(doc).encode()


def ok_api():
    return Api({"/open/v1/project": [(200, PROJECTS)], "/open/v1/task/filter": [(200, FILTER_ALL)]})


def sec(**tt):
    t = {"access_token": TOKEN, "scope": "tasks:read", "obtained_at": NOW - 86400, "expires_at": NOW + 170 * 86400}
    t.update(tt)
    return {"v": 1, "wifi": [], "ap_password": None, "ticktick": t}


def fetch(api, s=None, sleeps=None):
    return ticktick.fetch(TODAY, http=api, sleep=(sleeps.append if sleeps is not None else lambda s: None),
                          sec=s or sec(), epoch=NOW, badge_rule=MATAMOROS)


def test_fetch_follows_t0s_call_sequence_and_gives_expected(logs):
    api = ok_api()
    out = fetch(api)
    assert out == EXPECTED
    assert [(m, p) for m, p, _, _ in api.calls] == [("GET", "/open/v1/project"), ("POST", "/open/v1/task/filter")]
    assert api.calls[1][3] == {"status": [0]} and all(c[2] == TOKEN for c in api.calls)
    assert ticktick.last["calls"] == 2 and ticktick.last["shown"] == len(EXPECTED) and ticktick.last["how"] == "filter"
    C.validate_tasks({"v": 1, "fetched_at": NOW, "tasks": out})
    assert not any(TOKEN in line for line in logs)


def test_200_tasks_falls_back_to_each_list_and_the_inbox():
    many = [dict(FILTER_ALL[0], id="x%03d" % i) for i in range(200)]
    data = load("project-data")["requests"]
    api = Api({"/open/v1/project": [(200, PROJECTS)], "/open/v1/task/filter": [(200, many)],
               data[1]["path"]: [(200, data[1]["response"])], "/open/v1/project/inbox/data": [(200, data[2]["response"])]})
    assert fetch(api) == EXPECTED
    assert [p for _, p, _, _ in api.calls][2:] == [data[1]["path"], "/open/v1/project/inbox/data"]
    assert ticktick.last["how"] == "lists"


def test_fallback_refuses_a_list_without_tasks():
    many = [dict(FILTER_ALL[0], id="x%03d" % i) for i in range(200)]
    api = Api({"/open/v1/project": [(200, PROJECTS)], "/open/v1/task/filter": [(200, many)],
               "/open/v1/project/%s/data" % PROJECTS[0]["id"]: [(200, {})]})
    with pytest.raises(C.FetchError):
        fetch(api)


@pytest.mark.parametrize("status", [401, 403])
def test_refused_token_is_auth_error_and_the_body_is_never_logged(status, logs):
    body = ('{"error":"invalid_token","error_description":"Invalid access token: %s"}' % TOKEN).encode()
    api = Api({"/open/v1/project": [(status, body)]})
    with pytest.raises(C.AuthError) as e:
        fetch(api)
    assert TOKEN not in str(e.value) and "invalid_token" not in str(e.value)
    assert len(api.calls) == 1  # not retried
    joined = "\n".join(logs)
    assert TOKEN not in joined and "Invalid access token" not in joined


def test_no_token_is_auth_error_without_a_call():
    api = ok_api()
    for s in ({"v": 1, "wifi": [], "ticktick": {}}, {"v": 1, "wifi": []}, sec(access_token="")):
        with pytest.raises(C.AuthError):
            fetch(api, s)
    assert api.calls == []


def test_token_near_expiry_asks_for_a_new_sign_in_a_week_early():
    api = ok_api()
    with pytest.raises(C.AuthError):
        fetch(api, sec(expires_at=NOW + 6 * 86400))
    with pytest.raises(C.AuthError):
        fetch(api, sec(expires_at=NOW - 1))
    assert api.calls == []
    assert fetch(api, sec(expires_at=NOW + 8 * 86400)) == EXPECTED
    assert fetch(api, sec(expires_at=None, obtained_at=None)) == EXPECTED  # unknown expiry: just try


def test_server_error_is_retried_with_backoff():
    api = Api({"/open/v1/project": [(503, b"busy"), (200, PROJECTS)], "/open/v1/task/filter": [(200, FILTER_ALL)]})
    sleeps = []
    assert fetch(api, sleeps=sleeps) == EXPECTED
    assert sleeps == [ticktick.BACKOFF_S[0]] and ticktick.last["retries"] == 1


def test_dns_failure_is_fetch_error_after_the_retries():
    api = Api({"/open/v1/project": [OSError(-202)]})
    sleeps = []
    with pytest.raises(C.FetchError):
        fetch(api, sleeps=sleeps)
    assert len(api.calls) == ticktick.TRIES and sleeps == list(ticktick.BACKOFF_S[:ticktick.TRIES - 1])


@pytest.mark.parametrize("reply", [(404, b"{}"), (400, b'{"errorCode":"invalid_request"}'), (200, b"<html>"),
                                   (200, b'{"not": "a list"}')])
def test_other_failures_are_fetch_errors_without_retry(reply):
    api = Api({"/open/v1/project": [(200, PROJECTS)], "/open/v1/task/filter": [reply]})
    with pytest.raises(C.FetchError):
        fetch(api)
    assert len(api.calls) == 2


def test_parse_response():
    st, h, b = ticktick.parse_response(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nX: y\r\n\r\n[]extra")
    assert (st, b, h["x"]) == (200, b"[]", "y")
    st, _, b = ticktick.parse_response(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n2\r\n[1\r\n1\r\n]\r\n0\r\n\r\n")
    assert b == b"[1]"
    for bad in (b"HTTP/1.1 200 OK\r\nContent-Length: 10\r\n\r\n[]", b"garbage", b"SSH-2.0\r\n\r\n"):
        with pytest.raises(C.FetchError):
            ticktick.parse_response(bad)


def test_cert_errors_are_recognised():
    assert ticktick._is_cert_error(ValueError("The certificate is not correctly signed by the trusted CA"))
    assert ticktick._is_cert_error(Exception("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed"))
    assert not ticktick._is_cert_error(OSError(110))


def test_pinned_roots_are_in_the_firmware():
    import hashlib

    cas = ticktick._load_cas()
    assert hashlib.sha256(cas[0]).hexdigest().upper() == \
        "E793C9B02FD8AA13E21C31228ACCB08119643B749C898964B1746D46C3D4CBD2"  # USERTrust RSA (T0)
    assert len(cas) == 2


# ---------------------------------------------------------------- the token in C-3


@pytest.mark.parametrize("pasted,want", [
    (TOKEN, TOKEN), ("  %s \n" % TOKEN, TOKEN), ('"%s"' % TOKEN, TOKEN), ("Bearer " + TOKEN, TOKEN),
    ("short", None), ("has space inside the token value", None), ("", None), (None, None), ("x" * 300, None),
])
def test_clean_token(pasted, want):
    assert ticktick.clean_token(pasted) == want


def test_save_token_writes_c3(tmp_path, logs):
    p = str(tmp_path / "secrets.json")
    config.save_secrets({"v": 1, "wifi": [{"ssid": "Home", "psk": "pw123456"}], "ap_password": "12345678",
                         "ticktick": {}}, p)
    info = ticktick.save_token(" " + TOKEN, obtained_at=NOW, path=p)
    s = config.load_secrets(p)
    assert s["ticktick"] == {"access_token": TOKEN, "scope": "tasks:read", "obtained_at": NOW,
                             "expires_at": NOW + ticktick.TOKEN_LIFETIME_S}
    assert s["wifi"][0]["ssid"] == "Home"  # the rest is kept
    assert ticktick.connected(s) and TOKEN not in json.dumps(info)
    assert not C.secrets_errors(s)
    assert not any(TOKEN in line for line in logs)
    ticktick.save_token(TOKEN, path=p)  # no clock: no dates
    assert config.load_secrets(p)["ticktick"]["expires_at"] is None
    with pytest.raises(ValueError):
        ticktick.save_token("nope", path=p)


def test_connect_urls_and_the_main_hook(monkeypatch):
    url, alt = ticktick.connect_urls()
    assert url == "http://192.168.4.1/ticktick" and alt is None
    import main

    assert main.source(config.default_config()) is ticktick  # T1: TickTick by default
    from cal import source_demo

    assert main.source(dict(config.default_config(), task_source="demo")) is source_demo
    monkeypatch.setattr(ticktick, "connected", lambda: False)
    with pytest.raises(C.AuthError):
        main.fetch_tasks(ticktick, config.default_config(), {}, TODAY)


def test_a_certificate_that_does_not_verify_is_not_retried():
    api = Api({"/open/v1/project": [ticktick.TlsError("TLS: the certificate didn't verify")]})
    with pytest.raises(C.FetchError):
        fetch(api)
    assert len(api.calls) == 1
