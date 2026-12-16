"""Master lifecycle event orchestrator for ClaimShield-A.

This CrewAI Flow coordinates and records lifecycle transitions. It does not
make insurance decisions or transfer money; those remain rule-based and
human-approved in the application.
"""
from pydantic import BaseModel, Field
from crewai.flow.flow import Flow, start, listen
from .claim_database import initialize_database, record_lifecycle_event


class LifecycleState(BaseModel):
    entity_type: str = "claim"
    entity_id: str = ""
    stage: str = ""
    details: str = ""
    owner_user_id: str = ""
    recorded_event_id: str = ""


class MasterLifecycleFlow(Flow[LifecycleState]):
    @start()
    def validate_transition(self):
        if not self.state.entity_id or not self.state.stage:
            raise ValueError("entity_id and stage are required for lifecycle orchestration")
        allowed = {"application", "policy", "preauthorization", "claim", "grievance", "settlement"}
        if self.state.entity_type not in allowed:
            raise ValueError(f"Unsupported lifecycle entity type: {self.state.entity_type}")
        return {"entity_type": self.state.entity_type, "entity_id": self.state.entity_id,
                "stage": self.state.stage, "details": self.state.details}

    @listen(validate_transition)
    def persist_transition(self, transition):
        initialize_database()
        self.state.recorded_event_id = record_lifecycle_event(
            transition["entity_type"], transition["entity_id"],
            transition["stage"], transition["details"]
        )
        return self.state.recorded_event_id


def record_stage(entity_type: str, entity_id: str, stage: str, details: str = ""):
    """Convenience entry point used by Streamlit workflows."""
    flow = MasterLifecycleFlow()
    flow.kickoff(inputs={"entity_type": entity_type, "entity_id": entity_id,
                         "stage": stage, "details": details})
    return flow.state.recorded_event_id
