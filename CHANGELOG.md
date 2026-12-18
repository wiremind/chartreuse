# Changelog

## v7.2.2 (2026-12-18)

### Upgrade
- When the pods do not start after a successful migration, the `chartreuse-upgrade` Job fails. The
  deployment fails too when it waits for the Job (Helm hook, Argo CD hook, or `--wait-for-jobs`).
  Run `chartreuse-restore` to start the Deployments that stay at 0 replicas and to resume their HPAs.
  A new deployment does this only when the chart renders the restore Job (`upgradeBeforeDeployment`
  and `restorePods`).
- With Argo CD and `upgradeBeforeDeployment: false`, the failed Job stops the sync before the
  application Deployments. Sync again, or run `chartreuse-restore`.
- When the Kubernetes API server is down, the start and the restore spend up to 2 minutes on each
  Deployment before they go to the next one. With 15 Deployments, the Job can run for about 30 minutes.
  Check that the timeout of the Job hook allows it.

### Fix
- The Kubernetes requests that use the backoff retry also retry a 409 Conflict: the start, the restore
  and the stop annotation. The scale up sends the `resourceVersion` of the Scale it reads. A 409 tells
  that the Deployment changed between the read and the patch. Each attempt reads the Scale again, so
  the next patch sends the new `resourceVersion`. In 7.2.1, a 409 stopped the restore at once, and the
  next Deployments stayed at 0 replicas with their HPAs paused.
- The start and the restore of the pods try every Deployment, then raise the first error. A Deployment
  that fails no longer leaves the next ones at 0 replicas with their HPAs paused. The failed Deployment
  keeps its `wiremind.io/stopped-by` annotation, so `chartreuse-restore` can find it. The log lists the
  Deployments that failed and the ones that succeeded.
- `alembic current` has 300 seconds for each attempt. It imports the `env.py` of the application,
  and 60 seconds were too short for a pod with a small CPU limit.

## v7.2.1 (2026-12-04)

### Fix
- The database checks before a migration (the table list and `alembic current`) retry with an
  exponential backoff: 2 seconds, doubled up to 30 seconds. No retry starts later than 6 minutes after
  the first attempt, so the checks survive a database outage of 5 minutes. These checks only read.
  A missing driver or a malformed URL fails at once. Other permanent errors, such as bad credentials,
  fail after about 6 minutes.
- Each attempt has a timeout: 10 seconds to connect to PostgreSQL (psycopg2 and psycopg), 60 seconds
  for `alembic current`.
- `alembic upgrade head` never retries: a DDL that is not transactional (ClickHouse) can stay half
  applied after a failure.
- When the migration fails, chartreuse logs the Deployments that stay stopped.
- When stopping the Deployments fails, chartreuse does not migrate and restores them like
  `chartreuse-restore`: it resumes the HPAs and scales the stopped Deployments still at 0 replicas.
- The Kubernetes requests that start the pods again retry with the same backoff, for 2 minutes at
  most: the Expected Deployment Scale list, the HPA resume, the Deployment read, the scale up and the
  annotation. They retry a 429, a 5xx or no answer from the API server. Any other answer fails at once.
  The requests that stop the pods keep one retry after 5 seconds.

## v7.2.0 (2026-11-04)

### Python
- Chartreuse supports Python 3.15. The CI tests Python 3.14 and 3.15.

## v7.1.1 (2026-10-20)

### Upgrade
Chartreuse no longer installs a database driver. Pick the extra that matches your SQLAlchemy version:

| Your project | Dependency | SQLAlchemy |
| --- | --- | --- |
| Stays on psycopg2 (no change) | `chartreuse[psycopg2]` | `<2.1` |
| Moves to psycopg 3 | `chartreuse[psycopg]` | `>=2.1` |

- With SQLAlchemy 2.1, a `postgresql://` URL needs psycopg 3. Pin `sqlalchemy<2.1` while you stay on psycopg2.
- To use psycopg 3 with SQLAlchemy 2.0, set `dialect: postgresql+psycopg` in the Chartreuse configuration.

### Python
- The minimum supported Python version is 3.14. Wiremind decommissions Python 3.13.

### Fix
- The compatibility check compares only the major version of the package and of the Helm Chart
  `appVersion`, not `major.minor`. A minor release keeps the Helm Chart contract. A chart upgrade within
  the same major no longer forces a backend upgrade, and a package upgrade no longer forces a chart
  upgrade.
- Chartreuse no longer depends on `psycopg2`. The project image provides the database driver.
  SQLAlchemy selects the driver from the dialect: `postgresql` means psycopg2 with SQLAlchemy 2.0
  and psycopg (3) with SQLAlchemy 2.1. See [Upgrade](#upgrade).
- The database URL is built with `sqlalchemy.engine.URL.create`. Special characters in the user or
  the password (`@`, `:`, `/`, `%`) no longer break the URL or the `alembic.ini` interpolation.

## v7.0.2 (2026-10-05)

### Fix
- `is_deployment_stopped` no longer counts a Pod in phase `Succeeded` (`Completed`) as a living
  replica. A Deployment holding one was never seen as stopped, so the migration waited until an
  operator deleted the Pod by hand. Terminal phases are now a real tuple, `("Failed", "Succeeded")`,
  instead of the string `("Failed")`, which made `not in` a substring test.

## v7.0.1 (2026-07-09)

### Fix
- Pause HPAs during migrations via `spec.behavior.scaleUp.selectPolicy: Disabled` instead of
  renaming their `scaleTargetRef` to a non-existent Deployment. The rename made the HPA emit
  `FailedGetScale` and turn ArgoCD applications **Degraded** for the whole migration window,
  and was reverted by any GitOps sync anyway. The pause keeps the HPA Healthy while forbidding
  scale-up; the pre-pause `spec.behavior` is saved in the `wiremind.io/pre-pause-scale-behavior`
  annotation and restored exactly on resume. Because a leftover pause is not cleaned up by
  GitOps (the field is invisible to ArgoCD), `start_pods()` and `restore_stopped_pods()` now
  resume HPAs unconditionally for every tracked Deployment. The old rename-repair path is kept
  for HPAs left broken by a pre-7.0.1 run (removal planned for 8.0).

## v7.0.0 (2026-07-08)

### BREAKING CHANGE
- Raise minimum supported Python version to 3.13.

### BREAKING CHANGE
- Drop the `wiremind-kubernetes` dependency (library being decommissioned): the subset
  chartreuse uses (`KubernetesDeploymentManager` with `stop_pods`/`start_pods`, kube config
  loading, `run_command`) now lives in `chartreuse.kubernetes_helper` and
  `chartreuse.utils.command`, depending only on the official `kubernetes` client.
  Library users importing chartreuse should not be affected unless they relied on chartreuse
  pulling in wiremind-kubernetes transitively.

### Feat
- New `chartreuse-restore` entrypoint, to run as a post-deployment (e.g. ArgoCD PostSync) hook
  when `CHARTREUSE_UPGRADE_BEFORE_DEPLOYMENT` is enabled. On that path `chartreuse-upgrade`
  skips `start_pods()` and relies on the following deployment to restore replicas, which never
  happens for HPA-managed Deployments (their chart omits `spec.replicas`, and an HPA whose
  target is at 0 replicas with `minReplicas >= 1` is ScalingDisabled): they stayed stranded at
  0 replicas after every migration. `stop_pods()` now marks every Deployment it stops with the
  `wiremind.io/stopped-by` annotation; the restore only touches Deployments still carrying it.

### Chore
- Validate runtime/tooling compatibility on Python 3.14.
- CI: pushing a SemVer `vX.Y.Z-dev.N` tag (from any branch) publishes the PEP 440 dev
  pre-release `X.Y.Z.devN` to PyPI, for validating changes on a canary environment before
  merging. Stable releases still require a published GitHub Release.

## v6.0.0 (2025-10-07)

### Feat
- add support for multi-database migration


## v5.0.0 (2025-05-05)
### BREAKING CHANGE
- Change minimum supported version of python: 3.11 (drop 3.7, 3.8, 3.9, 3.10)
### Chore
- chore(ci): upgrade requirements, test for python 3.11 & 3.12
### Feat
- add support for Clickhouse
### Fix
- remove usage of pkg_resources in favor of importlib


## v4.3.5 (2024-05-01)
### Chore
- tests: e2e: apply expecteddeploymentscales CRD from wiremind helm chart repository

## v4.3.4 (2023-11-23)
### Misc
- Make log clearer when PG is not ready for migrations.

## v4.3.3 (2023-07-13)
### Fixes
  - sql-alchemy: update deprecated functions

## v4.3.2 (2023-05-11)
### Fixes
  - Do not log almbic migrations log in clear

## v4.3.1 (2022-11-22)
### Fixes
- setup.py: do not pin major versions of alembic/psycopg2 dependencies.
- Upgrade recommended requirements.txt (actually only used for unit/e2e testing).

## v4.3.0 (2022-10-06)
### Feature
- Support Kube `HPAScaleToZero` feature gate, see [here](https://github.com/wiremind/wiremind-kubernetes/releases/tag/v7.0.0) for more details.

## v4.2.0 (2022-08-02)
### Feature
- Added an environment variable `CHARTREUSE_ALEMBIC_CONFIG_FILE_PATH` to customise alembic configuration file path

## v4.1.0 (2022-08-01)
### Feature
- Correctly add mypy support
- Added a basic .gitignore file for python projects
- Added an environment variable `CHARTREUSE_ALEMBIC_DIRECTORY_PATH` to customise alembic directory path

## v4.0.3 (2021-10-09)
### Fixes
- Test python 3.10 in CI.

## v4.0.2 (2021-10-08)
### Fixes
- fix: upgrade wiremind-kubernetes to ignore failed (like Evicted) Pods when stop-pods.

## v4.0.1 (2021-10-04)
### Fixes
- setup.py: require wiremind-kubernetes>=6.3.2 that itself requires kubernetes>=18.

# 4.0.0 (2021-10-01)
## Breaking Changes
- Drop eslembic support
- drop wiremind.fr CRD
## Fix
- Avoid logging the PG password when `sed`ing alembic.ini.
### Chore
- Open source

# 3.1.0 (2021-05-03)
## Feature
- Add support for PG clusters managed by postgres-operator (Patroni PG):
  - Wait for the PG cluster to be configured before running the migrations.
  - When Alembic run migrations against a Patroni PG, the owner Role should be set.

# 3.0.1 (2021-04-13)
## Fix
- ensure_safe_run: Support more sem versions.
- Upgrade dependencies

# 3.0.0 (2021-02-17)
## BREAKING CHANGE
- Check the compatibility between Chartreuse's python package version and Chartreuse's Helm Chart version. Raise if the versions are not compatible.
- helm-chart: Deprecate `.Values.runMigrationInPreDeployment`, use `.Values.upgradeBeforeDeployment` instead.
## Feature
- Make it possible to control the upgradeJobs execution order (via `.Values.upgradeJobWeight`) in the case of multiple Chartreuses running. The upgradeJobs will be executed in weighted order.
## Fixes
- Uses logger instead of print in eslembic_migration_helper and alembic_migration_helper.
- helm-chart: Add `.Chart.Name` to the Job name to be able to use Chartreuse chart multiple times on a umbrella chart
- `alembic.additionalParameters` will also be passed to `alembic current`

# 2.3.2 (2020-09-28)
## Fixes
- ensure_safe_run now allows running Chartreuse inside a Chart with a different patch version

# 2.3.1 (2020-09-28)
## Fixes
- Be less agressive even if this allows users to upgrade the package without upgrading the Chart.

# 2.3.0 (2020-09-21)
## Features
- Add the possibility to specify a priorityClassName for the pods chartreuse launches
- Check the compatibility between Chartreuse's package version and Chartreuse's Helm Chart version.
- Chartreuse now runs on Python >=3.7.0

# 2.2.1 (2020-06-08)
## Fix
- attribute error when ES upgrade/migration is not wanted.

# 2.2.0 (2020-06-04)
## Fix
- unify `.Values.runMigrationInPreDeployment` and `.Values.upgradeBeforeDeployment` with backward compatibility.
`.Values.runMigrationInPreDeployment` will be deprecated in the next major version.

# 2.1.0 (2020-05-15)
## Fix
- Add the appropriate roles to support interacting with wiremind.fr's EDSs. See wiremind-kubernetes==5.1.0's ChangeLog.

# 2.0.0 (2020-04-23)
## BREAKING CHANGES
- helm: move most alembic/eslembic parameters to eslembic and alembic prefix.
- Rename most environment variables used by chartreuse.
- Remove pre-deployment job that stop-pods before deployment, since helm 3 will re-start them anyway.
## Features
- Chartreuse: add a upgradeBeforeDeployment value allowing to move chartreuse migration to pre-deployment instead of post-deployment, false by default. Note that in such case, a deployment failure may cause new database schema version but old code to be on the environment (you may want to disable helmDefaults.atomic parameter in helmfile.yaml of your project)
- Chartreuse: Allow to keep pods started and not do stop-pods.
- alembic: allow to give additional parameters to alembic.
- eslembic: Split eslembic upgrade to eslembic upgrade and eslembic migrate as a post job
- eslembic: allow to enable eslembic upgrade through `eslembic.upgrade.enabled` value
- helm: Add `additionalEnvironmentVariables` parameter to inject envvars into Chartreuse Pods.
- helm: Add support for built-in secret.
- helm: delete all roles, serviceaccounts, secrets, configmap after success
- helm: delete post-rollback job that is useless with helm 3
- Upgrade to eslembic v6.x.x

# 1.1.0 (2020-03-10)
## Features
## Fixes:
- Set terminationGracePeriodSeconds: 0 in all jobs.

# 1.0.0 (2020-02-03)
Please note that python code and helm chart versions are now synchronized.
## BREAKING CHANGES
- Drop python 3.5.
## Features
- Add CHARTREUSE_ESLEMBIC_ENABLE_CLEAN environment variable to clean index (wiremind.chartreuse.eslembic.cleanIndex variable in helm).
- Upgrade eslembic to v5.0.1

# 0.9.3 (2019-12-22)
## Fixes
- Factor run_command helper, allowing to have live output printing.
- Helm chart: enable RBACs
