from pathlib import Path
import math

import numpy as np
import pandas as pd


MAX_ANALYSIS_ROWS = 50_000

BASE_WEIGHTS = {
    "completeness": 30,
    "uniqueness": 20,
    "validity": 25,
    "consistency": 25,
}


def _safe_value(value):
    """Convert pandas and NumPy values into JSON-safe values."""
    if value is None:
        return None

    if pd.isna(value):
        return None

    if isinstance(value, np.generic):
        value = value.item()

    if isinstance(value, float) and not math.isfinite(value):
        return None

    if isinstance(value, (str, int, float, bool)):
        return value

    return str(value)


def _score(valid_count, total_count):
    """Return a percentage or None when a dimension is not applicable."""
    if total_count <= 0:
        return None

    return round(
        max(0.0, min(100.0, valid_count / total_count * 100)),
        2
    )


def _build_quality_dimensions(scores):
    """Normalize weights across applicable quality dimensions."""
    applicable_weight = sum(
        BASE_WEIGHTS[name]
        for name, score in scores.items()
        if score is not None
    )

    dimensions = {}

    for name, base_weight in BASE_WEIGHTS.items():
        score = scores[name]

        effective_weight = (
            round(base_weight / applicable_weight * 100, 2)
            if score is not None and applicable_weight
            else 0.0
        )

        dimensions[name] = {
            "score": score,
            "weight": effective_weight,
            "base_weight": base_weight,
            "applicable": score is not None,
        }

    if not applicable_weight:
        overall_score = None
    else:
        overall_score = round(
            sum(
                scores[name] * dimensions[name]["weight"] / 100
                for name in BASE_WEIGHTS
                if scores[name] is not None
            ),
            2
        )

    return dimensions, overall_score


def analyze_csv(file_path: Path) -> dict:
    """
    Analyze an industrial CSV without modifying the original file.

    Analysis is limited to the first 50,000 data rows.
    Statistical outliers are indicators for review, not equipment fault
    diagnoses.
    """
    file_path = Path(file_path)

    if not file_path.is_file():
        raise FileNotFoundError("Dataset file was not found.")

    try:
        df = pd.read_csv(
            file_path,
            nrows=MAX_ANALYSIS_ROWS + 1,
            low_memory=False,
        )
    except pd.errors.EmptyDataError:
        raise ValueError("The CSV file is empty.")
    except (pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise ValueError(f"Unable to parse CSV file: {exc}")

    if len(df.columns) == 0:
        raise ValueError("The CSV file contains no columns.")

    is_sampled = len(df) > MAX_ANALYSIS_ROWS
    df = df.head(MAX_ANALYSIS_ROWS).copy()

    total_rows = len(df)
    total_columns = len(df.columns)
    total_cells = total_rows * total_columns

    missing = df.isna().sum()
    missing_cells = int(missing.sum())
    duplicate_count = int(df.duplicated().sum())

    columns = []

    numeric_observations = 0
    invalid_numeric_values = 0
    inconsistent_values = 0
    non_missing_values = 0
    anomaly_count = 0

    for index, name in enumerate(df.columns):
        # Use positional access to avoid duplicate-column label ambiguity.
        series = df.iloc[:, index]
        non_null = series.dropna()

        missing_count = int(series.isna().sum())
        missing_percent = (
            round(missing_count / total_rows * 100, 2)
            if total_rows
            else 0.0
        )

        column = {
            "name": str(name),
            "data_type": str(series.dtype),
            "missing_count": missing_count,
            "missing_percent": missing_percent,
            "unique_values": int(series.nunique(dropna=True)),
            "statistics": None,
            "quality_issues": [],
            "anomaly_count": 0,
        }

        non_missing_values += len(non_null)

        column_issue_count = 0

        if pd.api.types.is_numeric_dtype(series):
            numeric = pd.to_numeric(non_null, errors="coerce")
            values = numeric.to_numpy(dtype=float)
            finite_mask = np.isfinite(values)
            finite_values = numeric.iloc[
                np.flatnonzero(finite_mask)
            ]

            invalid_count = int((~finite_mask).sum())
            column_issue_count = invalid_count
            numeric_observations += len(numeric)
            invalid_numeric_values += invalid_count

            if invalid_count:
                column["quality_issues"].append(
                    f"{invalid_count} invalid numeric values"
                )

            if not finite_values.empty:
                q1 = float(finite_values.quantile(0.25))
                q3 = float(finite_values.quantile(0.75))
                iqr = q3 - q1

                if iqr > 0 and len(finite_values) >= 4:
                    lower = q1 - 1.5 * iqr
                    upper = q3 + 1.5 * iqr

                    outliers = (
                        (finite_values < lower)
                        | (finite_values > upper)
                    )

                    column["anomaly_count"] = int(outliers.sum())
                    anomaly_count += column["anomaly_count"]

                column["statistics"] = {
                    "minimum": _safe_value(finite_values.min()),
                    "maximum": _safe_value(finite_values.max()),
                    "mean": _safe_value(finite_values.mean()),
                    "median": _safe_value(finite_values.median()),
                }

        else:
            text_values = non_null.astype(str)

            whitespace_mask = text_values.ne(
                text_values.str.strip()
            )

            whitespace_count = int(whitespace_mask.sum())

            if whitespace_count:
                column["quality_issues"].append(
                    f"{whitespace_count} values contain extra whitespace"
                )

            numeric_conversion = pd.to_numeric(
                text_values,
                errors="coerce",
            )

            numeric_mask = numeric_conversion.notna()
            numeric_like = int(numeric_mask.sum())

            mixed_mask = pd.Series(
                False,
                index=text_values.index,
            )

            if 0 < numeric_like < len(text_values):
                # Count non-numeric values in mixed-representation columns.
                mixed_mask = ~numeric_mask

                column["quality_issues"].append(
                    f"Mixed numeric and non-numeric representations "
                    f"({int(mixed_mask.sum())} affected values)"
                )

            # Count affected rows once even if multiple issues overlap.
            affected_mask = whitespace_mask | mixed_mask
            affected_count = int(affected_mask.sum())
            inconsistent_values += affected_count
            column_issue_count = affected_count

        valid_cells = max(
            0,
            total_rows - missing_count - column_issue_count
        )
        column["quality_score"] = _score(valid_cells, total_rows)
        column["quality_issue_count"] = (
            missing_count + column_issue_count
        )

        columns.append(column)

    scores = {
        "completeness": _score(
            total_cells - missing_cells,
            total_cells,
        ),
        "uniqueness": _score(
            total_rows - duplicate_count,
            total_rows,
        ),
        "validity": _score(
            numeric_observations - invalid_numeric_values,
            numeric_observations,
        ),
        "consistency": _score(
            non_missing_values - inconsistent_values,
            non_missing_values,
        ),
    }

    dimensions, overall_score = _build_quality_dimensions(scores)

    recommendations = []

    if missing_cells:
        recommendations.append(
            "Investigate missing values and determine whether "
            "they require correction or an explicit missing-value label."
        )

    if duplicate_count:
        recommendations.append(
            "Review duplicate records before deciding whether "
            "they should be removed."
        )

    if invalid_numeric_values:
        recommendations.append(
            "Inspect invalid numeric readings and check sensor "
            "parsing, units and data collection."
        )

    if inconsistent_values:
        recommendations.append(
            "Standardize inconsistent text formatting and "
            "mixed data representations."
        )

    if anomaly_count:
        recommendations.append(
            "Review statistical outliers against equipment "
            "operating limits and maintenance records. "
            "These indicators do not confirm equipment faults."
        )

    if not recommendations:
        recommendations.append(
            "No basic data-quality issues were detected "
            "by the current validation checks."
        )

    if overall_score is None:
        recommendations.append(
            "An overall quality score could not be calculated "
            "because no quality dimensions were applicable."
        )

    preview = [
        {
            str(key): _safe_value(value)
            for key, value in row.items()
        }
        for row in df.head(10).to_dict(orient="records")
    ]

    return {
        "analysis_status": "completed",
        "analysis_version": "3.1",
        "analysis_scope": {
            "analyzed_rows": total_rows,
            "row_limit": MAX_ANALYSIS_ROWS,
            "is_sampled": is_sampled,
        },
        "overview": {
            "rows": total_rows,
            "columns": total_columns,
            "missing_cells": missing_cells,
            "duplicate_rows": duplicate_count,
            "quality_score": overall_score,
            "anomaly_count": anomaly_count,
        },
        "quality_dimensions": dimensions,
        "quality_metrics": {
            "invalid_numeric_values": invalid_numeric_values,
            "inconsistent_values": inconsistent_values,
            "numeric_observations": numeric_observations,
            "non_missing_values": non_missing_values,
        },
        "columns": columns,
        "recommendations": recommendations,
        "preview": preview,
        "notice": (
            "Analysis is limited to the first 50,000 rows. "
            "Quality metrics describe this analyzed sample."
            if is_sampled
            else "Analysis covers all rows in this CSV."
        ),
    }
