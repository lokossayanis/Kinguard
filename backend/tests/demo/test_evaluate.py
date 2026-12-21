"""The evaluation (#78) runs on the real fusion code; these checks keep its claims true."""

from __future__ import annotations

from app.incidents.fusion import FusionParams
from demo.evaluate import displaced, run


def test_gps_error_matches_the_reported_accuracy():
    import math
    import random

    rng = random.Random(3)
    inside = 0
    for _ in range(4000):
        lat, lon = displaced(rng, 6.37, 2.42, 50)
        d = math.hypot((lat - 6.37) * 111_320, (lon - 2.42) * 111_320 * math.cos(0.1111))
        inside += d <= 50
    assert 0.65 < inside / 4000 < 0.71  # 68 % within the accuracy, as Android documents


def test_no_lone_sender_or_hoax_is_ever_confirmed():
    r = run(per_day=60, hoaxes=30, days=1, seed=11, params=FusionParams())
    assert r.lone > 30
    assert r.lone_confirmed == 0


def test_gps_witnesses_of_one_scene_land_in_one_incident():
    r = run(per_day=60, hoaxes=0, days=1, seed=11, params=FusionParams())
    assert r.gps_multi > 20
    assert r.gps_fused / r.gps_multi >= 0.95
    assert r.false_merges / r.incidents <= 0.02
