# Welcome to Pulp Workflow

Pulp Workflow lets you schedule a sequence of [Pulp](site:pulpcore/) tasks. For example,
you can sync a repository, publish the version that sync created, and notify your team
when the work finishes.

A **workflow** defines the tasks, their order, and when to start. A **run** is one
execution of that workflow. Each run has its own state, task group, and error details,
so you can check yesterday's result without changing tomorrow's schedule.

!!! warning "Community plugin"
    Pulp Workflow is not officially supported. Workflows call worker tasks directly.
    Incorrect arguments or resource reservations can affect other work on your Pulp
    instance. Test new workflows in a development environment first.

## User guides

- [Sync and publish a file repository](site:pulp_workflow/docs/user/guides/sync-and-publish/)
  to run your first workflow and pass a result from one task to the next.
- [Schedule and manage runs](site:pulp_workflow/docs/user/guides/schedule-runs/)
  to repeat a sync, inspect failures, or stop a schedule.
- [Attach a callback](site:pulp_workflow/docs/user/guides/callbacks/)
  to run a script when a run starts, succeeds, or fails.

See the [REST API reference](site:pulp_workflow/restapi/) for request and response fields.
