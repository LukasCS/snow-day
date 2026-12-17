"""Checks the static page: every file it mounts exists, and the stlite version is pinned."""
import re

from .conftest import ROOT

SITE = ROOT / "site"


def page():
    return (SITE / "index.html").read_text(encoding="utf-8")


def test_stlite_is_pinned():
    versions = set(re.findall(r"@stlite/browser@([0-9.]+)/", page()))
    assert versions == {"1.14.0"}


def test_every_mounted_file_exists():
    html = page()
    names = re.findall(r'"([a-z_]+\.(?:csv|json))"', html)
    assert len(names) == 8
    for n in names:
        assert (SITE / "data" / n).is_file(), n
    assert (SITE / "streamlit_app.py").is_file()


def test_app_reads_only_mounted_files():
    app = (SITE / "streamlit_app.py").read_text(encoding="utf-8")
    html = page()
    for name in re.findall(r'"([a-z_]+)"', app.split("def load")[1].split("summary =")[0]):
        if name in ("name",):
            continue
        assert f'"{name}.csv"' in html, name


def test_no_server_needed():
    html = page()
    assert "fetch(" not in html and "localhost" not in html
