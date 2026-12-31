"""Command line entry point."""

import argparse


def build_parser() -> argparse.ArgumentParser:
    return argparse.ArgumentParser(
        prog="bugfix", description="Fix failing Python tests in a sandbox."
    )


def main(argv: list[str] | None = None) -> int:
    build_parser().parse_args(argv)
    return 0
