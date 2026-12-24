# Security and authority

Assess whether the change preserves permissions, trust boundaries, approval
requirements and confidentiality of protected information.

## Investigate

- Trace where authority is granted and verified before sensitive operations.
  Confirm that permissions are scoped to intended actors, resources and
  operations and that failures preserve required restrictions.
- Examine how external inputs and data cross trust boundaries. Verify
  validation, safe handling of unexpected values and rejection of unauthorized
  requests in an approved test environment.
- Review storage, handling and reporting of credentials and sensitive data.
  Check whether logs, user-visible responses or artifacts disclose information
  beyond their intended audience.
- Confirm that approval records and required decisions apply to the authorized
  action and current revision, including renewal when authority changes.

## Evidence

Identify the affected boundary or policy, the intended restriction, the
observed behavior and potential impact. Recommend the necessary defensive
control and verification. Keep sensitive values out of review records.
