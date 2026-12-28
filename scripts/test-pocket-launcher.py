"""Run locally with python3 scripts/test-pocket-launcher.py."""
import runpy
from pathlib import Path
from unittest.mock import Mock, patch

scope = runpy.run_path(str(Path(__file__).with_name("pocket-id-clients.py")))
sync = scope["sync_launcher"]
client = dict(id="example", name="Example", callbackURLs=["https://example.stinkyboi.com/auth"],
              launchURL=None, hasLogo=False, hasDarkLogo=False)
api = Mock(return_value={"data": [client]})
with patch.dict(sync.__globals__, upload_icon=Mock(), ingress_hosts=lambda: {"example.stinkyboi.com", "a.stinkyboi.com", "b.stinkyboi.com"}) as env:
    sync(api)
    api.assert_called_with("clients/example", "PATCH", {"launchURL": "https://example.stinkyboi.com"})
    env["upload_icon"].assert_called_once()
    for callbacks in ([], ["http://example.stinkyboi.com"], ["https://other.test"],
                      ["https://id.stinkyboi.com"], ["https://a.stinkyboi.com", "https://b.stinkyboi.com"]):
        api.reset_mock()
        env["upload_icon"].reset_mock()
        client.update(callbackURLs=callbacks, hasLogo=True)
        sync(api)
        api.assert_called_once_with("clients")
        env["upload_icon"].assert_not_called()
    client.update(launchURL="https://example.stinkyboi.com/start", callbackURLs=["https://example.stinkyboi.com/auth"])
    api.reset_mock()
    sync(api)
    api.assert_called_once_with("clients")
    env["upload_icon"].assert_not_called()

request = Mock(side_effect=[{"pagination": {"totalPages": 2}, "data": [1]}, {"data": [2]}])
assert scope["collection"](request, "clients")["data"] == [1, 2]
assert "page%5D=2" in request.call_args.args[0]

upload = scope["upload_icon"]
api.reset_mock()
with patch.dict(upload.__globals__, icon_catalog=lambda: set(),
                download=Mock(side_effect=[b"<html>", b"\x89PNG\r\n\x1a\n"])) as env:
    upload(api, "clients/example", "Example", "https://example.stinkyboi.com")
    assert env["download"].call_args.args == ("https://example.stinkyboi.com/apple-touch-icon.png",)
    assert api.call_args.args == ("clients/example/logo", "POST")
