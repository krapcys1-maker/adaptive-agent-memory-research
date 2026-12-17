"""TextCraft instrument on the Anthropic Messages API (card API-2, owner decision 2026-12-06: lab measurements only
through the API with Claude Haiku 5.5, no GPU).

The episode code is ``textcraft_m5`` (the TEXTCRAFT-M5-EM7 instrument, copied byte for byte; it imports the pinned
experience_memory package from ``<root>/experience_memory``). This package adds the API client, the local Qwen3 token
counter, the batch entry point and the envelope builder. See README.md.
"""
__version__ = "0.1.0"
