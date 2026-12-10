import importlib
from unittest import mock

import pytest
from django.core.management import CommandError, call_command

from pulp_workflow.app.models import CallbackService

pytestmark = pytest.mark.django_db

# The command module's name contains hyphens, which mock.patch's target strings reject, so
# import it directly and patch attributes on it with mock.patch.object.
command_module = importlib.import_module(
    "pulp_workflow.app.management.commands.remove-callback-service"
)


def _make_script(tmp_path):
    script = tmp_path / "notify.sh"
    script.write_text("#!/bin/bash\n")
    script.chmod(0o755)
    return script


def test_remove_callback_service_deletes_row(tmp_path):
    """Happy path: command deletes the matching CallbackService row."""
    script = _make_script(tmp_path)
    CallbackService.objects.create(name="demo-cb", script=str(script))

    call_command("remove-callback-service", "demo-cb")

    assert not CallbackService.objects.filter(name="demo-cb").exists()


def test_remove_callback_service_in_use_raises(tmp_path):
    """A CallbackService referenced by a WorkflowCallback cannot be removed (on_delete=PROTECT)."""
    from pulp_workflow.app.models import CALLBACK_TYPES, Workflow, WorkflowCallback

    script = _make_script(tmp_path)
    cb = CallbackService.objects.create(name="in-use", script=str(script))
    wf = Workflow.objects.create(name="wf-protects-cb")
    WorkflowCallback.objects.create(
        workflow=wf,
        callback_service=cb,
        callback_type=CALLBACK_TYPES.FINISHED,
    )

    with pytest.raises(CommandError, match="still referenced.*--force"):
        call_command("remove-callback-service", "in-use")

    assert CallbackService.objects.filter(name="in-use").exists()


def test_remove_callback_service_force_dispatches_task(tmp_path):
    """`--force` on a referenced service dispatches remove_callback_service and waits for it."""
    from pulpcore.plugin.constants import TASK_STATES

    from pulp_workflow.app.models import CALLBACK_TYPES, Workflow, WorkflowCallback
    from pulp_workflow.app.tasks import remove_callback_service

    script = _make_script(tmp_path)
    cb = CallbackService.objects.create(name="in-use", script=str(script))
    wf = Workflow.objects.create(name="wf-force")
    WorkflowCallback.objects.create(
        workflow=wf, callback_service=cb, callback_type=CALLBACK_TYPES.FINISHED
    )

    def fake_dispatch(func, kwargs=None, **_):
        # Stand in for a worker: run the task inline and report it completed.
        func(**kwargs)
        return mock.Mock(pk="t", state=TASK_STATES.COMPLETED)

    with mock.patch.object(command_module, "dispatch", side_effect=fake_dispatch) as dispatch:
        call_command("remove-callback-service", "in-use", "--force")

    dispatch.assert_called_once()
    assert dispatch.call_args.args[0] is remove_callback_service
    assert dispatch.call_args.kwargs["exclusive_resources"] == [cb]
    assert not CallbackService.objects.filter(name="in-use").exists()
    assert not WorkflowCallback.objects.filter(workflow=wf).exists()


def test_remove_callback_service_force_failed_task_raises(tmp_path):
    """A forced removal whose task fails surfaces the task error."""
    from pulpcore.plugin.constants import TASK_STATES

    from pulp_workflow.app.models import CALLBACK_TYPES, Workflow, WorkflowCallback

    script = _make_script(tmp_path)
    cb = CallbackService.objects.create(name="in-use", script=str(script))
    wf = Workflow.objects.create(name="wf-force-fail")
    WorkflowCallback.objects.create(
        workflow=wf, callback_service=cb, callback_type=CALLBACK_TYPES.FINISHED
    )
    task = mock.Mock(pk="t", state=TASK_STATES.FAILED, error={"description": "boom"})

    with mock.patch.object(command_module, "dispatch", return_value=task):
        with pytest.raises(CommandError, match="ended in state 'failed'"):
            call_command("remove-callback-service", "in-use", "--force")


def test_remove_callback_service_force_unreferenced_deletes_synchronously(tmp_path):
    """`--force` on an unreferenced service deletes it directly without dispatching a task."""
    script = _make_script(tmp_path)
    CallbackService.objects.create(name="unused", script=str(script))

    with mock.patch.object(command_module, "dispatch") as dispatch:
        call_command("remove-callback-service", "unused", "--force")

    dispatch.assert_not_called()
    assert not CallbackService.objects.filter(name="unused").exists()


def test_remove_callback_service_missing_name_raises():
    """Removing a name that doesn't exist raises a clear CommandError."""
    with pytest.raises(CommandError, match="No callback service named 'demo-cb'"):
        call_command("remove-callback-service", "demo-cb")


def test_remove_callback_service_only_removes_named_row(tmp_path):
    """Other CallbackService rows are unaffected by a targeted remove."""
    script = _make_script(tmp_path)
    CallbackService.objects.create(name="keep-me", script=str(script))
    CallbackService.objects.create(name="drop-me", script=str(script))

    call_command("remove-callback-service", "drop-me")

    assert CallbackService.objects.filter(name="keep-me").exists()
    assert not CallbackService.objects.filter(name="drop-me").exists()


@pytest.mark.parametrize("name", ["", "   ", "\t\n"])
def test_remove_callback_service_blank_name_raises(name):
    """Mirror add-callback-service's non-blank `name` requirement."""
    with pytest.raises(CommandError, match="non-blank"):
        call_command("remove-callback-service", name)


def test_remove_callback_service_domain(tmp_path):
    """`--domain` selects which domain's CallbackService is removed."""
    from pulpcore.plugin.models import Domain

    script = _make_script(tmp_path)
    domain = Domain.objects.create(
        name="cb-domain", storage_class="pulpcore.app.models.storage.FileSystem"
    )
    CallbackService.objects.create(name="demo-cb", script=str(script))
    CallbackService.objects.create(name="demo-cb", script=str(script), pulp_domain=domain)

    call_command("remove-callback-service", "demo-cb", "--domain", domain.name)

    assert list(CallbackService.objects.values_list("pulp_domain__name", flat=True)) == ["default"]
