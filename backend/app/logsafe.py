"""Keeps the Applink callback secret out of every log line and alert (build plan 2.3, 10.2).

Applink's callback addresses carry the secret in the path, /applink/{app}/{secret}/..., because
Applink sends no header we could check. Uvicorn's access log prints the path of every request,
so without this filter each real callback would write the secret into Render's logs. The
callback stub had its access log off for the same reason (deploy/callback-stub/README.md);
this keeps the access log, with the secret replaced by ***.

    hide(text)   the same text with any callback secret replaced by ***
    install()    adds the filter to uvicorn's access and error loggers (main.py, at import)
"""
import logging
import re

HIDDEN = "***"
_SECRET = re.compile(r"(/applink/[^/?#\s\"']*/)[^/?#\s\"']+")
LOGGERS = ("uvicorn.access", "uvicorn.error")


def hide(text: str) -> str:
    """Replaces the secret in any /applink/{app}/{secret}/... path inside text."""
    return _SECRET.sub(rf"\g<1>{HIDDEN}", text)


def _hidden(value):
    return hide(value) if isinstance(value, str) else value


class HideCallbackSecret(logging.Filter):
    """Rewrites a record's message and arguments before any handler formats it. Uvicorn's
    access log passes the path as an argument: (client, method, path, http version, status)."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = hide(record.msg)
        if isinstance(record.args, tuple):
            record.args = tuple(_hidden(a) for a in record.args)
        elif isinstance(record.args, dict):
            record.args = {k: _hidden(v) for k, v in record.args.items()}
        return True


def install(names: tuple[str, ...] = LOGGERS) -> None:
    """Adds the filter to each logger once. Uvicorn configures its loggers before it imports
    the app, and a filter on the logger itself survives that, so main.py calls this at import."""
    for name in names:
        logger = logging.getLogger(name)
        if not any(isinstance(f, HideCallbackSecret) for f in logger.filters):
            logger.addFilter(HideCallbackSecret())
