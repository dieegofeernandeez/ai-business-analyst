"""Exact numeric text contracts shared by source inspection and ingestion."""

from decimal import Decimal

INTEGER_PATTERN = r"[+]?[0-9]+([.]0+)?"
MONEY_PATTERN = r"[+]?[0-9]+([.][0-9]{1,2})?"
INTEGER_MAXIMUM = Decimal("2147483647")
MONEY_MAXIMUM = Decimal("9999999999999999.99")
