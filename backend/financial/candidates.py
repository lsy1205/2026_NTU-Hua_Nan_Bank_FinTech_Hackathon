"""Shared CandidateResult builders: reproducible candidate_id and plan constraints."""

from __future__ import annotations

import hashlib
import json


def candidate_id(kind: str, params: dict, state: dict, actions: list, expected_benefits: dict) -> str:
    """Hash of canonical tool parameters + base version + epoch (+ the resulting proposal).

    Identical inputs always give the same ID; any change in version, epoch, parameters or
    outcome gives a different one. An ID is not an authorization: C keeps a request-local
    registry of validated candidates.
    """
    payload = {
        "kind": kind,
        "params": params,
        "base_state_version": state["state_version"],
        "demo_epoch": state["demo_epoch"],
        "actions": actions,
        "expected_benefits": expected_benefits,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:32]
    return f"cand-{kind}-{digest}"


def goal_minimum_living(state: dict) -> int:
    """Minimum living liquidity declared by goals on living-purpose virtual accounts."""
    living = {va["virtual_account_id"] for va in state["virtual_accounts"] if va["purpose"] == "living"}
    return sum(g["minimum_liquid_minor"] for g in state["goals"] if g["virtual_account_id"] in living)


def build_constraints(state: dict, minimum_living_minor: int, max_transfer_cost_minor: int) -> dict:
    return {
        "minimum_living_minor": minimum_living_minor,
        "protected_virtual_accounts": sorted(
            va["virtual_account_id"] for va in state["virtual_accounts"] if va["protected"]
        ),
        "max_transfer_cost_minor": max_transfer_cost_minor,
    }


def candidate_result(
    *,
    cid: str,
    plan_type: str,
    state: dict,
    actions: list,
    expected_benefits: dict,
    constraints: dict,
    reasoning: list,
    alternatives: list,
) -> dict:
    return {
        "candidate_id": cid,
        "plan_type": plan_type,
        "base_state_version": state["state_version"],
        "demo_epoch": state["demo_epoch"],
        "actions": actions,
        "expected_benefits": expected_benefits,
        "constraints": constraints,
        "reasoning": reasoning,
        "alternatives": alternatives,
    }
