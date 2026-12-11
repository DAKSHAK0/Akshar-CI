"""Exercise a local application server without an external network dependency."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

from akshar.cli import main


class LocalPage(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/unavailable":
            self.send_error(503)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        text = "स्वागत है" if self.path == "/" else "भुगतान करें"
        self.wfile.write(f"<button>{text}</button>".encode())


@pytest.fixture
def origin():
    with ThreadingHTTPServer(("127.0.0.1", 0), LocalPage) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


def test_routes_and_server_failure(tmp_path, origin):
    config = tmp_path / "project.yml"
    config.write_text(f"""base_url: {origin}
viewports: [375]
components:
  - name: welcome
    selector: button
    text: स्वागत है
  - name: pay
    selector: button
    route: /payment
    text: भुगतान करें
""")
    target = tmp_path / "last"
    args = ["scan", "--config", str(config), "--out", str(target)]
    assert main(args) == 0
    report = target / "report.json"
    assert json.loads(report.read_text())["total"] == 2
    config.write_text(config.read_text().replace("/payment", "/unavailable"))
    assert main(args) == 3
    failure = json.loads(report.read_text())
    assert "503" in failure["error"]
    assert not (target / "crops").exists()
