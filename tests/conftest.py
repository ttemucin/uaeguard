import pytest


def make_emirates_id(year: int = 1990, serial: str = "1234567") -> str:
    """Build a synthetic Emirates ID with a correct Luhn check digit."""
    body = f"784{year}{serial}"
    for check in "0123456789":
        digits = body + check
        total = 0
        for i, ch in enumerate(reversed(digits)):
            d = int(ch)
            if i % 2 == 1:
                d = d * 2 - 9 if d * 2 > 9 else d * 2
            total += d
        if total % 10 == 0:
            return digits
    raise AssertionError("unreachable")


@pytest.fixture
def eid() -> str:
    return make_emirates_id()


@pytest.fixture
def eid_dashed(eid) -> str:
    return f"{eid[:3]}-{eid[3:7]}-{eid[7:14]}-{eid[14]}"


# The example UAE IBAN from the SWIFT IBAN registry.
VALID_IBAN = "AE070331234567890123456"


def icao(value: str) -> int:
    total = 0
    for i, ch in enumerate(value):
        v = int(ch) if ch.isdigit() else (0 if ch == "<" else ord(ch) - 55)
        total += v * (7, 3, 1)[i % 3]
    return total % 10


def make_mrz(
    card: str = "123456789",
    year: int = 1990,
    serial: str = "1234567",
    dob: str = "900115",
    sex: str = "F",
    expiry: str = "300114",
    nat: str = "IND",
    surname: str = "EXAMPLE",
    given: str = "TEST PERSON",
) -> str:
    """Build a synthetic identity-card MRZ with correct check digits."""
    eid_digits = make_emirates_id(year, serial)
    line1 = f"ILARE{card}{icao(card)}{eid_digits}"
    opt = "<" * 11
    body2 = f"{dob}{icao(dob)}{sex}{expiry}{icao(expiry)}{nat}{opt}"
    composite = line1[5:] + body2[0:7] + body2[8:15] + opt
    line2 = body2 + str(icao(composite))
    names = f"{surname}<<{given.replace(' ', '<')}"
    line3 = names.ljust(30, "<")[:30]
    assert len(line1) == len(line2) == len(line3) == 30
    return "\n".join((line1, line2, line3))


@pytest.fixture
def mrz() -> str:
    return make_mrz()
