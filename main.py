"""Compare synthetic, recorded route outcomes without calling any models."""
import argparse
from collections import defaultdict
from fractions import Fraction
import json
from pathlib import Path
import sys


def strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def index_rows(rows):
    if not isinstance(rows, list):
        raise ValueError("each arm must be an array")
    result = defaultdict(list)
    for row in rows:
        if (
            not isinstance(row, dict)
            or set(row) != {"request_id", "revision", "cost_microcents", "valid"}
        ):
            raise ValueError("each row must contain request_id, revision, cost_microcents, valid")
        for name in ("request_id", "revision"):
            if not isinstance(row[name], str) or not row[name].strip():
                raise ValueError(f"{name} must be a nonblank string")
        if type(row["cost_microcents"]) is not int or row["cost_microcents"] < 0:
            raise ValueError("cost_microcents must be a nonnegative integer")
        if type(row["valid"]) is not bool:
            raise ValueError("valid must be a boolean")
        result[row["request_id"]].append(row)
    return result


def rational(numerator, denominator):
    """Exact rational value, not a rounded floating point amount."""
    if denominator == 0:
        return None
    value = Fraction(numerator, denominator)
    return {"numerator": value.numerator, "denominator": value.denominator}


def metrics(rows):
    total = sum(row["cost_microcents"] for row in rows)
    valid = sum(row["valid"] for row in rows)
    return {
        "requests": len(rows),
        "valid_outputs": valid,
        "total_microcents": total,
        "mean_cost_per_request_microcents": rational(total, len(rows)),
        "cost_per_valid_output_microcents": rational(total, valid),
    }


def compare(document):
    if not isinstance(document, dict) or set(document) != {"fixed", "routed"}:
        raise ValueError("document must contain fixed and routed arrays")
    fixed = index_rows(document["fixed"])
    routed = index_rows(document["routed"])
    expected_ids = sorted(fixed.keys() | routed.keys())
    exclusions = []
    matched = []
    arms = {"fixed": [], "routed": []}
    for request in expected_ids:
        left = fixed.get(request, [])
        right = routed.get(request, [])
        reasons = []
        if not left:
            reasons.append("missing_fixed")
        if not right:
            reasons.append("missing_routed")
        if len(left) > 1:
            reasons.append("duplicate_fixed")
        if len(right) > 1:
            reasons.append("duplicate_routed")
        if len(left) == len(right) == 1 and left[0]["revision"] != right[0]["revision"]:
            reasons.append("revision_mismatch")
        if reasons:
            exclusions.append({"request_id": request, "reasons": reasons})
        else:
            matched.append({"request_id": request, "revision": left[0]["revision"]})
            arms["fixed"].append(left[0])
            arms["routed"].append(right[0])
    results = {arm: metrics(rows) for arm, rows in arms.items()}
    hold_reasons = []
    if exclusions:
        hold_reasons.append("unmatched_evidence")
    if not matched:
        hold_reasons.append("no_matched_requests")
    elif not all(m["valid_outputs"] for m in results.values()):
        hold_reasons.append("zero_valid_outputs")
    status = "HOLD" if hold_reasons else "COMPARABLE"
    return {
        "status": status,
        "hold_reasons": hold_reasons,
        "observed_unique_requests": len(expected_ids),
        "matched_requests": len(matched),
        "coverage": rational(len(matched), len(expected_ids)),
        "matched": matched,
        "excluded": exclusions,
        "matched_only_metrics": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args()
    try:
        with args.fixture.open(encoding="utf-8") as stream:
            document = json.load(stream, object_pairs_hook=strict_object)
        receipt = compare(document)
    except (OSError, UnicodeError, ValueError) as error:
        print(json.dumps({"status": "MALFORMED", "error": str(error)}, sort_keys=True))
        return 2
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0 if receipt["status"] == "COMPARABLE" else 1


if __name__ == "__main__":
    sys.exit(main())
