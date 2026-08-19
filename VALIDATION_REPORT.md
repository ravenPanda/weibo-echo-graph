# EchoGraph v1.0.0 Public Release Validation

Validation date: 2026-08-19 (Asia/Shanghai)  
Scope: public release tree and synthetic fixtures only

## Result

`LOCAL_RELEASE_PASS`

This state means the listed package, installer, Skill structure and synthetic decision loop passed locally. It does not mean live Weibo effectiveness, platform certification, contest selection, security certification or commercial approval.

## Passed gates

| Gate | Result | Evidence boundary |
|---|---|---|
| Official Skill metadata validator | PASS | `Skill is valid!` using the project validator environment with PyYAML |
| Skill selftest | PASS, 43/43 | Deterministic synthetic and adversarial fixtures |
| Python syntax | PASS, 7/7 | Python 3 AST parse |
| JSON parse | PASS | All release JSON files at validation time |
| One-click synthetic flow | PASS | Graph → human decision → outcome → learning card |
| Installer dry run | PASS | No target writes |
| Clean temporary install | PASS | 21 Skill files copied and hash-verified |
| Installed Skill selftest | PASS, 43/43 | Executed from installed copy |
| Existing-target refusal | PASS | Installer exited nonzero and did not overwrite |
| Reparse scan | PASS | No reparse point in release tree |
| Cache/binary boundary | PASS | No pycache, pyc, model weight, executable bundle or node_modules |
| Publication/write boundary | PASS | Synthetic receipts: zero platform writes and publication not authorized |

## Functional assertions covered

- first window remains `WATCH_ONLY`;
- overlapping, unequal or duplicate windows are rejected;
- copied content and repeated authors do not establish a forming signal;
- text and response hash mismatches are rejected;
- weakly supported needs and narrative gaps are not promoted;
- negated demand is not promoted;
- forged candidates, partial evidence decisions and incomplete risk acknowledgements are rejected;
- approval produces only a local draft;
- outcome receipts remain local and non-causal;
- political watch scopes are rejected;
- common contact-shaped values are redacted;
- planned routes are GET-only with zero writes;
- hardlink output attacks are rejected without changing the victim.

## Known evidence gaps

- No live Weibo collection or publishing was performed during release validation.
- No real-world precision, recall, time saved, adoption or growth effect was measured.
- Redaction rules cannot prove removal of every possible sensitive value; human review is mandatory.
- Only Codex completed an installed Skill smoke. Other Agent hosts require their own official-path and runtime validation.
- The installer reduces path/link risk but does not eliminate all concurrent path replacement races.

Use `MANIFEST.json`, `checksums.sha256`, and the ZIP sidecar as the current file-integrity authority. Do not copy a hash from prose when a machine-readable sidecar is available.

