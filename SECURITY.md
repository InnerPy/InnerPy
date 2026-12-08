# Security policy

## Supported versions

Security fixes are released for the latest version on the `stable` branch.

## Reporting a vulnerability

Please **do not open a public issue** for a security problem. Use GitHub's
private vulnerability reporting ("Security" tab of the repository, "Report a
vulnerability"). Include what you found, how to reproduce it, and the InnerPy
version.

You can expect an answer within a few days. Valid reports are fixed on `dev`,
promoted as fast as possible, and credited in the release notes unless you prefer
otherwise.

## What counts

Examples: code execution or file access through crafted YouTube data, disabling
TLS verification, leaking cookies or visitor ids to a third party, unbounded
resource use triggered by a response.

Changes in how YouTube behaves (a client stops working, a block, rate limits)
are not security issues; use a normal issue.

## Notes for users

* InnerPy verifies TLS certificates and never disables verification.
* It sends only a consent cookie and what a browser sends. It has no account
  access and stores nothing on disk.
