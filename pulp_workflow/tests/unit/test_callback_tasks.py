from unittest import mock

import pytest

from pulpcore.plugin.constants import TASK_STATES

from pulp_workflow.app import tasks as tasks_module
from pulp_workflow.app.models import (
    CALLBACK_TYPES,
    CallbackService,
    Workflow,
    WorkflowCallback,
    WorkflowRun,
    WorkflowRunCallback,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def service(tmp_path):
    script = tmp_path / "notify.sh"
    script.write_text("#!/bin/bash\n")
    script.chmod(0o755)
    return CallbackService.objects.create(name="cb", script=str(script))


@pytest.fixture
def workflow():
    return Workflow.objects.create(name="wf")


@pytest.fixture
def run(workflow):
    return WorkflowRun.objects.create(workflow=workflow, state=TASK_STATES.COMPLETED)


def test_dispatch_workflow_callbacks_locks_and_records_history(workflow, run, service):
    """run_callback holds shared locks on the workflow and service; history is denormalized."""
    wfcb = WorkflowCallback.objects.create(
        workflow=workflow, callback_service=service, callback_type=CALLBACK_TYPES.FINISHED
    )

    with mock.patch.object(tasks_module, "dispatch", return_value=None) as dispatch:
        tasks_module.dispatch_workflow_callbacks(run, TASK_STATES.COMPLETED)

    dispatch.assert_called_once()
    assert dispatch.call_args.kwargs["shared_resources"] == [workflow, service]
    run_cb = WorkflowRunCallback.objects.get(workflow_run=run)
    assert run_cb.workflow_callback == wfcb
    assert run_cb.callback_service == service
    assert run_cb.callback_type == CALLBACK_TYPES.FINISHED


def test_run_callback_skips_when_workflow_callback_deleted(run, service):
    """A callback detached after dispatch is skipped instead of failing the task."""
    with mock.patch.object(CallbackService, "run") as service_run:
        assert (
            tasks_module.run_callback("00000000-0000-0000-0000-000000000000", str(run.pk)) is None
        )

    service_run.assert_not_called()


def test_add_and_remove_workflow_callback_are_idempotent(workflow, service):
    args = (str(workflow.pk), str(service.pk), CALLBACK_TYPES.FAILED)

    tasks_module.add_workflow_callback(*args)
    tasks_module.add_workflow_callback(*args)
    assert workflow.callbacks.count() == 1

    tasks_module.remove_workflow_callback(*args)
    tasks_module.remove_workflow_callback(*args)
    assert workflow.callbacks.count() == 0


def test_remove_workflow_callback_preserves_run_history(workflow, run, service):
    wfcb = WorkflowCallback.objects.create(
        workflow=workflow, callback_service=service, callback_type=CALLBACK_TYPES.FINISHED
    )
    WorkflowRunCallback.objects.create(
        workflow_run=run,
        workflow_callback=wfcb,
        callback_service=service,
        callback_type=CALLBACK_TYPES.FINISHED,
    )

    tasks_module.remove_workflow_callback(
        str(workflow.pk), str(service.pk), CALLBACK_TYPES.FINISHED
    )

    run_cb = WorkflowRunCallback.objects.get(workflow_run=run)
    assert run_cb.workflow_callback is None
    assert run_cb.callback_service == service
    assert run_cb.callback_type == CALLBACK_TYPES.FINISHED


def test_remove_callback_service_detaches_and_preserves_run_history(workflow, run, service):
    wfcb = WorkflowCallback.objects.create(
        workflow=workflow, callback_service=service, callback_type=CALLBACK_TYPES.FINISHED
    )
    WorkflowRunCallback.objects.create(
        workflow_run=run,
        workflow_callback=wfcb,
        callback_service=service,
        callback_type=CALLBACK_TYPES.FINISHED,
    )

    tasks_module.remove_callback_service(str(service.pk))

    assert not CallbackService.objects.filter(pk=service.pk).exists()
    assert not workflow.callbacks.exists()
    run_cb = WorkflowRunCallback.objects.get(workflow_run=run)
    assert run_cb.workflow_callback is None
    assert run_cb.callback_service is None
    assert run_cb.callback_type == CALLBACK_TYPES.FINISHED
