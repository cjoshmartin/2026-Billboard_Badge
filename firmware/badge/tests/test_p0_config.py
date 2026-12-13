"""cal/config.py: C-2, C-3 and dev flags with defaults."""

import json

from cal import config
from cal import contracts as C


def test_missing_files_give_defaults(data_dir):
    assert config.load_config(str(data_dir / "config.json")) == config.default_config()
    sec = config.load_secrets(str(data_dir / "secrets.json"))
    assert sec == C.SECRETS_DEFAULTS and not config.has_wifi(sec)
    assert config.load_dev(str(data_dir / "dev.json")) == {"stay_awake": False}


def test_config_roundtrip(data_dir):
    p = str(data_dir / "config.json")
    cfg = config.default_config()
    cfg["tz_name"], cfg["tz_posix"] = "Europe/Berlin", "CET-1CEST,M3.5.0,M10.5.0/3"
    config.save_config(cfg, p)
    assert config.load_config(p) == cfg
    assert not (data_dir / "config.json.tmp").exists()


def test_default_task_source_is_ticktick():
    # T1 switched the default (C-2: "demo" until T1); the demo source stays for tests
    assert config.default_config()["task_source"] == "ticktick"
    assert dict(config.default_config(), task_source="demo") == C.CONFIG_DEFAULTS


def test_bad_field_falls_back_to_default(data_dir):
    p = data_dir / "config.json"
    p.write_text(json.dumps({"v": 1, "week_start": 9, "clock_24h": True, "extra": 1}))
    cfg = config.load_config(str(p))
    assert cfg["week_start"] == 0  # bad value -> default
    assert cfg["clock_24h"] is True  # good value kept
    assert cfg["extra"] == 1  # unknown keys are kept (I1/T1 may add)


def test_broken_json_gives_defaults(data_dir):
    p = data_dir / "config.json"
    p.write_text("{not json")
    assert config.load_config(str(p)) == config.default_config()
    s = data_dir / "secrets.json"
    s.write_text('{"v": 1, "wifi": "oops"}')
    assert config.load_secrets(str(s)) == C.SECRETS_DEFAULTS


def test_save_config_refuses_invalid(data_dir):
    import pytest

    cfg = config.default_config()
    cfg["task_source"] = "nope"
    with pytest.raises(C.ContractError):
        config.save_config(cfg, str(data_dir / "c.json"))


def test_secrets_roundtrip_and_ap_password(data_dir):
    p = str(data_dir / "secrets.json")
    pw = config.ensure_ap_password(p)
    assert len(pw) == 8 and pw.isdigit()
    assert config.ensure_ap_password(p) == pw  # stable once made
    sec = config.load_secrets(p)
    sec["wifi"] = [{"ssid": "Home", "psk": "correct horse"}]
    config.save_secrets(sec, p)
    again = config.load_secrets(p)
    assert config.has_wifi(again) and again["ap_password"] == pw


def test_secret_values_skip_ssids(fixture):
    vals = config.secret_values(fixture("secrets_example"))
    assert "example-psk-not-real" in vals and "48213907" in vals
    assert "ExampleNet" not in vals


def test_dev_flags(data_dir):
    p = str(data_dir / "dev.json")
    config.save_dev({"stay_awake": True}, p)
    assert config.load_dev(p)["stay_awake"] is True
