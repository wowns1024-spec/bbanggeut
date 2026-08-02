#!/usr/bin/env python3
"""Aggregate repeated audio benchmark summaries into JSON, CSV, and Markdown."""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
from typing import Any, Iterable


EXPECTED_MODELS = ("YAMNet", "EfficientAT MN10", "PANNs CNN10")


def utc_now() -> str:
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def nested_number(payload: dict[str, Any], *keys: str) -> float | None:
    value: Any = payload
    for key in keys:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return float(value) if isinstance(value, (int, float)) else None


def mean(values: Iterable[float | None]) -> float | None:
    selected = [value for value in values if value is not None]
    return round(statistics.fmean(selected), 6) if selected else None


def maximum(values: Iterable[float | None]) -> float | None:
    selected = [value for value in values if value is not None]
    return round(max(selected), 6) if selected else None


def standard_deviation(values: Iterable[float | None]) -> float | None:
    selected = [value for value in values if value is not None]
    if not selected:
        return None
    return round(statistics.pstdev(selected), 6)


def load_summaries(results_dir: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in sorted(results_dir.glob("**/summary.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or payload.get("component") != "audio":
            continue
        payload["_path"] = str(path)
        rows.append(payload)
    if not rows:
        raise ValueError("no audio summary.json files were found")
    return rows


def ensure_same(rows: list[dict[str, Any]], getter: Any, label: str) -> Any:
    values = {json.dumps(getter(row), sort_keys=True) for row in rows}
    if len(values) != 1:
        raise ValueError(f"runs do not share the same {label}")
    return getter(rows[0])


def aggregate_model(name: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "model": name,
        "trialCount": len(rows),
        "accuracy": {
            "f1Mean": mean(
                nested_number(row, "accuracy", "operatingPoint", "f1")
                for row in rows
            ),
            "f1Std": standard_deviation(
                nested_number(row, "accuracy", "operatingPoint", "f1")
                for row in rows
            ),
            "precisionMean": mean(
                nested_number(row, "accuracy", "operatingPoint", "precision")
                for row in rows
            ),
            "recallMean": mean(
                nested_number(row, "accuracy", "operatingPoint", "recall")
                for row in rows
            ),
            "falsePositivesPerHourMean": mean(
                nested_number(
                    row,
                    "accuracy",
                    "operatingPoint",
                    "falsePositivesPerHour",
                )
                for row in rows
            ),
            "thresholdMean": mean(
                nested_number(row, "accuracy", "operatingPoint", "threshold")
                for row in rows
            ),
        },
        "performance": {
            "inferenceMeanMs": mean(
                nested_number(row, "metrics", "inferenceMeanMs") for row in rows
            ),
            "inferenceP95MsMean": mean(
                nested_number(row, "metrics", "inferenceP95Ms") for row in rows
            ),
            "inferenceP95MsMax": maximum(
                nested_number(row, "metrics", "inferenceP95Ms") for row in rows
            ),
        },
        "resources": {
            "gpuPercentMax": maximum(
                nested_number(row, "resources", "gpuPercentMax") for row in rows
            ),
            "ramUsedMbMax": maximum(
                nested_number(row, "resources", "ramUsedMbMax") for row in rows
            ),
            "temperatureCMax": maximum(
                nested_number(row, "resources", "temperatureCMax") for row in rows
            ),
            "powerMwMax": maximum(
                nested_number(row, "resources", "powerMwMax") for row in rows
            ),
        },
        "runs": [
            {
                "runId": row.get("runId"),
                "trialIndex": row.get("comparison", {}).get("trialIndex"),
                "executionOrder": row.get("comparison", {}).get("executionOrder"),
                "summary": row["_path"],
            }
            for row in rows
        ],
    }


def pareto_models(rows: list[dict[str, Any]]) -> list[str]:
    def dominates(first: dict[str, Any], second: dict[str, Any]) -> bool:
        first_f1 = first["accuracy"]["f1Mean"]
        second_f1 = second["accuracy"]["f1Mean"]
        first_fp = first["accuracy"]["falsePositivesPerHourMean"]
        first_latency = first["performance"]["inferenceP95MsMean"]
        second_fp = second["accuracy"]["falsePositivesPerHourMean"]
        second_latency = second["performance"]["inferenceP95MsMean"]
        first_values = (
            first_f1 if first_f1 is not None else float("-inf"),
            -(first_fp if first_fp is not None else float("inf")),
            -(first_latency if first_latency is not None else float("inf")),
        )
        second_values = (
            second_f1 if second_f1 is not None else float("-inf"),
            -(second_fp if second_fp is not None else float("inf")),
            -(second_latency if second_latency is not None else float("inf")),
        )
        return all(a >= b for a, b in zip(first_values, second_values)) and any(
            a > b for a, b in zip(first_values, second_values)
        )

    return [
        row["model"]
        for row in rows
        if not any(
            dominates(other, row)
            for other in rows
            if other["model"] != row["model"]
        )
    ]


def format_value(value: Any, digits: int = 3) -> str:
    return "N/A" if value is None else f"{float(value):.{digits}f}"


def markdown_report(payload: dict[str, Any]) -> str:
    lines = [
        "# 웃음 탐지 모델 비교 결과",
        "",
        f"- 비교 ID: `{payload['comparisonId']}`",
        f"- 데이터셋: `{payload['dataset']['name']}`",
        f"- 반복 횟수: 모델당 {payload['expectedRepeats']}회",
        "- 판정 원칙: validation에서 모델별 임계값 선택, test에서 최종 지표 계산",
        "",
        "## 비교표",
        "",
        "| 모델 | F1 평균 | Precision | Recall | FP/hour | 추론 평균 ms | "
        "추론 P95 ms | GPU 최대 % | RAM 최대 MB | 전력 최대 W |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in payload["models"]:
        accuracy = row["accuracy"]
        performance = row["performance"]
        resources = row["resources"]
        power = resources["powerMwMax"]
        lines.append(
            "| {model} | {f1} | {precision} | {recall} | {fp} | {mean_ms} | "
            "{p95_ms} | {gpu} | {ram} | {power} |".format(
                model=row["model"],
                f1=format_value(accuracy["f1Mean"]),
                precision=format_value(accuracy["precisionMean"]),
                recall=format_value(accuracy["recallMean"]),
                fp=format_value(accuracy["falsePositivesPerHourMean"], 2),
                mean_ms=format_value(performance["inferenceMeanMs"], 2),
                p95_ms=format_value(performance["inferenceP95MsMean"], 2),
                gpu=format_value(resources["gpuPercentMax"], 0),
                ram=format_value(resources["ramUsedMbMax"], 0),
                power=format_value(power / 1000 if power is not None else None, 2),
            )
        )
    lines.extend(
        [
            "",
            "## 해석",
            "",
            f"- 정확도 순위: {', '.join(payload['rankings']['accuracy'])}",
            f"- P95 지연시간 순위: {', '.join(payload['rankings']['latency'])}",
            f"- Pareto 후보: {', '.join(payload['paretoModels'])}",
            "- 서비스가 허용할 최소 Recall과 최대 FP/hour가 아직 확정되지 않았으므로 최종 모델은 자동 선정하지 않았다.",
            "- 최종 선택 전에는 조건별 FP·FN 목록을 재생해 라벨 오류와 반복 실패 장면을 확인한다.",
            "",
        ]
    )
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--expected-repeats", type=int, default=3)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    results_dir = args.results_dir.expanduser().resolve()
    output_dir = (
        args.output_dir.expanduser().resolve()
        if args.output_dir
        else results_dir / "report"
    )
    if args.expected_repeats < 1:
        raise SystemExit("ERROR: expected repeats must be positive")
    if output_dir.exists() and any(output_dir.iterdir()):
        raise SystemExit(f"ERROR: output directory is not empty: {output_dir}")

    try:
        summaries = load_summaries(results_dir)
        comparison_id = ensure_same(
            summaries,
            lambda row: row.get("comparison", {}).get("id"),
            "comparison ID",
        )
        dataset_name = ensure_same(
            summaries,
            lambda row: row.get("dataset", {}).get("name"),
            "dataset name",
        )
        dataset_hash = ensure_same(
            summaries,
            lambda row: row.get("dataset", {}).get("manifestSha256"),
            "dataset checksum",
        )
        aggregation = ensure_same(
            summaries,
            lambda row: row.get("configuration", {}).get("scoreAggregation"),
            "score aggregation",
        )
        grouped = {
            model: [
                row
                for row in summaries
                if row.get("model", {}).get("name") == model
            ]
            for model in EXPECTED_MODELS
        }
        for model, rows in grouped.items():
            if len(rows) != args.expected_repeats:
                raise ValueError(
                    f"{model} has {len(rows)} runs; expected {args.expected_repeats}"
                )
        models = [aggregate_model(model, grouped[model]) for model in EXPECTED_MODELS]
    except (json.JSONDecodeError, OSError, ValueError) as error:
        raise SystemExit(f"ERROR: {error}") from error

    accuracy_rank = sorted(
        models,
        key=lambda row: (
            -(
                row["accuracy"]["f1Mean"]
                if row["accuracy"]["f1Mean"] is not None
                else -1
            ),
            -(
                row["accuracy"]["recallMean"]
                if row["accuracy"]["recallMean"] is not None
                else -1
            ),
            (
                row["accuracy"]["falsePositivesPerHourMean"]
                if row["accuracy"]["falsePositivesPerHourMean"] is not None
                else float("inf")
            ),
        ),
    )
    latency_rank = sorted(
        models,
        key=lambda row: (
            row["performance"]["inferenceP95MsMean"]
            if row["performance"]["inferenceP95MsMean"] is not None
            else float("inf")
        ),
    )
    payload = {
        "schemaVersion": "0.1",
        "createdAt": utc_now(),
        "comparisonId": comparison_id,
        "expectedRepeats": args.expected_repeats,
        "dataset": {
            "name": dataset_name,
            "manifestSha256": dataset_hash,
        },
        "configuration": {"scoreAggregation": aggregation},
        "models": models,
        "rankings": {
            "accuracy": [row["model"] for row in accuracy_rank],
            "latency": [row["model"] for row in latency_rank],
        },
        "paretoModels": pareto_models(models),
        "selection": {
            "status": "pending-service-gates",
            "selectedModel": None,
            "reason": "Minimum Recall and maximum FP/hour require product approval.",
        },
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "comparison.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (output_dir / "comparison.md").write_text(
        markdown_report(payload),
        encoding="utf-8",
    )
    with (output_dir / "comparison.csv").open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as destination:
        writer = csv.writer(destination)
        writer.writerow(
            [
                "model",
                "trials",
                "f1_mean",
                "f1_std",
                "precision_mean",
                "recall_mean",
                "false_positives_per_hour_mean",
                "inference_mean_ms",
                "inference_p95_ms_mean",
                "gpu_percent_max",
                "ram_used_mb_max",
                "temperature_c_max",
                "power_mw_max",
            ]
        )
        for row in models:
            writer.writerow(
                [
                    row["model"],
                    row["trialCount"],
                    row["accuracy"]["f1Mean"],
                    row["accuracy"]["f1Std"],
                    row["accuracy"]["precisionMean"],
                    row["accuracy"]["recallMean"],
                    row["accuracy"]["falsePositivesPerHourMean"],
                    row["performance"]["inferenceMeanMs"],
                    row["performance"]["inferenceP95MsMean"],
                    row["resources"]["gpuPercentMax"],
                    row["resources"]["ramUsedMbMax"],
                    row["resources"]["temperatureCMax"],
                    row["resources"]["powerMwMax"],
                ]
            )
    print(f"PASS: audio comparison report created models={len(models)}")
    print(f"REPORT_DIR={output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
