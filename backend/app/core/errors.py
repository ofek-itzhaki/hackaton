"""Expected failures. app/main.py turns each into a response. Anything else is a bug and a 500."""


class NotFound(Exception):
    """404. The identifier does not exist."""


class InvalidInput(Exception):
    """422. The caller sent a value that cannot be used. The message is shown."""


class Unavailable(RuntimeError):
    """503. A service we depend on did not answer. The message is shown."""
