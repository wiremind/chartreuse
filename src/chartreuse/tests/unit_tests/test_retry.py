import pytest
from pytest_mock import MockerFixture

from chartreuse.utils.retry import retry_with_backoff


@pytest.fixture
def sleeps(mocker: MockerFixture) -> list[float]:
    """A clock that only advances when the code sleeps. Returns the list of sleeps."""
    slept: list[float] = []
    mocker.patch("chartreuse.utils.retry.time.monotonic", side_effect=lambda: sum(slept))
    mocker.patch("chartreuse.utils.retry.time.sleep", side_effect=slept.append)
    return slept


def test_retry_succeeds_after_failures(mocker: MockerFixture, sleeps: list[float]) -> None:
    function = mocker.Mock(side_effect=[ConnectionError(), ConnectionError(), "ok"], __name__="function")

    assert retry_with_backoff((ConnectionError,))(function)() == "ok"
    assert sleeps == [2.0, 4.0]


def test_retry_raises_last_error_when_budget_is_spent(mocker: MockerFixture, sleeps: list[float]) -> None:
    function = mocker.Mock(side_effect=ConnectionError("down"), __name__="function")

    with pytest.raises(ConnectionError, match="down"):
        retry_with_backoff((ConnectionError,))(function)()
    # 2 + 4 + 8 + 16 + 11 * 30 = 360 seconds: the next retry would start after the budget.
    assert sleeps == [2.0, 4.0, 8.0, 16.0] + [30.0] * 11


def test_retry_ignores_other_exceptions(mocker: MockerFixture, sleeps: list[float]) -> None:
    function = mocker.Mock(side_effect=ValueError(), __name__="function")

    with pytest.raises(ValueError):
        retry_with_backoff((ConnectionError,))(function)()
    assert sleeps == []


def test_retry_raises_final_errors_at_once(mocker: MockerFixture, sleeps: list[float]) -> None:
    function = mocker.Mock(side_effect=ConnectionError("final"), __name__="function")

    with pytest.raises(ConnectionError, match="final"):
        retry_with_backoff((ConnectionError,), is_final=lambda e: str(e) == "final")(function)()
    assert sleeps == []
