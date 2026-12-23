# Data model: admin and users groups

No migration. They are predefined groups (002): `module` = the module, `name_key` = `admin` or
`users`.

- `admin`: its members hold all permissions of the module (FR-004).
- `users`: membership alone grants nothing (FR-005).
- Removed module: both become ordinary, `admin (<module>)` and `users (<module>)`, and grant
  nothing by themselves.
