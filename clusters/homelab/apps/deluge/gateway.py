"""Serve a separate Deluge Web session store behind the Pocket ID gateway."""

import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from deluge import configmanager
from deluge.ui.web.server import DelugeWeb
from twisted.web.resource import Resource
from twisted.web.server import Request, Site


class BrowserRequest(Request):
    def addCookie(self, key, value, **options):
        super().addCookie(
            key, value, **options, secure=True, httpOnly=True, sameSite="lax"
        )


class Gateway(Resource):
    def __init__(self, web):
        super().__init__()
        self.web = web

    def getChildWithDefault(self, path, request):
        request.requestHeaders.removeHeader(b"x-deluge-base")
        child = self.web.top_level.getChildWithDefault(path, request)
        if request.path == b"/" and request.method == b"GET":
            request.setHeader(b"cache-control", b"no-store")
            self.web.auth.check_request(request, level=0)
            if request.session_id is None:
                self.web.auth._create_session(request)
        return child


def serve(directory, interface, port):
    configmanager.set_config_dir(directory)
    shutil.copyfile("/config/hostlist.conf", Path(directory, "hostlist.conf"))
    web = DelugeWeb()
    web.interface = interface
    web.port = port
    web.config["pwd_sha1"] = ""
    web.config["first_login"] = False
    web.config["default_daemon"] = next(
        host[0]
        for host in web.web_api.hostlist.get_hosts_info()
        if host[1] == "127.0.0.1" and host[2] == 58846
    )
    for mode in ("normal", "debug", "dev"):
        web.top_level.js.add_script(
            "gateway.js", str(Path(__file__).with_name("gateway.js")), mode
        )
    web.site = Site(Gateway(web), requestFactory=BrowserRequest)
    web.start()


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        serve(directory, "0.0.0.0", 8113)
