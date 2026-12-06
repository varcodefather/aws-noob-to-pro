#!/usr/bin/env python3
"""Local NAT gateway subtotal calculator. Makes no AWS or network calls."""
from argparse import ArgumentParser, ArgumentTypeError
from decimal import Decimal, ROUND_CEILING
import json
from pathlib import Path

RATE_FILE = Path(__file__).with_name("nat-rates.json")
CENT = Decimal("0.01")


def nonnegative_decimal(value: str) -> Decimal:
    try:
        amount = Decimal(value)
    except Exception as error:
        raise ArgumentTypeError("must be a decimal number") from error
    if not amount.is_finite() or amount < 0:
        raise ArgumentTypeError("must be finite and >= 0")
    return amount


def gateway_count(value: str) -> int:
    try:
        count = int(value)
    except ValueError as error:
        raise ArgumentTypeError("must be a whole number >= 0") from error
    if count < 0:
        raise ArgumentTypeError("must be a whole number >= 0")
    return count


def money(value: Decimal) -> str:
    return f"${value.quantize(CENT):,.2f}"


def main() -> None:
    parser = ArgumentParser(description="Estimate two NAT gateway charges from local rates; no AWS calls.")
    parser.add_argument("--gateways", type=gateway_count, default=2,
                        help="number of NAT gateways (default: 2)")
    parser.add_argument("--hours", type=nonnegative_decimal, default=Decimal("720"),
                        help="elapsed hours per NAT gateway (default: 720; partial hours round up)")
    parser.add_argument("--s3-gb", type=nonnegative_decimal, default=Decimal("200"),
                        help="S3 data processed through NAT in GB (default: 200)")
    args = parser.parse_args()

    rates = json.loads(RATE_FILE.read_text())
    hourly_rate = Decimal(rates["rates"]["gateway_hour"]["price_per_unit_usd"])
    processing_rate = Decimal(rates["rates"]["data_processed"]["price_per_unit_usd"])
    billable_hours_each = (args.hours.to_integral_value(rounding=ROUND_CEILING)
                           if args.hours > 0 else Decimal("0"))
    hourly = Decimal(args.gateways) * billable_hours_each * hourly_rate
    processing = args.s3_gb * processing_rate
    subtotal = hourly + processing

    print(f"Local NAT cost model — {rates['region_name']} ({rates['region_code']})")
    print(f"Rates checked {rates['source_checked_on']}; source effective {rates['source_catalog']['effective_date'][:10]}")
    print(f"Inputs: {args.gateways} gateways × {billable_hours_each} billable hours each; {args.s3_gb} GB S3 through NAT")
    print(f"NAT hourly: {args.gateways} × {billable_hours_each} × {hourly_rate}/hour = {money(hourly)}")
    print(f"NAT processing: {args.s3_gb} × {processing_rate}/GB = {money(processing)}")
    print(f"NAT charge subtotal (USD, before credits/tax): {money(subtotal)}")
    print(f"If NAT stays for other egress: hourly persists {money(hourly)}; S3 processing avoided {money(processing)}.")
    print(f"If otherwise-unused NAT can be retired: modeled NAT subtotal avoided {money(subtotal)}.")
    print("Gateway endpoint hourly and processing charges: $0.00")
    print("Excludes public IPv4, cross-AZ transfer, internet egress, S3 charges, tax, credits, and other traffic.")
    print("Illustrative subtotal only; not account spend or billing output.")


if __name__ == "__main__":
    main()
