import django.db.models.deletion
from django.db import migrations, models
from django.db.models import OuterRef, Subquery

CALLBACK_TYPE_CHOICES = [
    ("running", "Running"),
    ("completed", "Completed"),
    ("failed", "Failed"),
    ("finished", "Finished"),
]


def copy_callback_fields(apps, schema_editor):
    WorkflowRunCallback = apps.get_model("workflow", "WorkflowRunCallback")
    WorkflowCallback = apps.get_model("workflow", "WorkflowCallback")
    wfcb = WorkflowCallback.objects.filter(pk=OuterRef("workflow_callback_id"))
    WorkflowRunCallback.objects.update(
        callback_service_id=Subquery(wfcb.values("callback_service_id")[:1]),
        callback_type=Subquery(wfcb.values("callback_type")[:1]),
    )


class Migration(migrations.Migration):
    dependencies = [
        ("workflow", "0006_alter_workflowcallback_callback_type"),
    ]

    operations = [
        migrations.AddField(
            model_name="workflowruncallback",
            name="callback_service",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="+",
                to="workflow.callbackservice",
            ),
        ),
        migrations.AddField(
            model_name="workflowruncallback",
            name="callback_type",
            field=models.TextField(choices=CALLBACK_TYPE_CHOICES, null=True),
        ),
        migrations.RunPython(copy_callback_fields, reverse_code=migrations.RunPython.noop),
        migrations.AlterField(
            model_name="workflowruncallback",
            name="callback_type",
            field=models.TextField(choices=CALLBACK_TYPE_CHOICES),
        ),
        migrations.AlterField(
            model_name="workflowruncallback",
            name="workflow_callback",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="run_callbacks",
                to="workflow.workflowcallback",
            ),
        ),
    ]
