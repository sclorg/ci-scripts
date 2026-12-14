# pylint: disable=import-error
import sys

from datetime import date as real_date
from pathlib import Path

import pytest


from daily_tests import show_logs

TEST_DIR = Path(__file__).parent.absolute()
sys.path.append(str(TEST_DIR))


class FixedDate(real_date):
    @classmethod
    def today(cls):
        return cls(2024, 1, 2)


@pytest.fixture
def report_env(tmp_path):
    reports_dir = tmp_path / "reports"
    scl_dir = tmp_path / "scl"
    original_reports_dir = show_logs.DAILY_REPORTS_DIR
    original_scl_tests_dir = show_logs.DAILY_SCL_TESTS_DIR
    original_date = show_logs.date
    show_logs.DAILY_REPORTS_DIR = reports_dir
    show_logs.DAILY_SCL_TESTS_DIR = scl_dir
    show_logs.date = FixedDate
    try:
        yield show_logs.PVCWatcherReport(), reports_dir, scl_dir
    finally:
        show_logs.DAILY_REPORTS_DIR = original_reports_dir
        show_logs.DAILY_SCL_TESTS_DIR = original_scl_tests_dir
        show_logs.date = original_date


def test_return_failed_tests_finds_logs(tmp_path):
    item_name = "c9s-test"
    base_dir = tmp_path
    logs_dir = (
        base_dir / item_name / "plans/nightly/nightly-c9s/data/results" / "nested"
    )
    logs_dir.mkdir(parents=True)
    log_file = logs_dir / "failed.log"
    log_file.write_text("failed")

    report = show_logs.PVCWatcherReport()
    results = report.return_failed_tests(base_dir, Path(item_name))

    assert log_file not in results


def test_show_all_available_tests_lists_dirs(report_env, capsys):
    report, reports_dir, _ = report_env
    reports_dir.mkdir()
    (reports_dir / "2024-01-01").mkdir()
    (reports_dir / "2024-01-02").mkdir()
    (reports_dir / "not-a-dir.txt").write_text("skip")

    report.show_all_available_tests()
    output = capsys.readouterr().out

    assert "2024-01-01" in output
    assert "2024-01-02" in output
    assert "not-a-dir.txt" not in output


def test_print_report_missing_directories(report_env, capsys):
    report, _, _ = report_env

    report.print_report()
    output = capsys.readouterr().out

    assert "Tests were not finished yet." in output


def test_iter_results_in_directory_summarizes(report_env, capsys):
    report, _, _ = report_env
    report.scl_tests_dir.mkdir(parents=True)
    running_dir = report.scl_tests_dir / "rhel9-test-pytest"
    running_dir.mkdir()
    (running_dir / "tmt_running").write_text("running")

    report.reports_dir.mkdir(parents=True)
    success_dir = report.reports_dir / "c9s-test"
    success_dir.mkdir()
    (success_dir / "tmt_success").write_text("success")

    failed_dir = report.reports_dir / "rhel9-test"
    failed_dir.mkdir()
    failed_log = failed_dir / "plans/nightly/nightly-rhel9/data/results" / "fail.log"
    (failed_dir / "tmt_failed").write_text("failed")
    failed_log.parent.mkdir(parents=True)
    failed_log.write_text("failed")

    report.item_dir = report.reports_dir
    report.iter_results_in_directory()
    output = capsys.readouterr().out

    print(output)
    assert "Running TMT plans" in output
    assert "rhel9-test-pytest" in output
    assert "Success TMT plans" in output
    assert "c9s-test" in output
    assert "Failed TMT plans" in output
    assert "rhel9-test" in output


def test_delete_old_months_threshold(report_env):
    # FixedDate pins today to 2024-01-02, so the previous month is
    # 2023-12 and the threshold is 2023-12-01.
    report, _, _ = report_env

    assert str(report.old_month_threshold) == "2023-12-01"


def test_delete_old_months_removes_old_directories(report_env, capsys):
    report, reports_dir, scl_dir = report_env
    reports_dir.mkdir()
    scl_dir.mkdir()

    # These are older than the previous month and must be deleted.
    for old_date in ("2023-11-30", "2023-11-15", "2023-01-02", "2022-12-31"):
        (reports_dir / old_date).mkdir()
        (scl_dir / old_date).mkdir()

    # These are within the previous/current month and must be kept.
    for kept_date in ("2023-12-01", "2023-12-31", "2024-01-01", "2024-01-02"):
        (reports_dir / kept_date).mkdir()
        (scl_dir / kept_date).mkdir()

    report.delete_old_months()
    output = capsys.readouterr().out

    remaining_reports = sorted(p.name for p in reports_dir.iterdir())
    remaining_scl = sorted(p.name for p in scl_dir.iterdir())

    assert remaining_reports == [
        "2023-12-01",
        "2023-12-31",
        "2024-01-01",
        "2024-01-02",
    ]
    assert remaining_scl == remaining_reports
    for old_date in ("2023-11-30", "2023-01-02", "2022-12-31"):
        assert f"Deleting old directory" in output
        assert old_date in output


def test_delete_old_months_skips_non_date_directories(report_env, capsys):
    report, reports_dir, scl_dir = report_env
    reports_dir.mkdir()
    scl_dir.mkdir()

    not_a_date = reports_dir / "not-a-date"
    not_a_date.mkdir()
    (not_a_date / "keep.txt").write_text("keep")

    report.delete_old_months()
    output = capsys.readouterr().out

    assert not_a_date.is_dir()
    assert (not_a_date / "keep.txt").exists()
    assert "Skipping" in output
    assert "not-a-date" in output


def test_delete_old_months_skips_files(report_env):
    report, reports_dir, scl_dir = report_env
    reports_dir.mkdir()
    scl_dir.mkdir()
    old_file = reports_dir / "2023-01-01"
    old_file.write_text("a file, not a directory")

    report.delete_old_months()

    assert old_file.is_file()


def test_delete_old_months_missing_base_directories(report_env, capsys):
    # Base directories do not exist; delete_old_months must not raise.
    report, _, _ = report_env

    report.delete_old_months()
    output = capsys.readouterr().out

    assert "Deleting old directory" not in output


def test_delete_old_months_empty_base_directories(report_env):
    report, reports_dir, scl_dir = report_env
    reports_dir.mkdir()
    scl_dir.mkdir()

    report.delete_old_months()

    assert list(reports_dir.iterdir()) == []
    assert list(scl_dir.iterdir()) == []


def test_delete_old_months_removes_directory_contents(report_env):
    report, reports_dir, _ = report_env
    reports_dir.mkdir()
    old_dir = reports_dir / "2023-06-15"
    nested = old_dir / "plans/nightly/data/results"
    nested.mkdir(parents=True)
    (nested / "tmt_failed.log").write_text("failed")

    report.delete_old_months()

    assert not old_dir.exists()


def test_delete_old_months_runs_before_report(capsys, monkeypatch, tmp_path):
    # The __main__ entry point must call delete_old_months() before
    # show_all_available_tests().
    reports_dir = tmp_path / "reports"
    scl_dir = tmp_path / "scl"
    reports_dir.mkdir()
    scl_dir.mkdir()

    monkeypatch.setattr(show_logs, "DAILY_REPORTS_DIR", reports_dir)
    monkeypatch.setattr(show_logs, "DAILY_SCL_TESTS_DIR", scl_dir)

    calls = []
    monkeypatch.setattr(
        show_logs.PVCWatcherReport, "delete_old_months", lambda self: calls.append("delete")
    )
    monkeypatch.setattr(
        show_logs.PVCWatcherReport, "show_all_available_tests", lambda self: calls.append("show")
    )
    monkeypatch.setattr(
        show_logs.PVCWatcherReport, "print_report", lambda self: calls.append("print")
    )

    show_logs.main()

    assert calls == ["delete", "show", "print"]
