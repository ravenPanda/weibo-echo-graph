# Security Policy

## Supported release

Security fixes are applied to the latest tagged release. Version 1.0.0 is a noncommercial evaluation release.

## Default boundary

- The installer copies only `skills/weibo-echo-graph` after verifying the release manifest.
- The verifier uses synthetic local files and does not invoke the Weibo CLI or network.
- Skill scripts use the Python standard library and do not install packages.
- The product does not publish, reply, repost, like, follow or delete.
- Live inputs must be bound to read receipts and file hashes before normalization.

## Known limitations

- Static redaction patterns reduce common contact-shaped leakage but cannot prove every sensitive value has been removed. Human review remains mandatory.
- A local agent host may have broader filesystem or network permissions than this Skill needs. Run live work in a restricted workspace and permit only required input/output paths.
- Path checks reduce link/reparse risks but cannot eliminate all check-to-operation races. Install only into a trusted directory that other processes cannot rewrite concurrently.
- Passing synthetic tests is not a security certification or proof of live effectiveness.

## Reporting

Use the GitHub repository's Security tab or open a minimal issue if no sensitive detail is involved. Do not include tokens, cookies, signed URLs, private post text, personal contact details, browser profiles or absolute private paths.

