

class Invalid(ValueError):
    """Evidence failed a required check."""


def require(condition, reason):
    if not condition:
        raise Invalid(reason)
