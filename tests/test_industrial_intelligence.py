import pandas as pd
import pytest

from app.services.industrial_intelligence_service import (
    validate_industrial_csv,
)


def create_csv(tmp_path, data):
    path = tmp_path / "industrial_test.csv"
    pd.DataFrame(data).to_csv(path, index=False)
    return path


def test_engine_completes_basic_analysis(tmp_path):
    path = create_csv(tmp_path, {
        "Voltage": [220, 221, 219, 222, 220],
        "Current": [10, 11, 12, 10, 11],
    })

    result = validate_industrial_csv(path)

    assert result["validation_status"] == "completed"
    assert result["analysis_scope"]["analyzed_rows"] == 5
    assert "alerts" in result


def test_engine_detects_engineering_limit_violation(tmp_path):
    path = create_csv(tmp_path, {
        "Voltage": [220, 221, 260, 222, 220],
    })

    result = validate_industrial_csv(
        path,
        {"engineering_limits": {"Voltage": {"min": 200, "max": 240}}},
    )

    assert any(
        alert["category"] == "engineering_limit"
        for alert in result["alerts"]
    )


def test_engine_detects_flatline(tmp_path):
    path = create_csv(tmp_path, {
        "Current": [10, 10, 10, 10, 10, 12, 13],
    })

    result = validate_industrial_csv(
        path,
        {"flatline_min_run": 5},
    )

    assert any(
        alert["category"] == "flatline"
        for alert in result["alerts"]
    )


def test_engine_detects_statistical_spike(tmp_path):
    path = create_csv(tmp_path, {
        "Temperature": [20, 21, 20, 19, 20, 21, 20, 100],
    })

    result = validate_industrial_csv(
        path,
        {"spike_z_threshold": 3},
    )

    assert any(
        alert["category"] == "statistical_spike"
        for alert in result["alerts"]
    )


def test_engine_detects_timestamp_gap(tmp_path):
    path = create_csv(tmp_path, {
        "Timestamp": [
            "2026-01-01 10:00:00",
            "2026-01-01 10:01:00",
            "2026-01-01 10:02:00",
            "2026-01-01 10:10:00",
        ],
        "Voltage": [220, 221, 219, 222],
    })

    result = validate_industrial_csv(path)

    assert result["timestamp_analysis"]["column"] == "Timestamp"
    assert result["timestamp_analysis"]["interval_gaps"] >= 1


def test_engine_rejects_empty_csv(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("")

    with pytest.raises(ValueError):
        validate_industrial_csv(path)


def test_engine_rejects_invalid_spike_threshold(tmp_path):
    path = create_csv(tmp_path, {"Voltage": [220, 221, 219]})

    with pytest.raises(ValueError):
        validate_industrial_csv(
            path,
            {"spike_z_threshold": -1},
        )


def test_engine_excludes_pass_fail_target_from_sensors(tmp_path):
    path = create_csv(tmp_path, {
        "Voltage": [220, 221, 219, 222, 220],
        "Pass/Fail": [-1, -1, 1, -1, 1],
    })

    result = validate_industrial_csv(path)

    assert result["dataset_intelligence"]["target_columns_excluded"] == [
        "Pass/Fail"
    ]
    assert "Pass/Fail" not in [
        sensor["column"] for sensor in result["sensors"]
    ]


def test_engine_supports_configured_target_column(tmp_path):
    path = create_csv(tmp_path, {
        "Voltage": [220, 221, 219, 222, 220],
        "MachineOutcome": [0, 1, 0, 1, 0],
    })

    result = validate_industrial_csv(
        path,
        {"target_columns": ["MachineOutcome"]},
    )

    assert result["dataset_intelligence"]["target_columns_excluded"] == [
        "MachineOutcome"
    ]
    assert "MachineOutcome" not in [
        sensor["column"] for sensor in result["sensors"]
    ]


def test_engine_does_not_exclude_binary_sensor_automatically(tmp_path):
    path = create_csv(tmp_path, {
        "SwitchStatus": [0, 1, 0, 1, 0],
    })

    result = validate_industrial_csv(path)

    assert result["dataset_intelligence"]["target_columns_excluded"] == []
    assert result["sensors"][0]["column"] == "SwitchStatus"
