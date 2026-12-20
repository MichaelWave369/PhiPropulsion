"""Optional actual scalar output browser smoke; existing Playwright and Chromium."""
from argparse import ArgumentParser
from functools import partial
import http.server
import json
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright,expect


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("chromium",type=Path)
    p.add_argument("artifact",type=Path)
    args=p.parse_args()
    raw=args.artifact.read_bytes()
    data=json.loads(json.loads(raw)["payload"])
    pilot=data["runs"][0]
    h=partial(http.server.SimpleHTTPRequestHandler,directory=Path(__file__).resolve().parent)
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),h) as server:
        t=Thread(target=server.serve_forever,daemon=True);t.start()
        origin=f"http://127.0.0.1:{server.server_port}/"
        try:
            with sync_playwright() as sp:
                browser=sp.chromium.launch(executable_path=str(args.chromium.resolve()),headless=True,
                                           args=["--disable-dev-shm-usage"])
                page=browser.new_page(viewport={"width":390,"height":844},accept_downloads=True)
                outside=[]
                page.on("request",lambda req: outside.append(req.url) if not req.url.startswith((origin,"blob:"+origin)) else None)
                page.goto(origin)
                page.get_by_label("Choose a checksummed preview file").set_input_files(str(args.artifact.resolve()))
                expect(page.get_by_role("status")).to_contain_text("28 recorded runs")
                frames=pilot["field"]["frames"]
                assert json.loads(page.locator("#field-values").text_content())==frames[0]["values"]
                assert not page.get_by_role("button",name="Play recorded frames").is_disabled()
                frame=page.get_by_label("Frame",exact=True)
                frame.focus()
                for _ in range(len(frames)-1): frame.press("ArrowRight")
                assert json.loads(page.locator("#field-values").text_content())==pilot["field"]["values"]
                assert "supplied bins" in page.locator("#spectra-note").inner_text()
                with page.expect_download() as export:
                    page.get_by_role("button",name="Export original envelope").click()
                assert export.value.path().read_bytes()==raw
                page.get_by_label("Recorded run").select_option("1")
                assert "No field" in page.locator("#field-note").inner_text()
                assert "withheld" in page.locator("#comparison-note").inner_text()
                assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
                assert not outside,outside
                browser.close()
        finally:
            server.shutdown();t.join(3)
    print("PASS actual pilot preview, field values, spectrum, byte-exact export, unresolved classification, 390px browser; no off-origin requests.")


if __name__=="__main__":main()
