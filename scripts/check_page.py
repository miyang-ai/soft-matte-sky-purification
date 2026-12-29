"""Exercise the static site locally. Requires Playwright and a Chromium browser."""

from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if not self.path.startswith(("/assets/", "/index.html", "/script.js", "/styles.css")):
            return self.send_error(404)
        super().do_GET()


@contextmanager
def serve():
    handler = partial(Handler, directory=ROOT)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/index.html"
        finally:
            server.shutdown()
            thread.join()


def move_split(page, selector, mobile):
    slider = page.locator(f"{selector} input")
    slider.scroll_into_view_if_needed()
    box = slider.bounding_box()
    left, y = box["x"], box["y"] + box["height"] / 2
    if mobile:
        page.touchscreen.tap(left + box["width"] * .73, y)
    else:
        page.mouse.move(left + box["width"] / 2, y)
        page.mouse.down()
        page.mouse.move(left + box["width"] * .73, y, steps=8)
        page.mouse.up()
    value = int(slider.input_value())
    assert abs(value - 73) < 3, (selector, value)
    slider.press("ArrowLeft")
    expect(slider).to_have_value(str(value - 1))
    assert page.locator(selector).evaluate("el => el.style.getPropertyValue('--split')") == f"{value - 1}%"


def check(browser, url, width):
    mobile = width < 700
    ctx = browser.new_context(viewport={"width": width, "height": 850},
                              is_mobile=mobile, has_touch=mobile, reduced_motion="reduce",
                              permissions=["clipboard-read", "clipboard-write"])
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.on("response", lambda res: errors.append(res.url) if res.status >= 400 else None)
    page.on("requestfailed", lambda req: errors.append(req.url))
    page.goto(url)
    page.locator("summary").click()
    expect(page.locator(".affiliations li")).to_have_count(6)
    page.locator("summary").click()
    move_split(page, "#main-compare", mobile)
    for name in ("park", "city", "lake", "cloud", "bluewall", "fog"):
        page.locator(f'[data-scene="{name}"]').click()
        for view in ("original", "stretch"):
            page.locator(f'[data-level="{view}"]').click()
            page.wait_for_function("!document.getElementById('main-compare').hasAttribute('aria-busy')")
            end = ".jpg" if view == "original" else "_stretch.jpg"
            for side, role in (("left", "src"), ("right", "smsp")):
                image = page.locator("#main-compare ." + side)
                assert image.evaluate("im => im.src").endswith(f"/{name}_{role}{end}")
                image.evaluate("im => im.decode()")
            a, b = page.locator("#main-compare img").evaluate_all(
                "imgs => imgs.map(im => [im.naturalWidth, im.naturalHeight, im.width, im.height])")
            assert a == b and all(a)
            assert page.locator("#open-matte").is_visible() == (name not in ("park", "fog"))
            expect(page.locator("#scene-metrics dd")).to_have_count(3)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    move_split(page, "#rim-compare", mobile)
    for experiment, group, prefix, steps in [
        ("halo", "halo", "canopy", ("input", "hard", "soft", "diff")),
        ("gaps", "gap", "gaps", ("input", "soft", "density", "smsp")),
    ]:
        page.locator(f'[data-study="{experiment}"]').click()
        for step in steps:
            page.locator(f'#{group}-steps [data-view="{step}"]').click()
            image = page.locator("#detail-image")
            expect(image).to_be_visible()
            image.evaluate("im => im.decode()")
            assert image.evaluate("im => im.src").endswith(f"/{prefix}_{step}.jpg")
    page.locator('[data-study="halo"]').click()
    page.locator('[data-view="split"]').click()
    expect(page.locator("#rim-compare")).to_be_visible()
    assert page.locator("table tbody").evaluate_all("b => b.map(t => t.rows.length)") == [4, 5, 10, 5]
    page.locator("#show-cloud").click()
    expect(page.locator("#scene-title")).to_have_text("The clouds disappear")
    expect(page.locator('[data-level="original"]')).to_have_attribute("aria-pressed", "true")
    page.locator("#copy-bib").click()
    expect(page.locator("#copy-bib")).to_have_text("Copied!")
    assert page.evaluate("navigator.clipboard.readText()") == page.locator("#bib-code").inner_text().strip()
    assert not errors, errors
    print(f"{width}px: 12 scene views, both sliders, 8 detail views, tables, clipboard and console passed")
    ctx.close()


if __name__ == "__main__":
    with serve() as local_url, sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("SMSP_BROWSER_PATH"))
        for viewport in (1440, 390, 320, 768):
            check(browser, local_url, viewport)
        browser.close()
