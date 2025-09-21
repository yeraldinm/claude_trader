#!/usr/bin/env python3
"""Test runner script for the autonomous trading system."""

import subprocess
import sys
import argparse
from pathlib import Path


def run_tests(test_type: str = "all", verbose: bool = False, coverage: bool = False):
    """Run tests with specified configuration."""

    # Base pytest command
    cmd = [sys.executable, "-m", "pytest"]

    # Add test type filter
    if test_type == "unit":
        cmd.extend(["-m", "unit"])
    elif test_type == "integration":
        cmd.extend(["-m", "integration"])
    elif test_type == "all":
        pass  # Run all tests
    else:
        print(f"Unknown test type: {test_type}")
        return 1

    # Add verbosity
    if verbose:
        cmd.append("-v")
    else:
        cmd.append("-q")

    # Add coverage
    if coverage:
        cmd.extend(["--cov=src", "--cov-report=html", "--cov-report=term-missing"])

    # Add other options
    cmd.extend([
        "--tb=short",
        "--strict-markers",
        "--disable-warnings",
        "--color=yes"
    ])

    print(f"Running {test_type} tests...")
    print(f"Command: {' '.join(cmd)}")
    print("-" * 50)

    try:
        result = subprocess.run(cmd, cwd=Path(__file__).parent.parent)
        return result.returncode
    except KeyboardInterrupt:
        print("\nTest run interrupted by user")
        return 130
    except Exception as e:
        print(f"Error running tests: {e}")
        return 1


def run_specific_test(test_file: str, verbose: bool = False):
    """Run a specific test file."""

    cmd = [sys.executable, "-m", "pytest", test_file]

    if verbose:
        cmd.append("-v")
    else:
        cmd.append("-q")

    cmd.extend(["--tb=short", "--color=yes"])

    print(f"Running test file: {test_file}")
    print("-" * 50)

    try:
        result = subprocess.run(cmd, cwd=Path(__file__).parent.parent)
        return result.returncode
    except Exception as e:
        print(f"Error running test file: {e}")
        return 1


def main():
    """Main test runner function."""

    parser = argparse.ArgumentParser(description="Run tests for the autonomous trading system")
    parser.add_argument(
        "--type",
        choices=["unit", "integration", "all"],
        default="all",
        help="Type of tests to run"
    )
    parser.add_argument(
        "--file",
        help="Specific test file to run"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Verbose output"
    )
    parser.add_argument(
        "--coverage",
        action="store_true",
        help="Generate coverage report"
    )

    args = parser.parse_args()

    if args.file:
        # Run specific test file
        return run_specific_test(args.file, args.verbose)
    else:
        # Run test suite
        return run_tests(args.type, args.verbose, args.coverage)


if __name__ == "__main__":
    sys.exit(main())
