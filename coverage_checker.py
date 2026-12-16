
import calendar
from datetime import date

try:
    from .policy_reader import load_policy
except ImportError:
    from policy_reader import load_policy


def add_months(start_date, months):
    """Add calendar months without approximating them as 30 days."""

    month_index = start_date.month - 1 + months

    year = start_date.year + month_index // 12
    month = month_index % 12 + 1

    day = min(
        start_date.day,
        calendar.monthrange(year, month)[1]
    )

    return date(year, month, day)


def check_waiting_period(
    policy,
    policy_start_date,
    treatment_date,
    condition_type
):
    """
    Check whether the applicable waiting period has expired.

    condition_type:
        initial
        pre_existing
        specified
    """

    start = date.fromisoformat(policy_start_date)
    treatment = date.fromisoformat(treatment_date)

    if treatment < start:
        return {
            "eligible": False,
            "message": "Treatment date is before policy commencement."
        }

    waiting_periods = policy["waiting_periods"]

    if condition_type == "initial":
        waiting_days = waiting_periods[
            "initial_waiting_period_days"
        ]

        expiry_date = start.fromordinal(
            start.toordinal() + waiting_days
        )

    elif condition_type == "pre_existing":
        waiting_months = waiting_periods[
            "pre_existing_disease_months"
        ]

        expiry_date = add_months(start, waiting_months)

    elif condition_type == "specified":
        waiting_months = waiting_periods[
            "specified_disease_months"
        ]

        expiry_date = add_months(start, waiting_months)

    else:
        raise ValueError("Unknown condition type.")

    eligible = treatment >= expiry_date

    if eligible:
        message = "The applicable waiting period has expired."
    else:
        message = (
            f"Waiting period has not expired. "
            f"It ends on {expiry_date}."
        )

    return {
        "eligible": eligible,
        "condition_type": condition_type,
        "policy_start_date": start.isoformat(),
        "treatment_date": treatment.isoformat(),
        "waiting_period_expiry": expiry_date.isoformat(),
        "message": message
    }


if __name__ == "__main__":

    policy = load_policy()

    result = check_waiting_period(
        policy=policy,
        policy_start_date="2025-01-01",
        treatment_date="2027-03-01",
        condition_type="pre_existing"
    )

    print("\n========== CLAIMSHIELD COVERAGE CHECK ==========")

    for key, value in result.items():
        print(f"{key}: {value}")

    print("\n================================================")
