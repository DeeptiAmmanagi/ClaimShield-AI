
import os
import json
from pathlib import Path

from dotenv import load_dotenv
from crewai import Agent, Task, Crew, Process, LLM


PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env")

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("MODEL")

if not API_KEY:
    raise ValueError("GEMINI_API_KEY is missing from .env")

llm = LLM(
    model=MODEL,
    api_key=API_KEY
)


def check_application_completeness(application):

    required_fields = [
        "applicant_id",
        "age",
        "policy_type",
        "sum_insured",
        "declared_conditions",
        "medical_history"
    ]

    missing_fields = [
        field for field in required_fields
        if field not in application
        or application[field] is None
        or application[field] == ""
    ]

    if missing_fields:
        return {
            "status": "MORE_INFORMATION_REQUIRED",
            "missing_fields": missing_fields
        }

    return {
        "status": "READY_FOR_UNDERWRITING_REVIEW",
        "missing_fields": []
    }


def create_underwriting_crew(application):

    completeness = check_application_completeness(application)

    underwriter = Agent(
        role="Health Insurance Underwriting Analyst",
        goal=(
            "Review application information, identify missing details "
            "and explain factors requiring human underwriting review."
        ),
        backstory=(
            "You are a careful health insurance underwriting analyst. "
            "You examine application information, identify inconsistencies "
            "and explain why further review may be necessary. "
            "You never make unsupported assumptions."
        ),
        llm=llm,
        verbose=True
    )

    review_task = Task(
        description=f"""
        Review this synthetic insurance application:

        {json.dumps(application, indent=2)}

        Initial completeness check:

        {json.dumps(completeness, indent=2)}

        Your responsibilities:

        1. Summarise the application.
        2. Identify missing or unclear information.
        3. Identify declared information requiring verification.
        4. Explain what documents or medical information may be needed.
        5. Identify questions for a human underwriter.
        6. Provide a preliminary review recommendation.

        IMPORTANT:
        - Never invent medical facts.
        - Do not infer health conditions from age or other details.
        - Do not automatically approve or reject an applicant.
        - Do not use protected characteristics to recommend rejection.
        - Treat all medical information as confidential.
        - Clearly label this as a simulated assessment.
        - Final underwriting decisions require authorised human review.

        Possible preliminary statuses:

        MORE_INFORMATION_REQUIRED
        READY_FOR_UNDERWRITING_REVIEW
        MANUAL_REVIEW_REQUIRED
        """,
        expected_output=(
            "A structured underwriting review containing application "
            "summary, missing information, verification requirements "
            "and preliminary review status."
        ),
        agent=underwriter
    )

    return Crew(
        agents=[underwriter],
        tasks=[review_task],
        process=Process.sequential,
        verbose=True
    )


def review_application(application):

    crew = create_underwriting_crew(application)

    return crew.kickoff()


if __name__ == "__main__":

    demo_application = {
        "applicant_id": "DEMO-APP-001",
        "age": 25,
        "policy_type": "Individual Health Insurance",
        "sum_insured": 500000,
        "declared_conditions": [],
        "medical_history": "No conditions declared in this synthetic test",
        "previous_claims": [],
        "smoking_status": "Not provided"
    }

    print("\n========== UNDERWRITING CREW ==========")

    completeness = check_application_completeness(
        demo_application
    )

    print("\n========== COMPLETENESS CHECK ==========")
    print(json.dumps(completeness, indent=2))

    print("\n========== AI UNDERWRITING REVIEW ==========")

    result = review_application(demo_application)

    print("\n========== UNDERWRITING RESULT ==========")
    print(result)
