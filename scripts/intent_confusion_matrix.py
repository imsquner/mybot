from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

from mybot.router import Router


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Compute intent confusion matrix for router decisions")
    parser.add_argument("--input", required=True, help="Path to labeled CSV file")
    parser.add_argument(
        "--text-col",
        default="text",
        help="CSV column for user utterance text (default: text)",
    )
    parser.add_argument(
        "--true-col",
        default="true_route",
        help="CSV column for ground-truth route label (default: true_route)",
    )
    parser.add_argument(
        "--pred-col",
        default="pred_route",
        help="Optional CSV column for predicted route. If missing, Router.decide will be used.",
    )
    parser.add_argument(
        "--top-errors",
        type=int,
        default=10,
        help="Top confusion pairs to show (default: 10)",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    input_path = Path(args.input).resolve()
    if not input_path.exists():
        raise SystemExit(f"input file not found: {input_path}")

    router = Router()
    labels: set[str] = set()
    matrix: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    total = 0

    with input_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise SystemExit("csv has no header")

        for row in reader:
            text = (row.get(args.text_col) or "").strip()
            true_route = (row.get(args.true_col) or "").strip()
            if not text or not true_route:
                continue

            predicted = (row.get(args.pred_col) or "").strip()
            if not predicted:
                predicted = router.decide(text).route

            labels.add(true_route)
            labels.add(predicted)
            matrix[true_route][predicted] += 1
            total += 1

    if total == 0:
        raise SystemExit("no valid rows found")

    ordered_labels = sorted(labels)
    correct = sum(matrix[label][label] for label in ordered_labels)
    accuracy = correct / total

    print(f"samples={total}")
    print(f"accuracy={accuracy:.4f}")
    print("\nconfusion_matrix (rows=true, cols=pred):")
    header = ["true\\pred", *ordered_labels]
    print("\t".join(header))
    for true_label in ordered_labels:
        row = [true_label]
        for pred_label in ordered_labels:
            row.append(str(matrix[true_label][pred_label]))
        print("\t".join(row))

    mistakes: list[tuple[int, str, str]] = []
    for true_label in ordered_labels:
        for pred_label in ordered_labels:
            if true_label == pred_label:
                continue
            count = matrix[true_label][pred_label]
            if count:
                mistakes.append((count, true_label, pred_label))
    mistakes.sort(reverse=True)

    print("\nmost_confused_pairs:")
    for count, true_label, pred_label in mistakes[: max(1, args.top_errors)]:
        print(f"- {true_label} -> {pred_label}: {count}")


if __name__ == "__main__":
    main()
