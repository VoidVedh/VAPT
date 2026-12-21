# API Security Testing Methodology

## Objective
Perform repeatable API security verification
using Bruno against authorized applications.

## Testing Categories
1. API connectivity
2. Authentication validation
3. Authorization verification
4. Session token management
5. Input validation
6. Information disclosure checks
7. Regression testing

## Execution Procedure
1. Confirm assessment authorization and scope.
2. Configure the testing environment.
3. Create dedicated test accounts.
4. Organize requests by security category.
5. Define expected security behavior.
6. Execute automated assertions.
7. Review unexpected responses.
8. Preserve evidence and document findings.
9. Retest after remediation.

## Security Requirements
- Reject invalid credentials.
- Deny unauthenticated access to protected resources.
- Enforce resource ownership.
- Validate API input and response structure.
- Minimize sensitive data exposure.

## Evidence Handling
- Keep credentials and tokens confidential.
- Store engagement reports locally.
- Exclude confidential evidence from GitHub.
- Validate findings before assigning severity.

## Limitations
Automated API assertions provide targeted verification
and do not replace a comprehensive manual assessment.
