from pydantic import BaseModel, Field
from crewai.flow.flow import Flow, start, listen
from .claim_database import initialize_database, save_claim, record_lifecycle_event
from .claim_assessor import assess_claim
from .rejection_analyzer import analyze_rejection
from .claim_tracker import add_claim_update

class ClaimState(BaseModel):
    claim_id: str = ""
    application_id: str = ""
    policy_id: str = ""
    preauth_id: str = ""
    owner_user_id: str = ""
    policy_sum_insured: float = 0.0
    policy_end_date: str = ""
    prior_claims_total: float = 0.0
    policy_terms: dict = Field(default_factory=dict)
    pdf_path: str = ""
    policy_start_date: str = ""
    condition_type: str = ""
    assessment: dict = Field(default_factory=dict)
    rejection_analysis: str = ""
    settlement: dict = Field(default_factory=dict)

class ClaimLifecycleFlow(Flow[ClaimState]):
    @start()
    def assess_claim_step(self):
        result = assess_claim(pdf_path=self.state.pdf_path,
            policy_start_date=self.state.policy_start_date,
            condition_type=self.state.condition_type,
            policy_sum_insured=self.state.policy_sum_insured or None,
            policy_terms=self.state.policy_terms or None,
            policy_end_date=self.state.policy_end_date or None,
            prior_claims_total=self.state.prior_claims_total)
        self.state.assessment = result
        return result

    @listen(assess_claim_step)
    def rejection_analysis_step(self, assessment):
        if assessment.get("status") == "REJECTED":
            try:
                from .policy_reader import load_policy
                policy = self.state.policy_terms or load_policy()
                result = analyze_rejection(assessment, policy)
                self.state.rejection_analysis = str(getattr(result, "raw", result))
            except Exception as exc:
                self.state.rejection_analysis = f"AI rejection analysis unavailable: {exc}"

    @listen(assess_claim_step)
    def persist_claim_step(self, assessment):
        initialize_database()
        self.state.claim_id = save_claim(assessment,
            application_id=self.state.application_id or None,
            policy_id=self.state.policy_id or None,
            preauth_id=self.state.preauth_id or None,
            owner_user_id=self.state.owner_user_id or None)
        record_lifecycle_event("claim", self.state.claim_id, "ASSESSMENT_COMPLETED", assessment.get("status", "UNKNOWN"))
        add_claim_update(self.state.claim_id, "CLAIM_SUBMITTED", "Claim submitted; automated assessment is preliminary and awaits human review.")
        add_claim_update(self.state.claim_id, "UNDER_REVIEW", assessment.get("reason", "Assessment completed."))
        # Deliberately do not create a settlement here. Human claim and settlement approval are separate steps.
        record_lifecycle_event("claim", self.state.claim_id, "HUMAN_REVIEW_REQUIRED", "No settlement created automatically.")
        return self.state.claim_id
