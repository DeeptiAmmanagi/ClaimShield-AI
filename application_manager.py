
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "tools"))

from claim_database import (
    initialize_database,
    save_application,
    get_application,
    get_all_applications
)


def validate_application(application):

    required_fields = [
        "applicant_name",
        "age",
        "policy_type",
        "sum_insured",
        "declared_conditions",
        "medical_history"
    ]

    missing = [
        field for field in required_fields
        if field not in application
        or application[field] is None
        or application[field] == ""
    ]

    if missing:
        return False, missing

    if not isinstance(application["age"], int) or not 18 <= application["age"] <= 100:
        return False, ["age must be between 18 and 100"]

    if application["sum_insured"] <= 0:
        return False, ["sum_insured must be greater than zero"]

    if not isinstance(application["declared_conditions"], list):
        return False, ["declared_conditions must be a list"]

    return True, []


def submit_application(application, owner_user_id=None):

    valid, issues = validate_application(application)

    if not valid:
        return {
            "success": False,
            "issues": issues
        }

    application_id = save_application(application, owner_user_id=owner_user_id)

    return {
        "success": True,
        "application_id": application_id,
        "status": "SUBMITTED",
        "message": "Insurance application submitted successfully."
    }


def track_application(application_id):

    application = get_application(application_id)

    if not application:
        return {
            "found": False,
            "message": "Application ID not found."
        }

    return {
        "found": True,
        "application": application
    }


def list_applications():

    return get_all_applications()


if __name__ == "__main__":

    initialize_database()

    demo_application = {
        "applicant_name": "Demo Applicant",
        "age": 25,
        "email": "demo@example.com",
        "policy_type": "Individual Health Insurance",
        "sum_insured": 500000,
        "declared_conditions": [],
        "medical_history": "No conditions declared in this synthetic test.",
        "smoking_status": "Not provided"
    }

    print("\n========== CUSTOMER APPLICATION ==========")

    result = submit_application(demo_application)

    print(result)

    if result["success"]:

        application_id = result["application_id"]

        print("\n========== APPLICATION TRACKING ==========")
        print(track_application(application_id))

        print("\n========== ALL APPLICATIONS ==========")
        print(list_applications())
