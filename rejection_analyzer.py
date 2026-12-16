"""CrewAI-powered rejection analysis, loaded only when requested."""
import os
from pathlib import Path

from dotenv import load_dotenv
from crewai import Agent, Task, Crew, Process, LLM

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def analyze_rejection(assessment, policy):
    """Run a focused CrewAI analysis using the supplied assessment and policy."""
    load_dotenv(PROJECT_ROOT / ".env")
    api_key = os.getenv("GEMINI_API_KEY")
    model_name = os.getenv("MODEL")
    if not api_key or not model_name:
        raise ValueError("Gemini configuration missing in .env")

    llm = LLM(model=model_name, api_key=api_key, temperature=0.2)
    agent = Agent(
        role="Health Insurance Rejection Analyst",
        goal=(
            "Explain simulated health insurance claim rejections using only "
            "the supplied assessment and actual policy terms."
        ),
        backstory=(
            "You carefully examine policy clauses, waiting periods and claim "
            "decisions. You never invent policy terms or make unsupported legal conclusions."
        ),
        llm=llm,
        verbose=True,
    )
    task = Task(
        description=f"""
Analyze this simulated claim rejection.

CLAIM ASSESSMENT:
{assessment}

POLICY DETAILS:
{policy}

Explain the rejection reason, the relevant supplied policy condition, the
meaning in simple language, possible next steps, and what information still
needs human verification. Do not invent clauses, guarantee reversal, or give
legal advice. Clearly label the analysis as a simulation.
""",
        expected_output=(
            "A structured explanation of the rejection, supplied policy basis, "
            "next steps and items requiring human verification."
        ),
        agent=agent,
    )
    crew = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=True)
    return crew.kickoff()
