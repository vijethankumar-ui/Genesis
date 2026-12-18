"""Repeated-query leakage, collusion, and kinship metrics."""

from security_testing import privacy_attacks as privacy
from app.core import config


def test_unprotected_beacon_reads_every_genotype():
    result = privacy.unprotected_beacon(12)
    assert result["queries"] == 12 and result["bits_per_query"] == 1.0


def test_portuguese_insider_is_not_capped():
    result = privacy.portuguese_style_insider(12)
    assert result["queries"] == 12 and result["correct"] == 12 and result["blocked_over_budget"] == 0


def test_genesis_stops_at_the_public_cap_and_still_serves_utility():
    result = privacy.genesis_budget_beacon()
    assert result["utility_ok"]
    assert result["queries"] == config.QUESTIONS_PER_PERSON
    assert result["blocked_over_budget"] == 5
    assert result["correct"] == config.QUESTIONS_PER_PERSON


def test_unlinked_accounts_can_pool_until_the_lifetime_cap():
    result = privacy.collusion_without_link()
    assert result["unlinked_answers"] == 2 * config.QUESTIONS_PER_PERSON


def test_linked_accounts_cannot_mint_a_fresh_allowance():
    result = privacy.collusion_with_link()
    assert result["linked_answers"] == config.QUESTIONS_PER_PERSON
    assert result["second"] == 0
    assert result["first"] == config.QUESTIONS_PER_PERSON


def test_kinship_weighting_spends_the_relatives_budget():
    result = privacy.kinship_slows_relative()
    assert not result.get("skipped")
    assert result["slowed"]
