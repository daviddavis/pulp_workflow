# Sync and Publish a File Repository

Create a workflow that syncs a new repository from a sample remote, then publishes
**the version created by that sync**. You don't need to wait for the sync yourself
or look up the version number.

## Before you start

Use a development instance with Pulp Workflow and Pulp File installed. You'll need
permission to create file repositories, remotes, and workflows and to view runs.
The examples use Bash, `jq`, and a [configured Pulp CLI](site:pulp-cli/docs/user/guides/configuration/)
with the [Workflow CLI plugin](https://github.com/pulp/pulp-cli-workflow).

Install `pulp-cli-workflow` in the same environment as `pulp-cli`. For example, if
you installed the CLI with `pipx`, run:

```bash
pipx inject pulp-cli pulp-cli-workflow
```

Check that `pulp --refresh-api status` lists `workflow` and `file` and that
`pulp workflow --help` lists the `run` command. Run the examples in the same shell.

## Create a repository and a remote

Turn off automatic publishing so the second task handles publication. Save the
Pulp Resource Name (`prn`) of each resource for the task definitions.

```bash
REPO_PRN=$(pulp --format json file repository create \
    --name workflow-files --no-autopublish | jq -er '.prn')
REMOTE_PRN=$(pulp --format json file remote create \
    --name workflow-source \
    --url https://fixtures.pulpproject.org/file/PULP_MANIFEST | jq -er '.prn')
```

## Define the tasks

`task_name` is the Python path of the worker task. The sync task takes the primary
keys of the repository and remote. Bash's `${variable##*:}` extracts the UUID after
the last colon in a PRN. Use the **full PRN** in `reserved_resources` so the task
reserves the repository exclusively while it runs.

```bash
SYNC_TASK=$(cat <<JSON
{
  "task_name": "pulp_file.app.tasks.synchronizing.synchronize",
  "reserved_resources": ["$REPO_PRN"],
  "task_kwargs": [
    {"kwarg_key": "repository_pk", "value": "${REPO_PRN##*:}"},
    {"kwarg_key": "remote_pk", "value": "${REMOTE_PRN##*:}"},
    {"kwarg_key": "mirror", "value": false}
  ]
}
JSON
)
```

The publish task takes a manifest filename and a repository version. Instead of a
literal `value` for `repository_version_pk`, specify a `content_type`. Pulp looks
for exactly one resource of that type in the **previous task's** `created_resources`
and passes its primary key to the publish task.

```bash
PUBLISH_TASK=$(cat <<JSON
{
  "task_name": "pulp_file.app.tasks.publish",
  "reserved_resources": ["$REPO_PRN"],
  "task_kwargs": [
    {"kwarg_key": "manifest", "value": "PULP_MANIFEST"},
    {"kwarg_key": "repository_version_pk", "content_type": "core.repositoryversion"}
  ]
}
JSON
)
```

!!! note "What if nothing changed?"
    A successful sync may create no new version if the repository is already up to
    date. In that case the run fails before publishing. Pulp doesn't substitute the
    latest version. For recurring syncs, consider enabling automatic publishing on
    the repository and scheduling only the sync task.

## Run the workflow once

Pass `--task` in execution order. Without a start time or interval, Pulp schedules
one run immediately. If a task fails, the remaining tasks don't run.

```bash
pulp workflow create --name sync-and-publish \
    --task "$SYNC_TASK" --task "$PUBLISH_TASK"
```

## Verify the result

```bash
pulp workflow run list --workflow sync-and-publish
```

If the list is empty, the scheduler hasn't created the run yet. Repeat the command
until the run's `state` is `completed` or `failed`. Check `error` on a failed run.
On success, compare the publication's `repository_version` with the new version's
`pulp_href`:

```bash
pulp file repository version list --repository workflow-files
pulp file publication list --repository workflow-files
```

Keep `SYNC_TASK` in your shell to [schedule another sync](schedule-runs.md) or
[attach a callback](callbacks.md). Save your task definitions if you want to reuse
them later: Pulp omits literal argument values from workflow responses.
