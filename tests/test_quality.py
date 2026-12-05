import pytest

from app.services.dataset_analysis_service import analyze_csv


def test_quality_dimensions_and_anomaly_detection(tmp_path):
    csv_file = tmp_path / "industrial.csv"
    csv_file.write_text(
        "temperature,status\n"
        "10,OK\n"
        "11,OK\n"
        "12,OK\n"
        "13, OK \n"
        "1000,FAIL\n",
        encoding="utf-8",
    )

    result = analyze_csv(csv_file)

    assert result["analysis_status"] == "completed"
    assert result["analysis_version"] == "3.0"

    dimensions = result["quality_dimensions"]

    assert dimensions["completeness"]["score"] == 100.0
    assert dimensions["uniqueness"]["score"] == 100.0
    assert dimensions["validity"]["score"] == 100.0
    assert dimensions["consistency"]["score"] == 90.0

    assert result["overview"]["anomaly_count"] >= 1
    assert result["overview"]["quality_score"] == 97.5


def test_missing_values_and_duplicate_rows(tmp_path):
    csv_file = tmp_path / "quality.csv"
    csv_file.write_text(
        "sensor,status\n"
        "1,OK\n"
        "1,OK\n"
        ",FAIL\n",
        encoding="utf-8",
    )

    result = analyze_csv(csv_file)

    assert result["overview"]["rows"] == 3
    assert result["overview"]["missing_cells"] == 1
    assert result["overview"]["duplicate_rows"] == 1

    dimensions = result["quality_dimensions"]

    assert dimensions["completeness"]["score"] == pytest.approx(83.33, abs=0.01)
    assert dimensions["uniqueness"]["score"] == pytest.approx(66.67, abs=0.01)
    assert result["overview"]["quality_score"] == pytest.approx(88.33, abs=0.01)


def test_validity_is_not_applicable_without_numeric_columns(tmp_path):
    csv_file = tmp_path / "text_only.csv"
    csv_file.write_text(
        "machine_status\n"
        "RUNNING\n"
        "STOPPED\n"
        "RUNNING\n",
        encoding="utf-8",
    )

    result = analyze_csv(csv_file)

    dimensions = result["quality_dimensions"]

    assert dimensions["validity"]["score"] is None
    assert dimensions["validity"]["applicable"] is False
    assert dimensions["validity"]["weight"] == 0

    applicable_weight = sum(
        item["weight"]
        for item in dimensions.values()
        if item["applicable"]
    )

    assert applicable_weight == pytest.approx(100.0)
    assert result["overview"]["quality_score"] is not None


def test_mixed_numeric_and_text_values_are_counted(tmp_path):
    csv_file = tmp_path / "mixed.csv"
    csv_file.write_text(
        "sensor_reading\n"
        "10\n"
        "invalid\n"
        "20\n",
        encoding="utf-8",
    )

    result = analyze_csv(csv_file)

    assert result["quality_metrics"]["inconsistent_values"] == 1
    assert result["columns"][0]["quality_issues"]
    assert result["overview"]["quality_score"] is not None


def test_original_csv_is_not_modified(tmp_path):
    csv_file = tmp_path / "original.csv"
    original = b"sensor,status\n10,OK\n20,FAIL\n"
    csv_file.write_bytes(original)

    analyze_csv(csv_file)

    assert csv_file.read_bytes() == original


def test_empty_csv_raises_error(tmp_path):
    csv_file = tmp_path / "empty.csv"
    csv_file.write_text("", encoding="utf-8")

    with pytest.raises(ValueError, match="empty"):
        analyze_csv(csv_file)


def test_analysis_scope_for_small_dataset(tmp_path):
    csv_file = tmp_path / "small.csv"
    csv_file.write_text(
        "sensor\n"
        "10\n"
        "20\n"
        "30\n",
        encoding="utf-8",
    )

    result = analyze_csv(csv_file)

    assert result["analysis_scope"]["analyzed_rows"] == 3
    assert result["analysis_scope"]["is_sampled"] is False
    assert len(result["preview"]) == 3


def test_duplicate_column_names_do_not_crash(tmp_path):
    csv_file = tmp_path / "duplicate_columns.csv"
    csv_file.write_text(
        "sensor,sensor\n"
        "10,20\n"
        "11,21\n",
        encoding="utf-8",
    )

    result = analyze_csv(csv_file)

    assert result["overview"]["columns"] == 2
    assert len(result["columns"]) == 2
