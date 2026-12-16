
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "tools"))

from claim_database import (
    initialize_database,
    get_application,
    update_application_status
)

from underwriting_crew import review_application


def review_saved_application(application_id):

    application = get_application(application_id)

    if not application:
        return {"success": False, "message": "Application not found."}

    # Map database fields to the Underwriting Crew's expected fields
    underwriting_input = {
        "applicant_id": application["application_id"],
        "applicant_name": application["applicant_name"],
        "age": application["age"],
        "email": application["email"],
        "policy_type": application["policy_type"],
        "sum_insured": application["sum_insured"],
        "declared_conditions": application["declared_conditions"],
        "medical_history": application["medical_history"],
        "smoking_status": application["smoking_status"]
    }

    print("\n========== UNDERWRITING CREW ==========")

    result = review_application(underwriting_input)

    notes = str(result)

    # AI review is not final approval or rejection.
    update_application_status(
        application_id,
        "PENDING_HUMAN_REVIEW",
        notes
    )

    return {
        "success": True,
        "application_id": application_id,
        "status": "PENDING_HUMAN_REVIEW",
        "underwriting_result": notes
    }


if __name__ == "__main__":

    initialize_database()

    # Test using the application created earlier
    result = review_saved_application("APP-D88B46A0")

    print("\n========== FINAL APPLICATION REVIEW ==========")
    print(result)
