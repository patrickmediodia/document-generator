"""Handles one document after another."""

from converter_service import ending


def main() -> None:
    """Starts with no other process running."""
    ending.end_all_others()


if __name__ == "__main__":
    main()
