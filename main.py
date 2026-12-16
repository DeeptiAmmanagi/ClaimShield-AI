
import os
from dotenv import load_dotenv

from crewai import Agent, Task, Crew, Process, LLM

# Load environment variables
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
model_name = os.getenv("MODEL")

if not api_key or not model_name:
    raise ValueError("Gemini API key or model is missing in .env")

# Configure Gemini
gemini_llm = LLM(
    model=model_name,
    api_key=api_key,
    temperature=0.2
)

# Create our first agent
insurance_expert = Agent(
    role="Health Insurance Assistant",
    goal="Explain health insurance concepts clearly and accurately.",
    backstory=(
        "You are an insurance assistant who helps "
        "Indian policyholders understand health insurance."
    ),
    llm=gemini_llm,
    verbose=True
)

# Give the agent a task
insurance_task = Task(
    description=(
        "Explain the difference between cashless "
        "and reimbursement health insurance claims "
        "in India using a simple real-life example."
    ),
    expected_output=(
        "A simple explanation covering both claim types "
        "and one practical example."
    ),
    agent=insurance_expert
)

# Create and execute the crew
insurance_crew = Crew(
    agents=[insurance_expert],
    tasks=[insurance_task],
    process=Process.sequential,
    verbose=True
)

if __name__ == "__main__":
    result = insurance_crew.kickoff()
    print("\n========== GEMINI AGENT RESPONSE ==========\n")
    print(result)
