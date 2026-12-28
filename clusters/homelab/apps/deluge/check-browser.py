"""Run in the browser container with python3 - < check-browser.py."""

import json
from http.client import HTTPConnection


def request(path, payload=None, cookie=""):
    connection = HTTPConnection("127.0.0.1", 8113, timeout=10)
    try:
        headers = {"Cookie": cookie, "Content-Type": "application/json"}
        connection.request("POST" if payload else "GET", path, payload, headers)
        response = connection.getresponse()
        assert response.status == 200
        return response.headers, response.read()
    finally:
        connection.close()


def rpc(method, cookie):
    payload = json.dumps({"id": 1, "method": method, "params": []})
    _, body = request("/json", payload, cookie)
    result = json.loads(body)
    assert result["error"] is None
    return result["result"]


headers, page = request("/")
assert b"gateway.js" in page
assert b"/oauth2/logout" in request("/js/gateway.js")[1]
cookie, _, flags = headers["Set-Cookie"].partition(";")
assert {"secure", "httponly", "samesite=lax"} <= set(flags.lower().split("; "))
try:
    assert rpc("auth.check_session", "") is False
    assert rpc("auth.check_session", cookie) is True
    assert rpc("web.connected", cookie) is True
    assert request("/", cookie=cookie)[0]["Set-Cookie"].partition(";")[0] == cookie
finally:
    assert rpc("auth.delete_session", cookie) is True
assert rpc("auth.check_session", cookie) is False
