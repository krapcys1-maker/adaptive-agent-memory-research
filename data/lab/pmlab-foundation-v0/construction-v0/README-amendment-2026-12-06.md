# Construction report byte-provenance amendment — 2026-12-06

This is an additive note beside the frozen construction README. The
construction freeze manifest pins README.md at SHA-256
29b5e21192589c8b371673d2690a7b1c68bec6659592e02934e1147aedcce28c;
that frozen file is intentionally not edited.

The artifacts entry in
construction-v0/construction-completion-receipt.json declares
construction-v0/construction-validation-report.json as 3,460 bytes with
SHA-256 96dfec1531611e9a6cc03f042feef85b384ebfd7ca0f273584d57af08971d366.
At upstream main commit f0d9b8875603daf84e2d36279274acb65702d716, the
committed report is LF-only: 3,337 bytes, SHA-256
e1558d308288fca42b873c9497b11cd5ccbcb67383fedfa953a53ea61e644610.
Replacing LF with CRLF in memory yields the receipt's declared 3,460 bytes and
digest exactly. The declaration corresponds to a CRLF-normalized byte form,
not the committed LF bytes.

Reproduction from a full checkout at that pinned revision (Python):

    import hashlib, subprocess
    rev = "f0d9b8875603daf84e2d36279274acb65702d716"
    path = "data/lab/pmlab-foundation-v0/construction-v0/construction-validation-report.json"
    raw = subprocess.check_output(["git", "show", f"{rev}:{path}"])
    crlf = raw.replace(bytes([10]), bytes([13, 10]))
    print(len(raw), hashlib.sha256(raw).hexdigest())
    print(len(crlf), hashlib.sha256(crlf).hexdigest())

The conversion is in-memory verification only. No README, manifest, receipt,
report, threshold or result is changed. This records byte provenance only; it
does not allege tampering or revise a scientific result.


## Repository audit annotation

- Finding: `crlf_only_declaration`
- Manifest: `data/lab/pmlab-foundation-v0/construction-v0/construction-completion-receipt.json`
- Target: `data/lab/pmlab-foundation-v0/construction-v0/construction-validation-report.json`
- Declared SHA-256 (CRLF-normalized): `96dfec1531611e9a6cc03f042feef85b384ebfd7ca0f273584d57af08971d366`
- Committed SHA-256 (LF): `e1558d308288fca42b873c9497b11cd5ccbcb67383fedfa953a53ea61e644610`
