"""The local app: only reachable with its secret link, runs a scan, saves feedback locally, and never echoes
a password."""
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request

import pytest

from privacyhawk import app, cli, demo


@pytest.fixture
def running(tmp_path, monkeypatch):
    monkeypatch.setenv("PRIVACYHAWK_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("PRIVACYHAWK_LICENCE", raising=False)
    httpd, state, url = app.serve(tmp_path / "reports")
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield httpd, state, url, tmp_path
    httpd.shutdown()


def _req(url, body=None, token=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **({"X-Token": token} if token else {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, r.read().decode()


def test_needs_the_secret_link(running):
    httpd, state, url, _ = running
    base = url.split("/?")[0]
    with pytest.raises(urllib.error.HTTPError) as e:
        _req(base + "/")
    assert e.value.code == 403
    with pytest.raises(urllib.error.HTTPError):
        _req(base + "/api/scan", {"targets": []}, token="wrong")
    code, html = _req(url)
    assert code == 200 and "Where is your personal data?" in html


def test_scan_through_the_app(running):
    httpd, state, url, tmp = running
    base = url.split("/?")[0]
    d = demo.make(tmp / "data")
    _, body = _req(base + "/api/test", {"targets": [str(d), "postgresql://bob:Secret123@127.0.0.1:1/x"]}, state.token)
    res = json.loads(body)["results"]
    assert res[0]["ok"] and not res[1]["ok"] and "Secret123" not in body and "bob" not in body
    _, body = _req(base + "/api/scan", {"targets": [str(d)], "region": "local"}, state.token)
    job = json.loads(body)["job"]
    for _ in range(100):
        _, s = _req(f"{base}/api/status?job={job}", token=state.token)
        s = json.loads(s)
        if s.get("done"):
            break
        time.sleep(0.2)
    assert s["done"] and not s.get("error") and s["summary"]["columns_with_personal_data"] > 5
    code, html = _req(f"{base}/reports/{s['report']}/report.html?t={state.token}")
    assert code == 200 and "Where your personal data lives" in html
    with pytest.raises(urllib.error.HTTPError):
        _req(f"{base}/reports/../../etc/passwd?t={state.token}")
    f = s["findings"][0]
    _req(base + "/api/feedback", {"kind": f["kind"], "label": f["label"], "examples": f["examples"],
                                  "verdict": "wrong", "note": "this is an order id"}, state.token)
    saved = app.feedback_path().read_text()
    assert '"verdict": "wrong"' in saved and "order id" in saved
    assert cli.main(["feedback", "export", "--out", str(tmp / "fb.json")]) == 0
    assert json.loads((tmp / "fb.json").read_text())["feedback"][0]["verdict"] == "wrong"
