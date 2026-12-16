# Schedule and Manage Runs

Use the `SYNC_TASK` from [Sync and Publish a File Repository](sync-and-publish.md)
to sync the repository every hour. You only need the repository, remote, and sync
task definition from that guide.

## Choose when to run

```bash
pulp workflow create --name hourly-sync \
    --dispatch-interval '01:00:00' --task "$SYNC_TASK"
```

The first run is due immediately. Pulp skips an occurrence if the previous run of
this workflow is still active. It doesn't queue a second run to catch up.

| To run | Options to pass to `pulp workflow create` |
| --- | --- |
| Once, as soon as possible | Omit both options |
| Once, at a future time | `--start-time '2030-01-01T02:00:00.000Z'` |
| Every hour, starting now | `--dispatch-interval '01:00:00'` |
| Every 24 hours, starting at 02:00 UTC on January 1, 2030 | `--start-time '2030-01-01T02:00:00.000Z' --dispatch-interval '1 00:00:00'` |

The interval must be a positive duration. Replace the example dates with your own
future start time.

## Check the schedule and the result

```bash
pulp workflow show --name hourly-sync
pulp workflow run list --workflow hourly-sync
```

The workflow's `next_dispatch` tells you when the next run is due. Its `status`
describes the **schedule**: `scheduled`, `completed`, or `canceled`. For example,
a one-time workflow can show `completed` while its only run is still `running`.

For the outcome, check the **run's** `state`. To investigate a failure, list
failed runs:

```bash
pulp workflow run list --workflow hourly-sync --state failed
```

If there are failures, set `RUN_HREF` to the `pulp_href` of the run you want to inspect:

```bash
pulp workflow run show --href "$RUN_HREF"
```

For a failed step, `error.task_index` identifies the step (starting at zero), `error.task_name` names
the task, and `error.description` explains the failure. If the task itself failed,
look in `error.child_error` for details.

## Cancel one run or stop the workflow

To skip the rest of **one run**, set `RUN_HREF` to the `pulp_href` of a `waiting`
or `running` run. Later runs are still scheduled.

```bash
pulp workflow run cancel --href "$RUN_HREF"
```

To **stop the schedule** and cancel any active run, use the workflow name instead.
Run this command when you're finished with the hourly example:

```bash
pulp workflow cancel --name hourly-sync
```

Stopping a workflow preserves its run history. You can't restart it or edit its
tasks, callbacks, or schedule. To change them, create a workflow with a new name.
