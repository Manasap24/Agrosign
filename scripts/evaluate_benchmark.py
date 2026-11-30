"""Evaluate the process detector against the frozen and extended CSV suites."""

from __future__ import annotations

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import process_detector
from manual_translator import translate_manual


BENCHMARK_FILES = (
    ROOT / "dataset" / "process_recognition_benchmark.csv",
    ROOT / "dataset" / "process_recognition_benchmark_extended.csv",
)
REPORT_PATH = ROOT / "dataset" / "eval_report.md"
STATUS_CLASSES = {"asserted", "negated", "prohibited", "ceased", "hypothetical"}


def load_cases() -> list[dict[str, str]]:
    cases = []
    for path in BENCHMARK_FILES:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            required = {
                "case_id", "category", "text", "expected_process_ids",
                "expected_status", "expected_ideal_concepts",
            }
            missing = required.difference(reader.fieldnames or [])
            if missing:
                raise ValueError(f"{path.name} is missing columns: {', '.join(sorted(missing))}")
            cases.extend(dict(row) for row in reader)
    return cases


def _metrics(tp: int, fp: int, fn: int) -> dict[str, float]:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}


def _expected_ids(case: dict[str, str]) -> list[str]:
    return [item for item in case["expected_process_ids"].split("|") if item]


def _events_for_case(case: dict[str, str], mode: str) -> list[dict]:
    if mode == "full":
        return translate_manual(case["text"]).get("ideal_event_sequence", [])
    if mode == "bart_disabled":
        with patch("process_detector.classify_processes", return_value=None):
            return process_detector.detect_process(case["text"])["events"]
    if mode == "semantic_zero":
        current = process_detector.SCORING_CONFIG
        semantic_weight = float(current["semantic"])
        remaining_keys = ("action", "object", "phrase")
        remaining_total = sum(float(current[key]) for key in remaining_keys)
        redistributed = {
            key: (float(current[key]) / remaining_total) * (remaining_total + semantic_weight)
            for key in remaining_keys
        }
        with patch.dict("process_detector.SCORING_CONFIG", {"semantic": 0.0, **redistributed}):
            return process_detector.detect_process(case["text"])["events"]
    raise ValueError(f"Unknown evaluation mode: {mode}")


def evaluate(cases: list[dict[str, str]], mode: str) -> dict:
    totals = Counter()
    per_process = defaultdict(Counter)
    mismatches = []
    status_correct = 0
    status_total = 0
    video_available = 0
    video_total = 0

    for case in cases:
        expected = Counter(_expected_ids(case))
        translation = translate_manual(case["text"]) if mode == "full" else None
        events = (translation.get("ideal_event_sequence", []) if translation is not None
                  else _events_for_case(case, mode))
        predicted_ids = [str(event.get("process_id", "")) for event in events]
        predicted = Counter(predicted_ids)
        matched = expected & predicted
        false_positives = predicted - expected
        false_negatives = expected - predicted

        totals.update({"tp": sum(matched.values()), "fp": sum(false_positives.values()),
                       "fn": sum(false_negatives.values())})
        for process_id in expected.keys() | predicted.keys():
            per_process[process_id].update({
                "tp": matched[process_id],
                "fp": false_positives[process_id],
                "fn": false_negatives[process_id],
            })

        if expected != predicted:
            mismatches.append({
                "case_id": case["case_id"],
                "text": case["text"],
                "expected": _expected_ids(case),
                "predicted": predicted_ids,
            })

        expected_status = str(case.get("expected_status", "")).strip().lower()
        if expected_status in STATUS_CLASSES:
            status_total += 1
            if events and str(events[0].get("status", "")).lower() == expected_status:
                status_correct += 1

        if mode == "full":
            for concept in translation.get("ideal_sign_sequence", []):
                video_total += 1
                video_available += bool(concept.get("video_available"))

    overall = _metrics(totals["tp"], totals["fp"], totals["fn"])
    process_metrics = {
        process_id: _metrics(counts["tp"], counts["fp"], counts["fn"])
        for process_id, counts in sorted(per_process.items())
    }
    return {
        "overall": overall,
        "totals": dict(totals),
        "per_process": process_metrics,
        "mismatches": mismatches,
        "status_correct": status_correct,
        "status_total": status_total,
        "status_accuracy": status_correct / status_total if status_total else 0.0,
        "video_available": video_available,
        "video_total": video_total,
        "video_coverage": video_available / video_total if video_total else 0.0,
    }


def evaluate_config(cases: list[dict[str, str]], overrides: dict) -> dict[str, float]:
    with patch.dict("process_detector.SCORING_CONFIG", overrides):
        results = process_detector.detect_process_many([case["text"] for case in cases])
    totals = Counter()
    for case, result in zip(cases, results):
        expected = Counter(_expected_ids(case))
        predicted = Counter(event["process_id"] for event in result["events"])
        totals.update({
            "tp": sum((expected & predicted).values()),
            "fp": sum((predicted - expected).values()),
            "fn": sum((expected - predicted).values()),
        })
    return _metrics(totals["tp"], totals["fp"], totals["fn"])


def bounded_grid(cases: list[dict[str, str]], baseline: dict) -> list[dict]:
    candidates = [
        ("Current", {}),
        ("Action +0.05, semantic -0.05", {"action": 0.40, "semantic": 0.20}),
        ("Object +0.05, semantic -0.05", {"object": 0.25, "semantic": 0.20}),
        ("Phrase +0.05, semantic -0.05", {"phrase": 0.25, "semantic": 0.20}),
        ("Semantic +0.05, phrase -0.05", {"semantic": 0.30, "phrase": 0.15}),
        ("Accept -0.05", {"accept": 0.43}),
        ("Accept +0.05", {"accept": 0.53}),
        ("Ambiguity margin -0.03", {"ambiguity_margin": 0.03}),
        ("Ambiguity margin +0.03", {"ambiguity_margin": 0.09}),
        ("BART trigger -0.05", {"bart_trigger_score": 0.50}),
        ("BART trigger +0.05", {"bart_trigger_score": 0.60}),
    ]
    rows = [{"candidate": "Current", "overrides": {}, **baseline["overall"]}]
    for label, overrides in candidates[1:]:
        rows.append({"candidate": label, "overrides": overrides,
                     **evaluate_config(cases, overrides)})
    return rows


def _percent(value: float) -> str:
    return f"{value * 100:.1f}%"


def build_report(cases: list[dict[str, str]], full: dict, bart_disabled: dict,
                 semantic_zero: dict, grid: list[dict]) -> str:
    config = process_detector.SCORING_CONFIG
    lines = [
        "# Process Recognition Evaluation",
        "",
        f"Generated from {len(cases)} cases in `{BENCHMARK_FILES[0].name}` and `"
        f"{BENCHMARK_FILES[1].name}`.",
        "",
        "## Overall process recognition",
        "",
        "| Run | Precision | Recall | F1 | True positives | False positives | False negatives |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for label, result in (
        ("Full pipeline", full),
        ("BART disabled", bart_disabled),
        ("Semantic weight zero", semantic_zero),
    ):
        metrics = result["overall"]
        totals = result["totals"]
        lines.append(
            f"| {label} | {_percent(metrics['precision'])} | {_percent(metrics['recall'])} "
            f"| {_percent(metrics['f1'])} | {totals.get('tp', 0)} | {totals.get('fp', 0)} "
            f"| {totals.get('fn', 0)} |"
        )

    lines.extend([
        "",
        "## Full pipeline by process ID",
        "",
        "| Process ID | Precision | Recall | F1 |",
        "|---|---:|---:|---:|",
    ])
    for process_id, metrics in full["per_process"].items():
        lines.append(
            f"| {process_id} | {_percent(metrics['precision'])} | {_percent(metrics['recall'])} "
            f"| {_percent(metrics['f1'])} |"
        )

    lines.extend([
        "",
        "## Bounded recalibration",
        "",
        "| Candidate | Precision | Recall | F1 |",
        "|---|---:|---:|---:|",
    ])
    for row in grid:
        lines.append(
            f"| {row['candidate']} | {_percent(row['precision'])} | {_percent(row['recall'])} "
            f"| {_percent(row['f1'])} |"
        )
    best_f1 = max(row["f1"] for row in grid)
    current_f1 = next(row["f1"] for row in grid if row["candidate"] == "Current")
    best_candidate = max(grid, key=lambda row: row["f1"])
    selected_config = (
        {**config, **best_candidate["overrides"]}
        if best_f1 > current_f1 else dict(config)
    )
    selected_label = best_candidate["candidate"] if best_f1 > current_f1 else "Current retained"
    decision = (
        "The current configuration was retained: no bounded candidate improved F1."
        if best_f1 <= current_f1
        else "A bounded candidate improved F1; inspect the table before adopting it."
    )
    lines.extend(["", decision])

    lines.extend([
        "",
        "## Configuration before and after recalibration",
        "",
        "| Configuration | Action | Object | Phrase | Semantic | Accept | Ambiguity margin | BART trigger | F1 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        f"| Before | {config['action']:.2f} | {config['object']:.2f} | {config['phrase']:.2f} "
        f"| {config['semantic']:.2f} | {config['accept']:.2f} | {config['ambiguity_margin']:.2f} "
        f"| {config['bart_trigger_score']:.2f} | {_percent(current_f1)} |",
        f"| After: {selected_label} | {selected_config['action']:.2f} | "
        f"{selected_config['object']:.2f} | {selected_config['phrase']:.2f} "
        f"| {selected_config['semantic']:.2f} | {selected_config['accept']:.2f} "
        f"| {selected_config['ambiguity_margin']:.2f} | "
        f"{selected_config['bart_trigger_score']:.2f} | {_percent(best_f1)} |",
    ])

    lines.extend([
        "",
        "## Status and video coverage",
        "",
        f"- Status accuracy on labeled event cases (first event only): "
        f"{full['status_correct']}/{full['status_total']} ({_percent(full['status_accuracy'])}).",
        f"- Ideal sign concepts with an available video: "
        f"{full['video_available']}/{full['video_total']} ({_percent(full['video_coverage'])}).",
        "",
        "## Full pipeline mismatches",
        "",
    ])
    if full["mismatches"]:
        lines.extend([
            "| Case | Expected process IDs | Predicted process IDs | Sentence |",
            "|---|---|---|---|",
        ])
        for item in full["mismatches"]:
            expected = ", ".join(item["expected"]) or "(none)"
            predicted = ", ".join(item["predicted"]) or "(none)"
            sentence = item["text"].replace("|", "\\|")
            lines.append(f"| {item['case_id']} | {expected} | {predicted} | {sentence} |")
    else:
        lines.append("No process-ID mismatches.")

    lines.extend([
        "",
        "## Evaluation configuration",
        "",
        "| Setting | Value |",
        "|---|---:|",
    ])
    for key in ("action", "object", "phrase", "semantic", "accept", "ambiguity_margin",
                "bart_trigger_score"):
        lines.append(f"| `{key}` | {config[key]} |")
    lines.extend([
        "",
        "## Known limitations",
        "",
        "- This is a small, manually reviewed benchmark; its metrics are diagnostic and do not "
        "replace evaluation on a held-out corpus.",
        "- Candidate recognition gaps are tracked separately in "
        "`process_recognition_known_issues.csv` and were not labeled as correct benchmark cases.",
        "- Video coverage measures catalogue availability for emitted ideal concepts; it does "
        "not measure signing quality or clip-to-clip transitions.",
        "",
    ])
    return "\n".join(lines)


def main() -> None:
    cases = load_cases()
    process_detector.initialize_process_detector()
    full = evaluate(cases, "full")
    bart_disabled = evaluate(cases, "bart_disabled")
    semantic_zero = evaluate(cases, "semantic_zero")
    grid = bounded_grid(cases, full)
    report = build_report(cases, full, bart_disabled, semantic_zero, grid)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(report)
    print(f"\nWrote {REPORT_PATH}")


if __name__ == "__main__":
    main()
