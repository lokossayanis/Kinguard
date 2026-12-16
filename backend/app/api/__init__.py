"""HTTP layer: extract, call a service, serialize. No business rules here.

- ``public.py``: routes without a token (health, pairing). Keep it short.
- ``device.py``: routes for a paired phone (``CurrentDevice`` in every signature).
- ``reports.py``: ``POST /reports``, public or with a device token (``OptionalDevice``).
- ``dispatch.py``: the map and dispatcher actions; each handler names the role it needs.
- ``admin.py``: team-only routes (``RequireAdmin``), off when no admin token is set.
"""
