"""Checks that Snow Day works, printing one line per check. Exit code 0 means every check passed.

    python tools/see_it_run.py

Needs Python 3.10+ with the packages in requirements-dev.txt. Needs no Snowflake account and no
network: Snowpark runs in local testing mode and the app runs on this computer.
Not checked here: the page in a real browser (stlite downloads Python from jsDelivr), and anything
in sql/ (needs a Snowflake account).
"""
import filecmp
import functools
import http.server
import json
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONWARNINGS="ignore")
results = []


def check(name):
    def wrap(fn):
        def run():
            try:
                detail = fn()
                results.append(True)
                print(f"PASS  {name}: {detail}", flush=True)
            except Exception as e:  # noqa: BLE001 - every failure is reported the same way
                results.append(False)
                print(f"FAIL  {name}: {e}", flush=True)
        return run
    return wrap


def sh(*cmd, timeout=900):
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout, env=ENV)
    if p.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} exited {p.returncode}\n{p.stdout[-2000:]}\n{p.stderr[-2000:]}")
    return p.stdout


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@check("tests (pytest: Snowpark transforms vs pandas, the app via AppTest, page and SQL checks)")
def tests():
    out = sh(sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider")
    return out.strip().splitlines()[-1]


@check("a fresh Snowpark run (local testing mode) gives exactly the tables the page ships")
def fresh_run():
    with tempfile.TemporaryDirectory() as tmp:
        sh(sys.executable, "-m", "snowday.pipeline", "--out", tmp)
        names = sorted(p.name for p in SITE.joinpath("data").glob("*") if p.name != "run.json")
        fresh = sorted(p.name for p in pathlib.Path(tmp).glob("*") if p.name != "run.json")
        if names != fresh:
            raise RuntimeError(f"file lists differ: {names} vs {fresh}")
        _, mismatch, errors = filecmp.cmpfiles(SITE / "data", tmp, names, shallow=False)
        if mismatch or errors:
            raise RuntimeError(f"different: {mismatch} {errors}")
        s = json.loads((SITE / "data/summary.json").read_text(encoding="utf-8"))
        return (f"{len(names)} files identical; {s['rows_loaded']} days loaded; snow days "
                f"New York {s['snow_days']['New York']}, Seattle {s['snow_days']['Seattle']}")


@check("`streamlit run` starts the app and its health check answers ok")
def streamlit_server():
    port = free_port()
    exe = shutil.which("streamlit") or None
    cmd = [exe] if exe else [sys.executable, "-m", "streamlit"]
    proc = subprocess.Popen(cmd + ["run", str(SITE / "streamlit_app.py"), "--server.headless", "true",
                                   "--server.port", str(port), "--browser.gatherUsageStats", "false"],
                            cwd=ROOT, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        deadline = time.time() + 60
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/_stcore/health", timeout=2) as r:
                    body = r.read().decode()
                    if body.strip() == "ok":
                        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as page:
                            html = page.read().decode("utf-8", "replace")
                        if "<div id=\"root\"" not in html and "id=\"root\"" not in html:
                            raise RuntimeError("app page has no root element")
                        return f"health 'ok' on port {port}; app page served"
            except OSError:
                time.sleep(0.5)
        raise RuntimeError("no answer from the Streamlit server within 60 s")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


@check("site/ works as a static folder: every file the page mounts returns HTTP 200")
def static_site():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    handler = functools.partial(Quiet, directory=str(SITE))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{srv.server_address[1]}/"
        paths = ["", "streamlit_app.py"] + [f"data/{p.name}" for p in sorted((SITE / "data").glob("*"))]
        for p in paths:
            with urllib.request.urlopen(base + p, timeout=5) as r:
                r.read()
                if r.status != 200:
                    raise RuntimeError(f"{p}: HTTP {r.status}")
        return f"{len(paths)} of {len(paths)} files return 200"
    finally:
        srv.shutdown()


@check("README numbers match a fresh measurement (tools/prove.py)")
def prove():
    out = sh(sys.executable, str(ROOT / "tools" / "prove.py"), "--check")
    return out.strip().splitlines()[-1]


if __name__ == "__main__":
    for fn in [tests, fresh_run, streamlit_server, static_site, prove]:
        fn()
    print(f"{sum(results)} of {len(results)} checks passed")
    print("Not run here: the page in a real browser; sql/ against Snowflake (needs an account).")
    sys.exit(0 if all(results) else 1)
