from pathlib import Path
import math

import numpy as np
import pandas as pd


MAX_ROWS = 50_000
MAX_ALERTS = 1_000


def _add_alert(alerts, category, severity, column, row, value, message):
    if len(alerts) >= MAX_ALERTS:
        return

    alerts.append({
        "category": category,
        "severity": severity,
        "column": column,
        "row": row,
        "value": value,
        "message": message,
    })


def _safe_number(value):
    if pd.isna(value):
        return None

    value = float(value)
    return value if math.isfinite(value) else None


def _find_timestamp_column(columns):
    preferred = (
        "timestamp", "datetime", "date_time",
        "time_stamp", "date", "time"
    )

    for column in columns:
        normalized = str(column).strip().lower()
        if normalized in preferred:
            return column

    return None


TARGET_COLUMN_NAMES = {
    "target",
    "label",
    "class",
    "pass/fail",
    "pass_fail",
    "passfail",
    "outcome",
}


def _find_target_column_indices(columns, configured=None):
    configured = configured or []

    if not isinstance(configured, list):
        raise ValueError("Target columns must be provided as a list.")

    available_names = {str(column) for column in columns}
    missing = [name for name in configured if name not in available_names]

    if missing:
        raise ValueError(
            f"Configured target columns were not found: {missing}"
        )

    indices = []

    for index, column in enumerate(columns):
        name = str(column).strip()
        normalized = name.lower()

        if normalized in TARGET_COLUMN_NAMES or name in configured:
            indices.append(index)

    return indices

def validate_industrial_csv(
    file_path: Path,
    config: dict | None = None,
) -> dict:
    """
    Validate industrial sensor CSV data.

    Engineering limits must be explicitly configured.
    Statistical anomalies are review indicators, not fault diagnoses.
    """

    file_path = Path(file_path)
    config = config or {}

    if not file_path.is_file():
        raise FileNotFoundError("Dataset file was not found.")

    try:
        df = pd.read_csv(
            file_path,
            nrows=MAX_ROWS + 1,
            low_memory=False,
        )
    except pd.errors.EmptyDataError:
        raise ValueError("The CSV file is empty.")
    except (pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise ValueError(f"Unable to parse CSV file: {exc}")

    if len(df.columns) == 0:
        raise ValueError("The CSV file contains no columns.")

    sampled = len(df) > MAX_ROWS
    df = df.head(MAX_ROWS).copy()

    alerts = []
    sensor_summary = []

    target_column_indices = set(
        _find_target_column_indices(
            df.columns,
            config.get("target_columns", []),
        )
    )

    excluded_target_columns = [
        str(df.columns[index])
        for index in sorted(target_column_indices)
    ]

    engineering_limits = config.get("engineering_limits", {})
    flatline_min_run = max(3, int(config.get("flatline_min_run", 5)))
    spike_threshold = float(config.get("spike_z_threshold", 6.0))

    if spike_threshold <= 0 or not math.isfinite(spike_threshold):
        raise ValueError("Spike threshold must be a positive finite number.")

    if not isinstance(engineering_limits, dict):
        raise ValueError("Engineering limits must be a dictionary.")

    for index, name in enumerate(df.columns):
        if index in target_column_indices:
            continue

        series = df.iloc[:, index]
        numeric = pd.to_numeric(series, errors="coerce")
        finite_mask = pd.Series(
            np.isfinite(numeric.to_numpy(dtype=float, na_value=np.nan)),
            index=series.index,
        )
        numeric = numeric.where(finite_mask)
        numeric_count = int(numeric.notna().sum())

        if numeric_count == 0:
            continue

        column_name = str(name)
        valid_values = numeric.dropna()
        limits = engineering_limits.get(column_name)

        sensor_alerts = 0

        # Explicit engineering operating limits.
        if limits is not None:
            if not isinstance(limits, dict):
                raise ValueError(
                    f"Limits for {column_name} must be a dictionary."
                )

            minimum = limits.get("min")
            maximum = limits.get("max")

            if minimum is not None and maximum is not None:
                if float(minimum) > float(maximum):
                    raise ValueError(
                        f"Minimum limit exceeds maximum for {column_name}."
                    )

            for row_index, value in numeric.items():
                if pd.isna(value):
                    continue

                outside = (
                    (minimum is not None and value < float(minimum))
                    or
                    (maximum is not None and value > float(maximum))
                )

                if outside:
                    _add_alert(
                        alerts,
                        "engineering_limit",
                        "high",
                        column_name,
                        int(row_index) + 2,
                        _safe_number(value),
                        "Reading is outside the configured engineering limits.",
                    )
                    sensor_alerts += 1

        # Consecutive repeated readings (flatline detection).
        values = numeric.to_numpy(dtype=float)
        run_start = None
        run_length = 0

        for position, value in enumerate(values):
            if not np.isfinite(value):
                if run_length >= flatline_min_run:
                    _add_alert(
                        alerts, "flatline", "medium", column_name,
                        run_start + 2, _safe_number(values[run_start]),
                        f"Constant reading repeated for {run_length} rows.",
                    )
                    sensor_alerts += 1

                run_start = None
                run_length = 0
                continue

            if run_length and value == values[position - 1]:
                run_length += 1
            else:
                if run_length >= flatline_min_run:
                    _add_alert(
                        alerts, "flatline", "medium", column_name,
                        run_start + 2, _safe_number(values[run_start]),
                        f"Constant reading repeated for {run_length} rows.",
                    )
                    sensor_alerts += 1

                run_start = position
                run_length = 1

        if run_length >= flatline_min_run:
            _add_alert(
                alerts, "flatline", "medium", column_name,
                run_start + 2, _safe_number(values[run_start]),
                f"Constant reading repeated for {run_length} rows.",
            )
            sensor_alerts += 1

        # Robust statistical spike detection using MAD.
        median = float(valid_values.median())
        absolute_deviation = (valid_values - median).abs()
        mad = float(absolute_deviation.median())

        if mad > 0:
            modified_z = 0.6745 * absolute_deviation / mad
            spike_positions = modified_z[modified_z > spike_threshold]

            for row_index in spike_positions.index:
                _add_alert(
                    alerts,
                    "statistical_spike",
                    "medium",
                    column_name,
                    int(row_index) + 2,
                    _safe_number(numeric.loc[row_index]),
                    "Reading differs significantly from the robust median.",
                )
                sensor_alerts += 1

        sensor_summary.append({
            "column": column_name,
            "numeric_readings": numeric_count,
            "minimum": _safe_number(valid_values.min()),
            "maximum": _safe_number(valid_values.max()),
            "engineering_limits_configured": limits is not None,
            "alerts": sensor_alerts,
        })

    # Timestamp validation.
    timestamp_column = config.get("timestamp_column")
    if timestamp_column is None:
        timestamp_column = _find_timestamp_column(df.columns)

    timestamp_summary = {
        "column": timestamp_column,
        "valid_timestamps": 0,
        "missing_timestamps": 0,
        "interval_gaps": 0,
        "irregular_intervals": 0,
        "expected_interval_seconds": None,
    }

    if timestamp_column is not None:
        if timestamp_column not in df.columns:
            raise ValueError("Configured timestamp column was not found.")

        timestamps = pd.to_datetime(
            df[timestamp_column],
            errors="coerce",
            utc=True,
        )

        timestamp_summary["valid_timestamps"] = int(timestamps.notna().sum())
        timestamp_summary["missing_timestamps"] = int(timestamps.isna().sum())

        if timestamp_summary["missing_timestamps"]:
            for position in np.flatnonzero(timestamps.isna().to_numpy())[:100]:
                _add_alert(
                    alerts,
                    "missing_timestamp",
                    "medium",
                    str(timestamp_column),
                    int(position) + 2,
                    None,
                    "Timestamp is missing or cannot be parsed.",
                )

        valid_times = timestamps.dropna()
        intervals = valid_times.diff().dt.total_seconds()
        positive_intervals = intervals[intervals > 0]

        if len(positive_intervals):
            expected = float(positive_intervals.median())
            timestamp_summary["expected_interval_seconds"] = round(expected, 3)

            for row_index, interval in intervals.items():
                if pd.isna(interval) or interval <= 0:
                    if pd.notna(interval):
                        _add_alert(
                            alerts,
                            "irregular_timestamp",
                            "medium",
                            str(timestamp_column),
                            int(row_index) + 2,
                            float(interval),
                            "Timestamp is duplicated or out of chronological order.",
                        )
                        timestamp_summary["irregular_intervals"] += 1
                    continue

                if interval > expected * 1.5:
                    _add_alert(
                        alerts,
                        "timestamp_gap",
                        "high",
                        str(timestamp_column),
                        int(row_index) + 2,
                        float(interval),
                        "Time interval is longer than expected.",
                    )
                    timestamp_summary["interval_gaps"] += 1

                elif interval < expected * 0.5:
                    _add_alert(
                        alerts,
                        "irregular_timestamp",
                        "medium",
                        str(timestamp_column),
                        int(row_index) + 2,
                        float(interval),
                        "Time interval is shorter than expected.",
                    )
                    timestamp_summary["irregular_intervals"] += 1

    category_counts = {}

    for alert in alerts:
        category = alert["category"]
        category_counts[category] = category_counts.get(category, 0) + 1

    return {
        "validation_status": "completed",
        "validation_version": "2.0",
        "dataset_intelligence": {
            "target_columns_excluded": excluded_target_columns,
        },
        "analysis_scope": {
            "analyzed_rows": len(df),
            "row_limit": MAX_ROWS,
            "is_sampled": sampled,
        },
        "overview": {
            "columns_analyzed": len(sensor_summary),
            "total_alerts": sum(category_counts.values()),
            "alerts_truncated": sum(category_counts.values()) >= MAX_ALERTS,
            "category_counts": category_counts,
        },
        "timestamp_analysis": timestamp_summary,
        "sensors": sensor_summary,
        "alerts": alerts,
        "notice": (
            "Results cover the first 50,000 rows."
            if sampled
            else "Results cover all rows in this CSV."
        ),
    }
