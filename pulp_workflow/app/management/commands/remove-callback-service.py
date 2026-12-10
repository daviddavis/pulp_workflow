import time
from gettext import gettext as _

from django.core.management import BaseCommand, CommandError
from django.db.models.deletion import ProtectedError
from django_guid import get_guid, set_guid
from django_guid.utils import generate_guid

from pulpcore.plugin.constants import TASK_FINAL_STATES, TASK_STATES
from pulpcore.plugin.models import Task
from pulpcore.plugin.tasking import dispatch

from pulp_workflow.app.management.utils import add_domain_argument, get_domain_pk_option
from pulp_workflow.app.models import CallbackService
from pulp_workflow.app.tasks import remove_callback_service

POLL_INTERVAL = 1.0


class Command(BaseCommand):
    """
    Django management command for removing a CallbackService.
    """

    help = "Removes a CallbackService by name."

    def add_arguments(self, parser):
        parser.add_argument(
            "name",
            help=_("Name of the CallbackService to remove."),
        )
        add_domain_argument(parser)
        parser.add_argument(
            "--force",
            action="store_true",
            help=_(
                "Detach the CallbackService from every workflow that uses it before removing it. "
                "Waits for callbacks already dispatched for the service to finish; requires a "
                "running Pulp worker. Past workflow runs keep their callback history."
            ),
        )
        parser.add_argument(
            "--timeout",
            type=float,
            default=300.0,
            help=_("Seconds to wait for a forced removal to finish. Defaults to 300."),
        )

    def handle(self, *args, **options):
        name = options["name"]

        if not name or not name.strip():
            raise CommandError(_("`name` must be a non-blank string."))

        try:
            obj = CallbackService.objects.get(
                pulp_domain_id=get_domain_pk_option(options), name=name
            )
        except CallbackService.DoesNotExist:
            raise CommandError(
                _("No callback service named {name!r} exists in this domain.").format(name=name)
            )

        try:
            obj.delete()
        except ProtectedError as e:
            if not options["force"]:
                raise CommandError(
                    _(
                        "Cannot remove callback service {name!r}: it is still referenced "
                        "by one or more workflows. Use --force to detach it from them first."
                    ).format(name=name)
                ) from e
            self._force_remove(obj, options["timeout"])

        self.stdout.write(
            self.style.SUCCESS(_("Successfully removed callback service {name}.").format(name=name))
        )

    def _force_remove(self, obj, timeout):
        # Run as a task holding an exclusive lock on the service so that callbacks already
        # dispatched for it (which hold a shared lock on it) finish before it is removed.
        # Tasks require a correlation id, which is normally set by request middleware.
        if not get_guid():
            set_guid(generate_guid())
        task = dispatch(
            remove_callback_service,
            kwargs={"callback_service_pk": str(obj.pk)},
            exclusive_resources=[obj],
        )
        deadline = time.monotonic() + timeout
        while task.state not in TASK_FINAL_STATES:
            if time.monotonic() > deadline:
                raise CommandError(
                    _(
                        "Timed out waiting for task {pk} to remove callback service {name!r}. "
                        "Make sure a Pulp worker is running; the task stays queued and will "
                        "finish once one picks it up."
                    ).format(pk=task.pk, name=obj.name)
                )
            time.sleep(POLL_INTERVAL)
            task = Task.objects.get(pk=task.pk)
        if task.state != TASK_STATES.COMPLETED:
            raise CommandError(
                _(
                    "Task {pk} to remove callback service {name!r} ended in state {state!r}: "
                    "{error}"
                ).format(pk=task.pk, name=obj.name, state=task.state, error=task.error)
            )
