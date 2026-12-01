"""Zoodle widened privacy test (disposable trees only). The out dir is the fictional path /tmp/FICTIONAL_PRIVATE_DIRECTORY_MARKER.
Each (page, needle) is its own pass/fail: neither the marker nor the full out-dir path may appear in the response body."""
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from optpipe.cli import main as cli_main
from optpipe.dashboard import create_app

MARKER = "FICTIONAL_PRIVATE_DIRECTORY_MARKER"
OUT = Path("/tmp") / MARKER
DATE = "2026-10-13"

PAGES = {
    "today": (f"/s/{DATE}/today", 200),
    "tickets": (f"/s/{DATE}/tickets", 200),
    "timeline": (f"/s/{DATE}/timeline", 200),
    "history": ("/history", 200),
    "missing_session_404": ("/s/2026-10-14/today", 404),
}


@pytest.fixture(scope="class")
def populated():
    assert not OUT.exists(), "refusing to reuse a pre-existing path"
    try:
        assert cli_main(["run", "--out", str(OUT)]) == 0
        assert cli_main(["run", "--out", str(OUT), "--append", "--as-of", "2026-10-13T09:40:00-04:00"]) == 0
        yield TestClient(create_app(OUT))
    finally:
        shutil.rmtree(OUT, ignore_errors=True)


@pytest.fixture(scope="class")
def empty_dir():
    assert not OUT.exists(), "refusing to reuse a pre-existing path"
    OUT.mkdir()
    try:
        yield TestClient(create_app(OUT))
    finally:
        shutil.rmtree(OUT, ignore_errors=True)


def _needles():
    return [("marker", MARKER), ("fullpath", str(OUT)), ("resolved_fullpath", str(OUT.resolve()))]


def test_control_out_dir_is_the_fictional_path():
    assert str(OUT) == "/tmp/FICTIONAL_PRIVATE_DIRECTORY_MARKER"


class TestPopulated:
    @pytest.mark.parametrize("kind,needle", _needles(), ids=[k for k, _ in _needles()])
    @pytest.mark.parametrize("page", list(PAGES))
    def test_page_does_not_expose_out_dir(self, populated, page, kind, needle):
        url, status = PAGES[page]
        r = populated.get(url)
        assert r.status_code == status, (page, r.status_code)       # the page really rendered (not a different error)
        if status == 200:
            assert "PAPER ONLY" in r.text                          # sanity: real dashboard page
        else:
            assert "no session-" in r.text                         # sanity: the real missing-session 404 detail
        assert needle not in r.text, f"{page}: {kind} present in response"


class TestEmpty:
    @pytest.mark.parametrize("kind,needle", _needles(), ids=[k for k, _ in _needles()])
    def test_empty_root_does_not_expose_out_dir(self, empty_dir, kind, needle):
        r = empty_dir.get("/")
        assert r.status_code == 200 and "No sessions yet" in r.text
        assert needle not in r.text, f"empty_root: {kind} present in response"
