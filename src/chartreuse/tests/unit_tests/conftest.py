import pytest
from pytest_mock.plugin import MockerFixture


@pytest.fixture
def sleeps(mocker: MockerFixture) -> list[float]:
    """A clock that only advances when the code sleeps. Returns the list of sleeps."""
    slept: list[float] = []
    mocker.patch("chartreuse.utils.retry.time.monotonic", side_effect=lambda: sum(slept))
    mocker.patch("chartreuse.utils.retry.time.sleep", side_effect=slept.append)
    return slept


# Note: Not a fixture
def configure_chartreuse_mock(mocker: MockerFixture, is_migration_needed: bool = True) -> None:
    mocker.patch("chartreuse.chartreuse_upgrade.Chartreuse.__init__", return_value=None)
    mocker.patch(
        "chartreuse.chartreuse_upgrade.Chartreuse.is_migration_needed",
        new_callable=mocker.PropertyMock,
        return_value=is_migration_needed,
        create=True,
    )
    mocker.patch("chartreuse.chartreuse_upgrade.Chartreuse.upgrade")
    mocker.patch(
        "chartreuse.kubernetes_helper._get_namespace_from_kube",
        return_value="foo",
    )
