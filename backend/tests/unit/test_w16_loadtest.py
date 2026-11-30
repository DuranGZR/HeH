import pytest
from scripts.loadtest import measure, summarize


def test_percentiles_sort_completion_order_and_reject_empty_samples() -> None:
    result = summarize([100.0, 3.0, 9.0, 2.0, 1.0])
    assert result["p50_ms"] <= result["p95_ms"] <= result["p99_ms"] <= result["max_ms"]
    assert result == summarize([1.0, 2.0, 3.0, 9.0, 100.0])
    with pytest.raises(ValueError):
        summarize([])


@pytest.mark.parametrize("count", [0, 15, 1001])
def test_load_generator_rejects_unbounded_work_before_starting_processes(count: int) -> None:
    with pytest.raises(ValueError):
        measure(None, count)
