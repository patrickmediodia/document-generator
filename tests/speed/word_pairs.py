"""Report one run of paired Word measurements."""

import math
import statistics

type Series = dict[str, list[float]]


def record(series: Series, values: list[int]) -> None:
    """Add a check and fill from the same trial to the per-image series."""
    check, fill, check_rss, fill_rss = values
    series.setdefault("check_ms", []).append(check / 1e6)
    series.setdefault("fill_ms", []).append(fill / 1e6)
    series.setdefault("combined_ms", []).append((check + fill) / 1e6)
    series.setdefault("check_KiB", []).append(check_rss)
    series.setdefault("fill_KiB", []).append(fill_rss)


def _stats(samples: list[float]) -> tuple[float, float]:
    rank = math.ceil(0.95 * len(samples))
    return statistics.median(samples), sorted(samples)[rank - 1]


def report(title: str, baseline: Series, candidate: Series) -> None:
    """Print the median and nearest-rank p95 for each side and paired wins."""
    for metric, old in baseline.items():
        new = candidate[metric]
        wins = sum(b < a for a, b in zip(old, new, strict=True))
        print(title, metric, *_stats(old), *_stats(new), wins)
