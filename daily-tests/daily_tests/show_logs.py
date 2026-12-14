#!/usr/bin/env python3
import os
import re
import shutil
import sys

from datetime import date, timedelta
from pathlib import Path

DAILY_REPORTS_DIR = Path("/var/ci-scripts/daily_reports_dir/")
DAILY_SCL_TESTS_DIR = Path("/var/ci-scripts/daily_scl_tests/")

TEST_CASES = {
    # Format is test for OS and king of test, what TMT Plan is used and MSG to mail
    ("c10s", "nightly/nightly-c10s"),
    ("fedora", "nightly/nightly-fedora"),
    ("c9s", "nightly/nightly-c9s"),
    ("rhel8", "nightly/nightly-rhel8"),
    ("rhel9", "nightly/nightly-rhel9"),
    ("rhel10", "nightly/nightly-rhel10"),
}


class PVCWatcherReport:
    def __init__(self):
        self.cwd = os.getcwd()
        self.date = date.today().strftime("%Y-%m-%d")
        self.reports_dir = DAILY_REPORTS_DIR / self.date
        self.scl_tests_dir = DAILY_SCL_TESTS_DIR / self.date
        self.old_month_threshold = (date.today().replace(day=1) - timedelta(days=1)).replace(day=1)

    def delete_old_months(self):
        """Delete directories with dates older than the previous month (YYYY-MM minus one).

        Directories are named YYYY-MM-DD. Everything from the previous month and
        the current month is kept; anything older is removed.
        """
        for base_dir in (DAILY_REPORTS_DIR, DAILY_SCL_TESTS_DIR):
            if not base_dir.is_dir():
                continue
            for item in base_dir.iterdir():
                if not item.is_dir():
                    continue
                match = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", item.name)
                if not match:
                    print(f"Skipping {item}: not a YYYY-MM-DD directory.")
                    continue
                item_date = date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
                if item_date < self.old_month_threshold:
                    print(f"Deleting old directory {item} (older than previous month).")
                    shutil.rmtree(item, ignore_errors=True)

    def iter_results_in_directory(self):
        success_tmt_plans = []
        failed_tmt_plans = []
        running_tmt_plans = []
        failed_container_tests = []
        print("Show status of all TMT/FMF plans:")

        if self.scl_tests_dir.is_dir():
            for item in self.scl_tests_dir.iterdir():
                if not item.is_dir():
                    continue
                if (self.scl_tests_dir / item.name / "tmt_running").exists():
                    running_tmt_plans.append(item.name)
        if self.reports_dir.is_dir():
            for item in self.reports_dir.iterdir():
                item_dir = self.reports_dir / item.name
                print(f"Going throw {item_dir}")
                if not item_dir.is_dir():
                    print(f"This directory {item_dir} does not exist, skipping it.")
                    continue
                if (item_dir / "tmt_success").exists():
                    print(f"TMT plan {item.name} is successful.")
                    success_tmt_plans.append(item.name)
                else:
                    print(f"TMT plan {item.name} is failed.")
                    failed_tmt_plans.append(item.name)
                failed_container_tests.extend(self.return_failed_tests(item_dir, item))
        if running_tmt_plans:
            print("Running TMT plans that are not finished yet:")
            print("\n".join(running_tmt_plans))
        if success_tmt_plans:
            print(f"Success TMT plans in {self.reports_dir} are:")
            print("\n".join(success_tmt_plans))
        if failed_tmt_plans:
            print(f"Failed TMT plans in {self.reports_dir} are:")
            print("\n".join(failed_tmt_plans))
        if failed_container_tests:
            print("Failed container tests are:")
            for x in failed_container_tests:
                if x:
                    print(f"{x}\n")

    def return_failed_tests(self, directory, item) -> list:
        dir_path = directory / "results"
        print(f"Looking for failed tests in directory: {dir_path}")
        return list(dir_path.rglob("*.log"))

    def show_all_available_tests(self):
        print("All previous available tests are:")
        if not DAILY_REPORTS_DIR.is_dir():
            print(f"The directory {DAILY_REPORTS_DIR} does not exist.")
            return
        for item in DAILY_REPORTS_DIR.iterdir():
            if item.is_dir():
                print(item.name)

    def print_report(self):
        print(f"Summary ({self.date}) of daily SCL tests reports:")
        if not self.reports_dir.is_dir():
            print(
                f"The directory {self.reports_dir} does not exist. Tests were not finished yet."
            )
        else:
            print(f"Summary of results reports directory {self.reports_dir}:")
            self.iter_results_in_directory()


def main():
    dgr = PVCWatcherReport()
    dgr.delete_old_months()
    dgr.show_all_available_tests()
    dgr.print_report()
    return 0


if __name__ == "__main__":
    sys.exit(main())
