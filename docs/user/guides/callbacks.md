# Attach a Callback

A callback runs a script on a Pulp worker in response to a workflow event. For
example, you can send a notification after each sync, even if the sync fails.
A **callback service** identifies the script. When you create a workflow, you
choose the service and the event that triggers it.

| `callback_type` | When Pulp dispatches the callback |
| --- | --- |
| `running` | The run starts. |
| `completed` | All steps succeed. |
| `failed` | The run fails. |
| `finished` | The run succeeds or fails. |

Canceling a run doesn't trigger a callback, including `finished`.

## Register the script

If your administrator already provided a service's `pulp_href`, set `CB_HREF` to
that value and skip to [Create a workflow with a callback](#create-a-workflow-with-a-callback).

!!! warning "For administrators"
    Scripts inherit the worker's environment and run with its privileges. Only
    register trusted executables. Make the same absolute path executable on the
    API host that validates it and on every worker that can run the task.

For a webhook example, see [notify.sh](https://github.com/pulp/pulp_workflow/blob/main/docs/demo/notify.sh).
It requires Bash, `jq`, `curl`, and a `NOTIFY_WEBHOOK` URL in the worker environment.
By default, scripts receive `PULP_WORKFLOW_NAME` and `PULP_WORKFLOW_STATE`. The
`WORKFLOW_CALLBACK_FIELDS` server setting controls which workflow fields are
exposed. `CORRELATION_ID` is always available.

The Workflow CLI doesn't register services or attach callbacks, so these examples
use the REST API with `curl` (7.82 or newer) and `jq`. Set the URL and username for the same Pulp
instance as your CLI. Adjust the API path if you use domains or a custom API root.
`curl` prompts for your password.

```bash
API=https://pulp.example.com/pulp/api/v3/workflow
PULP_USER=admin
CB_HREF=$(curl --fail-with-body --silent --show-error --user "$PULP_USER" \
    --json '{"name":"notify","script":"/usr/local/bin/notify.sh"}' \
    "$API/callback-services/" | jq -er '.pulp_href')
```

## Create a workflow with a callback

Use the `SYNC_TASK` from [Sync and Publish a File Repository](sync-and-publish.md).
This workflow runs the sync once and dispatches the `notify` service on success
or failure. If you skipped registration, set `API` and `PULP_USER` as shown above.

```bash
jq -n --argjson task "$SYNC_TASK" --arg service "$CB_HREF" '{
  name: "sync-and-notify",
  tasks: [$task],
  callbacks: [{callback_service: $service, callback_type: "finished"}]
}' | curl --fail-with-body --silent --show-error --user "$PULP_USER" \
    --json @- "$API/workflows/"
```

## Check the callback separately

```bash
pulp workflow run list --workflow sync-and-notify
```

Once the run finishes, look under `callbacks` on the **run**, not the workflow.
Use `dispatched_task` to check the callback's own result:

```bash
CALLBACK_TASK_HREF=$(pulp --format json workflow run list --workflow sync-and-notify \
    | jq -er '.[0].callbacks[0].dispatched_task')
pulp task show --wait --href "$CALLBACK_TASK_HREF"
```

A nonzero script exit code fails the callback task, not the workflow run. If the
sync succeeded but no notification arrived, check the callback task's `error`.
