"""Takes real browser screenshots of the stlite page (1280x800) into shots/.

For a computer with a browser and internet access (stlite loads from jsDelivr):

    python -m pip install playwright
    python -m playwright install chromium
    python tools/take_shots.py

Not run on the build machine (it had no browser). It serves site/ on a local port, waits for the
app to finish loading in the tab, and saves one picture per step.
"""
import functools
import http.server
import pathlib
import threading

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
OUT = ROOT / "shots"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(SITE)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.goto(url)
        page.get_by_text("Snow days per winter").wait_for(timeout=180_000)  # Python starts in the tab
        page.wait_for_timeout(3000)
        page.screenshot(path=str(OUT / "browser-1-top.png"))
        page.get_by_text("Will it snow?").scroll_into_view_if_needed()
        page.wait_for_timeout(1000)
        page.screenshot(path=str(OUT / "browser-2-will-it-snow.png"))
        page.get_by_text("Longest runs of frost days").scroll_into_view_if_needed()
        page.wait_for_timeout(1000)
        page.screenshot(path=str(OUT / "browser-3-frost-runs.png"))
        browser.close()
    srv.shutdown()
    print("saved", sorted(p.name for p in OUT.glob("browser-*.png")))


if __name__ == "__main__":
    main()
