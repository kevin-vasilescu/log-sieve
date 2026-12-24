# Security and responsible use

Logs can contain secrets and personal data. log-sieve reports show templates and at most one masked example per template, never raw lines. Masking is rule-based and incomplete, so review every output before sharing it.

The tool is a heuristic: it can merge unrelated messages or split related ones. It makes no network requests and sends no telemetry.

To report a vulnerability, open a private security advisory on the GitHub repository.
