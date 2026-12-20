"""Optional renderer check with explicit MOCK records and a trusted installed Chromium."""
import argparse
import functools
import hashlib
import http.server
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect,sync_playwright


def envelope(data):
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":"))
    return json.dumps({"encoding":"utf-8","payload":payload,
                       "sha256":hashlib.sha256(payload.encode()).hexdigest()},ensure_ascii=False).encode()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("chromium",type=Path)
    executable=parser.parse_args().chromium.resolve(strict=True)
    fixture={"schema":"phipropulsion.preview.v1","runs":[
        {"run_id":"fixture-only","status":"MOCK",
         "geometry":{"id":"A1","centers":[[0.25,0.75]],"reason":"<b>MOCK</b>"},
         "field":{"unit":"m","width":2,"height":2,"values":[0,1,-1,0],
                  "frames":[{"time_s":0,"values":[0,1,-1,0]},{"time_s":0.5,"values":[0,2,-2,0]}]},
         "spectra":{"frequency_hz":[0,1],"magnitude":[0,1]},"energy":{"E_start_J":1},
         "comparison":{"effect":42}},
        {"run_id":"deferred-run","status":"DEFERRED","geometry":None,"field":None,
         "spectra":None,"energy":None,"comparison":None}]}
    original=envelope(fixture)
    handler=functools.partial(http.server.SimpleHTTPRequestHandler,directory=Path(__file__).resolve().parent)
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),handler) as server:
        worker=Thread(target=server.serve_forever,daemon=True)
        worker.start()
        url=f"http://127.0.0.1:{server.server_port}/"
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path=str(executable),headless=True,args=["--disable-dev-shm-usage"])
                page=browser.new_page(viewport={"width":390,"height":844},accept_downloads=True,
                                      reduced_motion="reduce")
                external=[]
                page.on("request",lambda req: external.append(req.url) if not req.url.startswith(url) else None)
                page.goto(url)
                status=page.get_by_role("status")
                assert "No data loaded" in status.inner_text()
                file=page.get_by_label("Choose a checksummed preview file")
                file.set_input_files({"name":"mock.json","mimeType":"application/json","buffer":original})
                page.get_by_text("fixture-only · MOCK · imported status",exact=False).wait_for()
                assert "<b>MOCK</b>" in page.locator("#geometry-note").inner_text()
                assert page.locator("#geometry-note b").count()==0
                assert page.get_by_role("button",name="Play recorded frames").is_disabled()
                assert "withheld" in page.locator("#comparison-note").inner_text()
                scrub=page.get_by_label("Frame",exact=True)
                scrub.focus()
                scrub.press("ArrowRight")
                assert "0.5 s" in page.locator("#field-note").inner_text()
                assert "2 m" in page.locator("#field-key").inner_text()
                assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
                with page.expect_download() as downloaded:
                    page.get_by_role("button",name="Export original envelope").click()
                assert downloaded.value.path().read_bytes()==original
                page.get_by_label("Recorded run").select_option("1")
                assert "No field" in page.locator("#field-note").inner_text()
                file.set_input_files({"name":"drift.json","mimeType":"application/json",
                                      "buffer":original.replace(b"fixture-only",b"fixture-drift")})
                expect(status).to_contain_text("SHA-256 mismatch")
                assert page.locator("#views").is_hidden()
                assert not external,external
                browser.close()
        finally:
            server.shutdown()
            worker.join(timeout=5)
    print("PASS: 390px Chromium, MOCK-only import, exact-byte export, keyboard and refusal witnesses.")


if __name__=="__main__":
    main()
