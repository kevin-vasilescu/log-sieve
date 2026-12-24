"""Token masking. Pure functions, standard library only."""

import re

_SPLIT = re.compile(r"^([(\[]*)(.*?)([),;:\]]*)$")
_UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
_IPV4 = re.compile(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$")
_HEX = re.compile(r"^0[xX][0-9a-fA-F]+$")
_NUM = re.compile(r"^-?\d+(\.\d+)?$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _mask_value(value: str, keep_emails: bool) -> str:
    if _UUID.match(value):
        return "<UUID>"
    m = _IPV4.match(value)
    if m and all(int(g) <= 255 for g in m.groups()):
        return "<IP>"
    if _HEX.match(value):
        return "<HEX>"
    if _NUM.match(value):
        return "<NUM>"
    if not keep_emails and _EMAIL.match(value):
        return "<EMAIL>"
    return value


def mask_token(token: str, keep_emails: bool = False) -> str:
    """Mask one whitespace-free token.

    Args:
        token: The raw token.
        keep_emails: When true, e-mail addresses are left unchanged.

    Returns:
        The masked token with bracket prefix and punctuation suffix preserved.
    """
    m = _SPLIT.match(token)
    if m is None:
        return token
    prefix, core, suffix = m.groups()
    if "=" in core and not core.startswith("="):
        key, value = core.split("=", 1)
        core = key + "=" + _mask_value(value, keep_emails)
    else:
        core = _mask_value(core, keep_emails)
    return prefix + core + suffix


def mask_message(message: str, keep_emails: bool = False) -> list[str]:
    """Mask every whitespace-separated token of a message."""
    return [mask_token(t, keep_emails) for t in message.split()]
