"""Verdict fusion (#20): rules + reputation + reader LLM + case, conflicts lean suspicious."""

from app.verdict.fusion import FusedVerdict, Verdict, View, fuse
from app.verdict.markers import injection_markers
from app.verdict.wording import Rendered, render

__all__ = ["FusedVerdict", "Rendered", "Verdict", "View", "fuse", "injection_markers", "render"]
