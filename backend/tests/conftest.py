"""Shared test configuration.

Hypothesis profiles (testing doc §2): ``ci`` is derandomized so runs are reproducible; select
it with ``HYPOTHESIS_PROFILE=ci``. ``dev`` is the local default.
"""

from __future__ import annotations

import os

from hypothesis import HealthCheck, settings

settings.register_profile(
    "ci",
    derandomize=True,
    max_examples=300,
    deadline=None,
    print_blob=True,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.register_profile("dev", max_examples=200, deadline=None, print_blob=True)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "dev"))
