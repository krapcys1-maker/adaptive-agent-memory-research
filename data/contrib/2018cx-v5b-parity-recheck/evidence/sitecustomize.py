import os
import sys

def enforce(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise RuntimeError("CPU-only parity audit: network disabled")
    if event == "open" and isinstance(args[0], (str, bytes)):
        parts = os.fsdecode(args[0]).replace("\\", "/").split("/")
        if "valid_unseen" in parts:
            raise RuntimeError("CPU-only parity audit: valid_unseen access denied")
sys.addaudithook(enforce)
sys._aamr_audit_guard = True
