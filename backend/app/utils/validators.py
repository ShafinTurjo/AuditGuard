import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CURRENCY_PATTERN = re.compile(r"^[A-Z]{3}$")
BD_TIN_PATTERN = re.compile(r"^\d{10,12}$")
BD_BIN_PATTERN = re.compile(r"^(?:\d{9}|\d{13})$")  # PDF version had a regex precedence bug here
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d")
MAX_AMOUNT = Decimal("9999999999999999.99")  # NUMERIC(18,2)


def digits_only(value: str | None) -> str:
    return re.sub(r"[\s\-]", "", value or "")


def is_valid_bd_tin(tin: str | None) -> bool:
    return bool(tin) and bool(BD_TIN_PATTERN.match(digits_only(tin)))


def is_valid_bd_bin(bin_no: str | None) -> bool:
    return bool(bin_no) and bool(BD_BIN_PATTERN.match(digits_only(bin_no)))


def validate_currency_code(currency: str | None) -> str:
    code = (currency or "").strip().upper()
    if not CURRENCY_PATTERN.match(code):
        raise ValueError(f"Invalid ISO currency code: '{currency}'")
    return code


def quantize_money(amount: Decimal) -> Decimal:
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def parse_amount(raw_value: object, allow_zero: bool = False) -> Decimal:
    if raw_value is None or str(raw_value).strip() == "":
        raise ValueError("Amount cannot be empty")
    try:
        amount = Decimal(str(raw_value).strip().replace(",", ""))
    except InvalidOperation as exc:
        raise ValueError(f"Invalid numeric amount: '{raw_value}'") from exc
    if not amount.is_finite():
        raise ValueError(f"Invalid numeric amount: '{raw_value}'")
    amount = quantize_money(amount)
    if amount < 0 or (amount == 0 and not allow_zero):
        raise ValueError("Amount must be greater than zero" if not allow_zero else "Amount cannot be negative")
    if amount > MAX_AMOUNT:
        raise ValueError("Amount is too large")
    return amount


def parse_positive_amount(raw_value: object) -> Decimal:
    return parse_amount(raw_value, allow_zero=False)


def parse_date(raw_value: object) -> date:
    text = str(raw_value or "").strip()
    if " " in text:  # tolerate "2026-12-01 00:00:00" coming from Excel
        text = text.split(" ")[0]
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Invalid date '{raw_value}' (use YYYY-MM-DD or DD/MM/YYYY)")
