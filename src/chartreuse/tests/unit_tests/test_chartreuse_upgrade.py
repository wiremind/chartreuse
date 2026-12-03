import pytest
from pytest_mock.plugin import MockerFixture

import chartreuse.chartreuse_upgrade

from ..conftest import configure_os_environ_mock
from .conftest import configure_chartreuse_mock


def test_chartreuse_upgrade_detected_migration_enabled_stop_pods(
    mocker: MockerFixture,
) -> None:
    """
    Test that chartreuse_upgrades stop pods in case of detected migration.
    """
    configure_chartreuse_mock(mocker=mocker, is_migration_needed=True)
    mocked_stop_pods = mocker.patch("chartreuse.kubernetes_helper.KubernetesDeploymentManager.stop_pods")
    mocker.patch("chartreuse.kubernetes_helper.KubernetesDeploymentManager.start_pods")
    mocker.patch("chartreuse.chartreuse_upgrade.get_version", return_value="5.0.0")
    configure_os_environ_mock(mocker=mocker, additional_environment={"HELM_CHART_APP_VERSION": "5.0.0"})

    chartreuse.chartreuse_upgrade.main()
    mocked_stop_pods.assert_called()


def test_chartreuse_upgrade_detected_migration_disabled_stop_pods(
    mocker: MockerFixture,
) -> None:
    """
    Test that chartreuse_upgrades does not stop pods in case of detected migration but we disallow stop-pods.
    """
    configure_chartreuse_mock(mocker=mocker, is_migration_needed=True)
    mocked_stop_pods = mocker.patch("chartreuse.kubernetes_helper.KubernetesDeploymentManager.stop_pods")
    mocker.patch("chartreuse.kubernetes_helper.KubernetesDeploymentManager.start_pods")
    mocker.patch("chartreuse.chartreuse_upgrade.get_version", return_value="5.0.0")
    configure_os_environ_mock(
        mocker=mocker,
        additional_environment={"CHARTREUSE_ENABLE_STOP_PODS": "", "HELM_CHART_APP_VERSION": "5.0.0"},
    )

    chartreuse.chartreuse_upgrade.main()
    mocked_stop_pods.assert_not_called()


def test_chartreuse_upgrade_no_migration_disabled_stop_pods(
    mocker: MockerFixture,
) -> None:
    """
    Test that chartreuse_upgrades does NOT stop pods in case of migration not needed.
    """
    configure_chartreuse_mock(mocker=mocker, is_migration_needed=False)
    mocked_stop_pods = mocker.patch("chartreuse.kubernetes_helper.KubernetesDeploymentManager.stop_pods")
    mocker.patch("chartreuse.kubernetes_helper.KubernetesDeploymentManager.start_pods")
    mocker.patch("chartreuse.chartreuse_upgrade.get_version", return_value="5.0.0")
    configure_os_environ_mock(mocker=mocker, additional_environment={"HELM_CHART_APP_VERSION": "5.0.0"})

    chartreuse.chartreuse_upgrade.main()
    mocked_stop_pods.assert_not_called()


@pytest.mark.parametrize(
    "helm_chart_version, package_version, should_raise",
    [
        (None, "1.2.3", True),
        ("", "1.2.9", True),
        ("1.2.4", "1.2.4", False),
        ("1.2.9", "1.2.7", False),
        ("1.2.1", "1.2.9", False),
        ("1.32.1", "1.32.21-dev", False),
        ("1.32.1", "1.32.21-dev.12", False),
        ("12.32.1", "12.32.33.dev.yes.we.can", False),
        ("2.0.0", "", True),
        ("2.0.0", "2.2.3", False),
        ("2.2.0", "1.8.5", True),
        ("2.0", "2.0.3.344", False),
        ("2.0.", "2.0.3.344", False),
        ("2.0.", "2.0", False),
        ("2", "2.0", False),
        ("2", "2.0.0", False),
        ("3.0.0", "2.9.9", True),
    ],
)
def test_chartreuse_upgrade_compatibility_check(
    mocker: MockerFixture,
    helm_chart_version: str | None,
    package_version: str,
    should_raise: bool,
) -> None:
    """
    Test that chartreuse_upgrade deals as expected with compatibility with the package version and the
    Helm Chart version.
    """
    mocker.patch("chartreuse.chartreuse_upgrade.get_version", return_value=package_version)
    additional_environment = {"HELM_CHART_APP_VERSION": helm_chart_version} if helm_chart_version is not None else {}
    configure_os_environ_mock(mocker=mocker, additional_environment=additional_environment)
    configure_chartreuse_mock(mocker=mocker, is_migration_needed=False)

    if should_raise:
        with pytest.raises(ValueError) as excinfo:
            chartreuse.chartreuse_upgrade.main()
            assert "ABORTING!" in str(excinfo.value)
    else:
        chartreuse.chartreuse_upgrade.main()


def test_chartreuse_upgrade_failed_migration_keeps_pods_stopped(
    mocker: MockerFixture, caplog: pytest.LogCaptureFixture
) -> None:
    """
    Test that a failed migration does not start the stopped pods, logs them and raises.
    """
    configure_chartreuse_mock(mocker=mocker, is_migration_needed=True)
    mocker.patch("chartreuse.chartreuse.Chartreuse.upgrade", side_effect=RuntimeError("migration failed"))
    mocker.patch("chartreuse.kubernetes_helper.KubernetesDeploymentManager.stop_pods", return_value=["api", "worker"])
    mocked_start_pods = mocker.patch("chartreuse.kubernetes_helper.KubernetesDeploymentManager.start_pods")
    mocker.patch("chartreuse.chartreuse_upgrade.get_version", return_value="5.0.0")
    configure_os_environ_mock(mocker=mocker, additional_environment={"HELM_CHART_APP_VERSION": "5.0.0"})

    with pytest.raises(RuntimeError, match="migration failed"):
        chartreuse.chartreuse_upgrade.main()
    mocked_start_pods.assert_not_called()
    assert "These Deployments stay stopped: api, worker." in caplog.text


def test_chartreuse_upgrade_failed_stop_restores_pods(mocker: MockerFixture) -> None:
    """
    Test that a failed stop restores the pods, skips the migration and raises the stop error.
    """
    configure_chartreuse_mock(mocker=mocker, is_migration_needed=True)
    mocked_upgrade = mocker.patch("chartreuse.chartreuse.Chartreuse.upgrade")
    mocker.patch(
        "chartreuse.kubernetes_helper.KubernetesDeploymentManager.stop_pods", side_effect=RuntimeError("stop failed")
    )
    mocked_restore = mocker.patch("chartreuse.kubernetes_helper.KubernetesDeploymentManager.restore_stopped_pods")
    mocker.patch("chartreuse.chartreuse_upgrade.get_version", return_value="5.0.0")
    configure_os_environ_mock(mocker=mocker, additional_environment={"HELM_CHART_APP_VERSION": "5.0.0"})

    with pytest.raises(RuntimeError, match="stop failed"):
        chartreuse.chartreuse_upgrade.main()
    mocked_restore.assert_called_once_with()
    mocked_upgrade.assert_not_called()


def test_chartreuse_upgrade_failed_stop_and_restore_raises_the_stop_error(
    mocker: MockerFixture, caplog: pytest.LogCaptureFixture
) -> None:
    """
    Test that, when the restore fails too, chartreuse logs it and raises the stop error.
    """
    configure_chartreuse_mock(mocker=mocker, is_migration_needed=True)
    mocker.patch(
        "chartreuse.kubernetes_helper.KubernetesDeploymentManager.stop_pods", side_effect=RuntimeError("stop failed")
    )
    mocker.patch(
        "chartreuse.kubernetes_helper.KubernetesDeploymentManager.restore_stopped_pods",
        side_effect=RuntimeError("restore failed"),
    )
    mocker.patch("chartreuse.chartreuse_upgrade.get_version", return_value="5.0.0")
    configure_os_environ_mock(mocker=mocker, additional_environment={"HELM_CHART_APP_VERSION": "5.0.0"})

    with pytest.raises(RuntimeError, match="stop failed"):
        chartreuse.chartreuse_upgrade.main()
    assert "run 'chartreuse-restore' MANUALLY" in caplog.text
    assert "restore failed" in caplog.text
