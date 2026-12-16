
import json
from pathlib import Path


# Locate the project directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Locate the sample insurance policy
POLICY_PATH = (
    PROJECT_ROOT
    / "knowledge_base"
    / "policies"
    / "sample_policy.json"
)


def load_policy():
    """Load and return the insurance policy."""

    if not POLICY_PATH.exists():
        raise FileNotFoundError(
            f"Policy file not found: {POLICY_PATH}"
        )

    with open(POLICY_PATH, "r", encoding="utf-8-sig") as file:
        policy = json.load(file)

    return policy


def display_policy_summary():
    """Display important details from the policy."""

    policy = load_policy()

    print("\n========== CLAIMSHIELD POLICY READER ==========")

    print(f"\nPolicy: {policy['policy_name']}")
    print(f"Insurer: {policy['insurer']}")
    print(f"Policy ID: {policy['policy_id']}")

    print("\n--- Coverage ---")
    coverage = policy["coverage"]

    print(
        "Hospitalisation:",
        "Covered" if coverage["hospitalisation"] else "Not Covered"
    )
    print("Pre-hospitalisation:", coverage["pre_hospitalisation_days"], "days")
    print("Post-hospitalisation:", coverage["post_hospitalisation_days"], "days")

    print("\n--- Waiting Periods ---")
    waiting = policy["waiting_periods"]

    print("Initial Waiting Period:", waiting["initial_waiting_period_days"], "days")
    print("Pre-existing Disease:", waiting["pre_existing_disease_months"], "months")

    print("\n--- Financial Limits ---")
    limits = policy["financial_limits"]

    print(f"Sum Insured: ₹{policy['sum_insured']:,}")
    print(f"Room Rent Limit: ₹{limits['room_rent_limit_per_day']:,}")
    print(f"Co-payment: {limits['co_payment_percentage']}%")

    print("\n========== POLICY LOADED SUCCESSFULLY ==========")


if __name__ == "__main__":
    display_policy_summary()
