import re


def mac_key(value):
    v = re.sub(r"[:._ -]", "", str(value or "").lower())
    return (
        v
        if re.fullmatch("[0-9a-f]{12}", v) and v not in {"000000000000", "ffffffffffff"}
        else ""
    )
