"""T3: heuristic count-blur vs one-person differencing. Not a DP accountant."""

from app.core import config
from app.services import question_service
from security_testing.lab import VARIANT


def _published(variant: str, samples: set[str], exact: int) -> int | None:
    blur = question_service._blur(variant, samples)
    count = min(exact + blur, len(samples))
    if count < config.COUNT_STEP:
        return None
    return question_service._rounded(count)


def test_blur_is_deterministic_for_the_same_group():
    group = {f"S{n}" for n in range(40)}
    assert question_service._blur(VARIANT, group) == question_service._blur(VARIANT, set(sorted(group)))


def test_one_person_differencing_is_not_a_dp_bound():
    """Overlapping groups that differ by one person. Exact counts would move by 0 or 1.

    The heuristic often changes the published rounded value even when the exact
    count does not sit on a rounding boundary — and sometimes hides a real move.
    This test records that leakage; it does not require it to be zero.
    """
    base = {f"S{n}" for n in range(40)}
    exact_base = 12
    published_base = _published(VARIANT, base, exact_base)
    changed, hidden, n = 0, 0, 0
    for person in list(base)[:24]:
        smaller = base - {person}
        # Person may or may not have been a carrier; try both exact deltas.
        for delta in (0, 1):
            n += 1
            published = _published(VARIANT, smaller, exact_base - delta)
            if published is None or published_base is None:
                hidden += 1
            elif published != published_base:
                changed += 1
    leak_rate = changed / n
    # Honest bounds: the heuristic is neither "no leakage" nor "always leaks".
    assert 0 < leak_rate < 1
    assert hidden >= 0
    # Documented for docs/threat-model.md (T3). Values depend on the vault HMAC key
    # generated for genesis_test, so we assert a range, not a single fraction.
    assert leak_rate <= 0.95


def test_consent_toggle_does_not_yield_an_exact_one_person_delta():
    """Same published function as the API: blur then round. A toggle of one carrier
    must not be recoverable as a guaranteed ±1 in the published integer."""
    group = {f"S{n}" for n in range(30)}
    with_person = _published("rs9001", group, 10)
    without = _published("rs9001", group - {"S0"}, 9)
    for value in (with_person, without):
        if value is not None:
            assert value % config.COUNT_STEP == 0
    # A true one-person delta of 1 cannot appear as a published integer.
