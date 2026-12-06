"""HTTP layer: extract, call a service, serialize. No business rules here.

- ``public.py``: routes without a token (health, pairing). Keep it short.
- ``device.py``: routes for a paired phone (``CurrentDevice`` in every signature).
- ``admin.py``: team-only routes (``RequireAdmin``), off when no admin token is set.
"""
