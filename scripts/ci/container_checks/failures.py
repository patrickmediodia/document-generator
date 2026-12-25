"""Says when a check fails or passes."""


class CheckError(Exception):
    """A check did not pass."""


def require(passed: object, problem: str) -> None:
    """Stops at a check that did not pass.

    Args:
        passed: Whether it passed.
        problem: What is wrong if it did not.

    Raises:
        CheckError: It did not pass.
    """
    if not passed:
        raise CheckError(problem)


def report(criterion: str, what: str) -> None:
    """Reports a check that passed."""
    print(f"ok   {criterion}: {what}", flush=True)
