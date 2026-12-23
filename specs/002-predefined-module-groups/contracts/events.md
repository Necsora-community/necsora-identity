# Event contract: Predefined module groups

No new event types.

- `group.created` and `group.updated` of 001 gain `module` (string or `null`), required.
- `group.created` is published for each predefined group created by a setup.
- `group.updated` is published for each group made ordinary by a withdrawal.
