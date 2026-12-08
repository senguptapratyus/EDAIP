"""Property test for the ceiling (plan section 2.3): whatever goes in, nothing reaches 1.0."""

import math
import random

import pytest

from edaip_mapping.confidence import CeilingError, finalise


@pytest.mark.parametrize("p", [1.0, 1 - 1e-12, 0.999999, 5.0, 0.97, 0.5, 0.0, -3.0])
@pytest.mark.parametrize("ceiling", [0.97, 0.9, 0.5, 1 - 1e-9])
def test_never_reaches_one(p, ceiling):
    out = finalise(p, ceiling)
    assert 0.0 <= out <= ceiling < 1.0


@pytest.mark.parametrize("p", [math.nan, math.inf, -math.inf])
def test_non_finite_is_an_error(p):
    with pytest.raises(ValueError):
        finalise(p, 0.97)


@pytest.mark.parametrize("ceiling", [1.0, 1.5, 0.0, -0.1, math.nan, True, "0.9"])
def test_bad_ceiling_is_refused_before_clamping(ceiling):
    with pytest.raises(CeilingError):
        finalise(0.5, ceiling)


def test_random_inputs():
    rng = random.Random(0)
    for _ in range(10_000):
        assert finalise(rng.uniform(-2, 3), 0.97) < 1.0
