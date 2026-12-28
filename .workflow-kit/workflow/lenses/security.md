# Security and authority

Does the change keep permissions, trust boundaries, approval requirements and
confidentiality?

- Trace where authority is granted and checked. Confirm that it is limited to
  the intended actor, resource and operation, and that restrictions hold on
  failure.
- Check that untrusted input is validated, that unexpected values are handled
  safely and that unauthorized requests are rejected. Run any test of input
  handling or rejected requests only in an approved test environment.
- Check how credentials and sensitive data are stored and handled.
- Check that logs, responses and records do not show information to anyone it is
  not meant for.
- Confirm that approvals cover the action and the current revision, and were
  renewed if authority changed.

For each finding, give:

- the boundary or policy and the intended restriction
- the observed behavior and its impact
- the control needed, and how to verify it

Keep sensitive values out of review records.
