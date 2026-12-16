
import os
import json
from pathlib import Path

from dotenv import load_dotenv
from crewai import Agent, Task, Crew, Process, LLM


PROJECT_ROOT = Path(__file__).resolve().parent.parent
POLICY_DIR = PROJECT_ROOT / "knowledge_base" / "policies"

load_dotenv(PROJECT_ROOT / ".env")

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("MODEL")

if not API_KEY:
    raise ValueError("GEMINI_API_KEY is missing from .env")

llm = LLM(
    model=MODEL,
    api_key=API_KEY
)


def load_available_policies():

    policies = []

    for file_path in POLICY_DIR.glob("*.json"):

        with open(file_path, "r", encoding="utf-8-sig") as file:
            policy = json.load(file)

        policies.append(policy)

    if not policies:
        raise ValueError("No policy JSON files found.")

    return policies


def create_policy_advisory_crew(customer_profile):

    policies = load_available_policies()

    advisor = Agent(
        role="Health Insurance Policy Advisor",
        goal=(
            "Understand customer requirements and compare "
            "available health insurance policies accurately."
        ),
        backstory=(
            "You are an experienced health insurance advisor. "
            "You explain insurance terms in simple language, "
            "compare coverage and exclusions, and help customers "
            "make informed decisions."
        ),
        llm=llm,
        verbose=True
    )

    comparison_task = Task(
        description=f"""
        Analyze the following customer profile:

        {json.dumps(customer_profile, indent=2)}

        Available synthetic insurance policies:

        {json.dumps(policies, indent=2)}

        Your responsibilities:

        1. Understand the customer's requirements.
        2. Compare all available policies.
        3. Examine sum insured, coverage, waiting periods,
           exclusions, co-payment and financial limits.
        4. Identify advantages and disadvantages.
        5. Recommend the most suitable available policy.
        6. Explain why it matches the customer's needs.
        7. Mention important limitations and missing information.

        IMPORTANT:
        - Use only the supplied policy information.
        - Never invent premiums or benefits.
        - If a premium is unavailable, explicitly say so.
        - Do not guarantee claim approval.
        - Clearly identify these as synthetic demo policies.
        - Explain technical terms in simple language.
        """,
        expected_output=(
            "A structured policy comparison, recommendation, "
            "advantages, limitations and important warnings."
        ),
        agent=advisor
    )

    crew = Crew(
        agents=[advisor],
        tasks=[comparison_task],
        process=Process.sequential,
        verbose=True
    )

    return crew


def recommend_policy(customer_profile):

    crew = create_policy_advisory_crew(customer_profile)

    return crew.kickoff()


if __name__ == "__main__":

    demo_customer = {
        "age": 25,
        "family_size": 1,
        "coverage_preference": "Hospitalisation and daycare",
        "budget_preference": "Affordable",
        "priority": "Low co-payment and reasonable waiting periods"
    }

    print("\n========== POLICY ADVISORY CREW ==========")

    result = recommend_policy(demo_customer)

    print("\n========== POLICY RECOMMENDATION ==========")
    print(result)
