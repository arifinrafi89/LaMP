"""The callback secret never reaches a log line (app/logsafe.py). Applink's callback paths hold
it, /applink/{app}/{secret}/..., and uvicorn's access log prints every request's path."""

import copy
import logging
import logging.config
import socket
import threading
import time
import urllib.error
import urllib.request

import pytest
import uvicorn
from uvicorn.config import LOGGING_CONFIG
from uvicorn.logging import AccessFormatter

from app import logsafe

SECRET = "Zx9_test-callback-secret-that-must-never-be-logged-0123456789"


@pytest.mark.parametrize("text, expected", [
    (f"/applink/core/{SECRET}/caas/notify", "/applink/core/***/caas/notify"),
    (f"/applink/plus/{SECRET}/subscription/notify?x=1", "/applink/plus/***/subscription/notify?x=1"),
    (f"/applink/core/{SECRET}", "/applink/core/***"),
    (f'POST /applink/core/{SECRET}/sms/receive HTTP/1.1" 404', 'POST /applink/core/***/sms/receive HTTP/1.1" 404'),
    ("/applink/core/***/sms/report", "/applink/core/***/sms/report"),
    ("/api/v1/pharmacies/green-life/today", "/api/v1/pharmacies/green-life/today"),
    ("/applink/core", "/applink/core"),
    ("https://api.applink.com.bd/sms/send", "https://api.applink.com.bd/sms/send"),
])
def test_hide(text, expected):
    assert logsafe.hide(text) == expected


def _access_record(path: str) -> logging.LogRecord:
    """The record uvicorn's HTTP protocols log for each request."""
    return logging.getLogger("uvicorn.access").makeRecord(
        "uvicorn.access", logging.INFO, __file__, 0, '%s - "%s %s HTTP/%s" %d',
        ("10.0.0.1:0", "POST", path, "1.1", 404), None)


def test_importing_the_app_puts_the_filter_on_uvicorns_loggers():
    import app.main  # noqa: F401  (main.py installs it at import, as uvicorn's start does)

    for name in logsafe.LOGGERS:
        assert sum(isinstance(f, logsafe.HideCallbackSecret) for f in logging.getLogger(name).filters) == 1
    record = _access_record(f"/applink/core/{SECRET}/caas/notify")
    assert logging.getLogger("uvicorn.access").filter(record)
    line = AccessFormatter('%(client_addr)s - "%(request_line)s" %(status_code)s', use_colors=False).format(record)
    assert SECRET not in line and "POST /applink/core/***/caas/notify HTTP/1.1" in line


def test_the_filter_goes_on_once_and_outlives_uvicorns_logging_setup():
    logsafe.install()
    logsafe.install()
    logging.config.dictConfig(copy.deepcopy(LOGGING_CONFIG))  # what uvicorn does at start
    for name in logsafe.LOGGERS:
        assert sum(isinstance(f, logsafe.HideCallbackSecret) for f in logging.getLogger(name).filters) == 1


def test_other_records_pass_unchanged():
    record = _access_record("/api/v1/health")
    assert logsafe.HideCallbackSecret().filter(record)
    assert record.args[2] == "/api/v1/health"
    other = logging.LogRecord("x", logging.INFO, __file__, 0, "n=%(n)s", None, None)
    other.args = {"n": 5}
    assert logsafe.HideCallbackSecret().filter(other) and other.getMessage() == "n=5"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_a_real_uvicorn_server_logs_the_callback_without_its_secret(capfd):
    """End to end: the API itself, under uvicorn with its own logging setup, gets a callback.
    The access line is there, with *** where the secret was."""
    from app.main import app

    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, lifespan="off",
                                           log_config=copy.deepcopy(LOGGING_CONFIG)))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(200):
            if server.started:
                break
            time.sleep(0.02)
        assert server.started
        req = urllib.request.Request(f"http://127.0.0.1:{port}/applink/core/{SECRET}/caas/notify",
                                     data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
        with pytest.raises(urllib.error.HTTPError) as err:
            urllib.request.urlopen(req, timeout=10)
        assert err.value.code == 404  # not the configured secret: as if nothing were here
    finally:
        server.should_exit = True
        thread.join(timeout=10)
    out, errs = capfd.readouterr()
    logged = out + errs
    assert "/applink/core/***/caas/notify" in logged
    assert SECRET not in logged
