# Delayed-reveal report byte-provenance amendment — 2026-12-06

This is an additive note beside the frozen delayed-reveal README. The reveal
freeze manifest pins README.md at SHA-256
2f8bf15c4d5fc6c10c3f6f813846d4740b2b7ebe6de552885559fda4e96364ae;
that frozen file is intentionally not edited.

The artifacts entry in
delayed-reveal-v0/reveal-freeze-v0/completion-receipt.json declares
delayed-reveal-v0/reveal-freeze-v0/leakage-audit-report.json as 4,248 bytes
with SHA-256 c6e99ef696a7113a339b84817ca0a2da21c8ea9d21a85836671e5694ccf06db0.
At upstream main commit f0d9b8875603daf84e2d36279274acb65702d716, the
committed report is LF-only: 4,111 bytes, SHA-256
07887cc9a776c401ed04e8bf54343aa9517d691234d9e6842484ca81a73e2ad4.
Replacing LF with CRLF in memory yields the receipt's declared 4,248 bytes and
digest exactly. The declaration corresponds to a CRLF-normalized byte form,
not the committed LF bytes.

Reproduction from a full checkout at that pinned revision (Python):

    import hashlib, subprocess
    rev = "f0d9b8875603daf84e2d36279274acb65702d716"
    path = "data/lab/pmlab-foundation-v0/delayed-reveal-v0/reveal-freeze-v0/leakage-audit-report.json"
    raw = subprocess.check_output(["git", "show", f"{rev}:{path}"])
    crlf = raw.replace(bytes([10]), bytes([13, 10]))
    print(len(raw), hashlib.sha256(raw).hexdigest())
    print(len(crlf), hashlib.sha256(crlf).hexdigest())

The conversion is in-memory verification only. No README, manifest, receipt,
report, threshold or result is changed. This records byte provenance only; it
does not allege tampering or revise a scientific result.


## Repository audit annotation

- Finding: `crlf_only_declaration`
- Manifest: `data/lab/pmlab-foundation-v0/delayed-reveal-v0/reveal-freeze-v0/completion-receipt.json`
- Target: `data/lab/pmlab-foundation-v0/delayed-reveal-v0/reveal-freeze-v0/leakage-audit-report.json`
- Declared SHA-256 (CRLF-normalized): `c6e99ef696a7113a339b84817ca0a2da21c8ea9d21a85836671e5694ccf06db0`
- Committed SHA-256 (LF): `07887cc9a776c401ed04e8bf54343aa9517d691234d9e6842484ca81a73e2ad4`
