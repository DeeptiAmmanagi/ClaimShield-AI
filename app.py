
import tempfile
from pathlib import Path
from datetime import date, datetime

import streamlit as st

from tools.claim_flow import ClaimLifecycleFlow
from tools.settlement_processor import create_pending_settlement, approve_simulated_settlement, get_settlement
from tools.policy_advisor import recommend_policy
from tools.hospital_network import get_all_hospitals, search_hospitals, get_hospital
from tools.grievance_manager import (
    create_grievance, get_grievance, get_all_grievances, update_grievance_status
)
from tools.claim_tracker import (
    add_claim_update, get_claim_timeline, get_all_followups,
    get_latest_claim_status, get_claim_timeline_for_owner, CLAIM_STATUSES
)
from tools.policy_issuer import (
    issue_policy, get_policy, get_all_policies, get_policies_for_owner, generate_policy_pdf
)
from tools.preauthorization_manager import (
    submit_preauthorization, get_all_preauthorizations, get_preauthorization, get_preauthorizations_for_owner, get_preauthorization_for_owner
)
from tools.document_checklist import (
    get_required_documents, save_checklist, get_checklist, validate_checklist
)
from tools.document_vault import (
    store_claim_document, get_claim_documents, set_document_review_status,
    verify_document_integrity
)
from tools.claim_database import (
    initialize_database, get_all_applications, get_all_claims,
    get_application, get_application_for_owner, get_claim, get_claim_for_owner,
    get_claims_for_owner, update_application_status
)
from tools.application_manager import submit_application
from tools.application_review import review_saved_application
from tools.auth_manager import (
    initialize_auth_tables, user_count, create_user, authenticate,
    list_users, set_user_active, can_access_section
)

PROJECT_ROOT = Path(__file__).resolve().parent


st.set_page_config(
    page_title="ClaimShield-A",
    page_icon="🛡️",
    layout="wide"
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');

:root {
  --cs-bg: #0b1020;
  --cs-panel: #121a2b;
  --cs-panel-2: #172238;
  --cs-border: rgba(148,163,184,.16);
  --cs-text: #edf3ff;
  --cs-muted: #9aa9c2;
  --cs-blue: #4f8cff;
  --cs-cyan: #42d6d0;
}
html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
.stApp {
  background:
    radial-gradient(ellipse at 12% 0%, rgba(40,91,160,.18), transparent 34%),
    radial-gradient(ellipse at 95% 10%, rgba(28,155,166,.10), transparent 28%),
    var(--cs-bg);
  color: var(--cs-text);
}
[data-testid="stHeader"] { background: rgba(11,16,32,.82); }
[data-testid="stToolbar"] { right: 1rem; }
.block-container { padding-top: 2rem; padding-bottom: 3rem; max-width: 1500px; }
h1 { letter-spacing: -.045em; font-weight: 800 !important; color: #f5f8ff; }
h2, h3 { letter-spacing: -.025em; color: #e7efff; font-weight: 700 !important; }
p, label, .stCaption { color: #c2cde0; }
[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #10182a 0%, #0d1424 100%);
  border-right: 1px solid var(--cs-border);
}
[data-testid="stSidebar"] > div { padding-top: 1.2rem; }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color: #c2cde0; }
[data-testid="stTabs"] [data-baseweb="tab-list"] {
  gap: 7px; background: rgba(18,26,43,.92);
  border: 1px solid var(--cs-border); padding: 7px;
  border-radius: 14px; flex-wrap: wrap;
}
[data-testid="stTabs"] button[data-baseweb="tab"] {
  height: auto; min-height: 39px; border-radius: 10px;
  padding: 9px 14px; color: #aebbd0; font-weight: 600;
  border: 1px solid transparent; transition: all .18s ease;
}
[data-testid="stTabs"] button[data-baseweb="tab"]:hover {
  background: rgba(79,140,255,.12); color: #fff;
}
[data-testid="stTabs"] button[aria-selected="true"] {
  color: #fff !important; background: linear-gradient(135deg,#2868d9,#398eea) !important;
  box-shadow: 0 5px 18px rgba(45,111,220,.25);
}
[data-testid="stTabs"] [data-baseweb="tab-highlight"] { display:none; }
.stButton > button, .stFormSubmitButton > button, button[kind="primary"] {
  border: 1px solid rgba(99,157,255,.38) !important;
  color: #fff !important; font-weight: 700 !important;
  border-radius: 10px !important; min-height: 42px;
  padding: .55rem 1rem !important;
  background: linear-gradient(135deg,#2868d9,#398eea) !important;
  box-shadow: 0 5px 16px rgba(39,105,220,.18);
  transition: transform .16s ease, box-shadow .16s ease, filter .16s ease;
}
.stButton > button:hover, .stFormSubmitButton > button:hover {
  transform: translateY(-1px); filter: brightness(1.1);
  box-shadow: 0 8px 22px rgba(39,105,220,.30);
}
.stButton > button:focus, .stFormSubmitButton > button:focus { box-shadow: 0 0 0 3px rgba(79,140,255,.22); }
div[data-testid="stMetric"] {
  background: linear-gradient(145deg,rgba(25,38,61,.98),rgba(17,27,45,.98));
  border: 1px solid var(--cs-border); border-radius: 16px;
  padding: 17px 19px; box-shadow: 0 8px 24px rgba(0,0,0,.16);
}
[data-testid="stMetricLabel"] { color: #a9bad3 !important; font-weight: 600; }
[data-testid="stMetricValue"] { color: #f5f8ff !important; font-weight: 800; }
[data-testid="stDataFrame"], [data-testid="stTable"] {
  border: 1px solid var(--cs-border); border-radius: 13px; overflow: hidden;
}
[data-testid="stExpander"] {
  background: rgba(18,26,43,.72); border: 1px solid var(--cs-border);
  border-radius: 13px; overflow: hidden;
}
[data-testid="stAlert"] { border-radius: 12px; border: 1px solid var(--cs-border); }
input, textarea, [data-baseweb="select"] > div {
  border-radius: 9px !important;
}
[data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea,
[data-testid="stNumberInput"] input {
  background: #111b2d !important; color: #f2f6ff !important;
  border: 1px solid #2a3a55 !important; border-radius: 9px !important;
}
[data-testid="stTextInput"] input:focus, [data-testid="stTextArea"] textarea:focus {
  border-color: #4f8cff !important; box-shadow: 0 0 0 2px rgba(79,140,255,.15) !important;
}
hr { border-color: var(--cs-border) !important; }
[data-testid="stVerticalBlock"] > [data-testid="stHorizontalBlock"] { gap: 1rem; }
.cs-hero {
  padding: 22px 26px; border: 1px solid rgba(91,151,255,.24);
  border-radius: 18px; margin: 0 0 18px 0;
  background: linear-gradient(115deg,rgba(31,76,145,.35),rgba(17,40,64,.65) 58%,rgba(17,111,119,.20));
  box-shadow: 0 12px 32px rgba(0,0,0,.16);
}
.cs-kicker { color:#72d8df; text-transform:uppercase; letter-spacing:.14em; font-size:.72rem; font-weight:800; }
.cs-subtitle { color:#b9c8df; margin-top:5px; font-size:.96rem; }
[data-testid="stForm"] {
  background: rgba(18,26,43,.62); border: 1px solid var(--cs-border);
  padding: 18px; border-radius: 15px;
}
[data-testid="stFileUploader"] section {
  background: rgba(17,27,45,.75); border: 1px dashed #3b5274; border-radius: 12px;
}

.cs-dashboard-welcome {
  display:flex; align-items:center; justify-content:space-between; gap:1rem;
  padding:22px 25px; margin:0 0 18px 0; border-radius:18px;
  border:1px solid rgba(91,151,255,.25);
  background:linear-gradient(115deg,rgba(36,83,153,.34),rgba(17,39,63,.76) 62%,rgba(20,132,137,.16));
}
.cs-welcome-icon { display:flex; align-items:center; justify-content:center; width:68px; height:68px;
  flex:0 0 68px; border-radius:20px; font-size:2.2rem;
  background:linear-gradient(145deg,rgba(79,140,255,.22),rgba(66,214,208,.13));
  border:1px solid rgba(125,181,255,.25); }
.cs-queue-card { display:flex; align-items:center; gap:14px; padding:15px 16px; margin:.55rem 0;
  border:1px solid var(--cs-border); border-radius:14px; background:rgba(18,26,43,.72); }
.cs-queue-number { display:flex; align-items:center; justify-content:center; width:42px; height:42px;
  flex:0 0 42px; border-radius:12px; color:#fff; font-size:1.15rem; font-weight:800;
  background:linear-gradient(135deg,#2868d9,#269ba5); }
.cs-queue-card b { color:#edf3ff; }
.cs-queue-card span:not(.cs-queue-number) { color:#9eafc8; font-size:.84rem; }
footer { visibility: hidden; }
@media (max-width: 800px) {
  .block-container { padding-left: 1rem; padding-right: 1rem; }
  [data-testid="stTabs"] [data-baseweb="tab-list"] { gap: 4px; }
  [data-testid="stTabs"] button[data-baseweb="tab"] { padding: 7px 9px; font-size: .82rem; }
}
</style>
""", unsafe_allow_html=True)


initialize_database()
initialize_auth_tables()

# ---------------- AUTHENTICATION GATE ----------------
if "claimshield_user" not in st.session_state:
    st.session_state["claimshield_user"] = None

if user_count() == 0:
    st.title("🛡️ ClaimShield-A | Initial Admin Setup")
    st.warning("Create the first administrator account. This setup is available only while no user accounts exist.")
    with st.form("first_admin_setup"):
        admin_name = st.text_input("Administrator full name")
        admin_email = st.text_input("Administrator email")
        admin_password = st.text_input("Password (minimum 12 characters)", type="password")
        admin_confirm = st.text_input("Confirm password", type="password")
        setup_submit = st.form_submit_button("Create administrator", width="stretch")
    if setup_submit:
        if admin_password != admin_confirm:
            st.error("Passwords do not match.")
        else:
            try:
                create_user(admin_email, admin_name, admin_password, "admin")
                st.success("Administrator created. Sign in using your new credentials.")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))
    st.stop()

if st.session_state["claimshield_user"] is None:
    st.title("🛡️ ClaimShield-A | Secure Sign In")
    with st.form("claimshield_login"):
        login_email = st.text_input("Email address")
        login_password = st.text_input("Password", type="password")
        login_submit = st.form_submit_button("Sign in", width="stretch")
    if login_submit:
        user = authenticate(login_email, login_password)
        if user:
            st.session_state["claimshield_user"] = user
            st.rerun()
        else:
            st.error("Sign-in failed. Check your credentials, account status or temporary lockout.")
    st.caption("Access is restricted to registered ClaimShield-A users. Use synthetic data in this demonstration environment.")
    st.stop()

current_user = st.session_state["claimshield_user"]
with st.sidebar:
    st.success(f"Signed in: {current_user['full_name']}")
    st.caption(f"Role: {current_user['role'].replace('_', ' ').title()}")
    if st.button("Sign out", width="stretch"):
        st.session_state["claimshield_user"] = None
        st.rerun()

    if current_user["role"] == "admin":
        with st.expander("User access management"):
            with st.form("create_staff_user"):
                new_name = st.text_input("Full name", key="new_user_name")
                new_email = st.text_input("Email", key="new_user_email")
                new_role = st.selectbox("Role", ["underwriter", "claims_officer", "customer"])
                new_password = st.text_input("Temporary password (12+ characters)", type="password", key="new_user_password")
                create_user_submit = st.form_submit_button("Create user")
            if create_user_submit:
                try:
                    created = create_user(new_email, new_name, new_password, new_role, current_user["user_id"])
                    st.success(f"Created {created['email']} ({created['role']}).")
                except Exception as exc:
                    st.error(str(exc))
            users = list_users()
            if users:
                st.dataframe([{ "Email": u["email"], "Name": u["full_name"], "Role": u["role"], "Active": bool(u["is_active"]) } for u in users], hide_index=True, width="stretch")

st.markdown(
    """
    <div class="cs-hero">
      <div class="cs-kicker">AI-powered insurance operations</div>
      <h1 style="margin:.25rem 0 .15rem 0;">🛡️ ClaimShield-A</h1>
      <div class="cs-subtitle">Health Insurance Lifecycle Management · One connected workspace for applications, policies, claims and support.</div>
    </div>
    """,
    unsafe_allow_html=True
)

st.info(
    "DEMO ENVIRONMENT · Synthetic customer and policy data only. "
    "AI assessments are preliminary and require authorised human review."
)

SECTION_LABELS = {
    1: "Apply for Insurance",
    2: "Track Application",
    3: "Underwriting Review",
    4: "Dashboard",
    5: "File a Claim",
    6: "Policy Advisor",
    7: "Grievance & Appeal",
    8: "Claim Tracking",
    9: "Policy Issuance",
    10: "Cashless Pre-Auth",
    11: "Hospital Network",
}

allowed_sections = [
    section_id for section_id in SECTION_LABELS
    if can_access_section(current_user["role"], section_id)
]
# Compact workspace navigation: a long row of tabs was difficult to scan.
# Existing section IDs and permissions are preserved; only navigation presentation changes.
SECTION_ICONS = {
    1: "📝", 2: "🔎", 3: "🧾", 4: "📊", 5: "📤", 6: "🤝",
    7: "💬", 8: "📍", 9: "📄", 10: "🏥", 11: "🗺️",
}
with st.sidebar:
    st.markdown("---")
    st.markdown("### WORKSPACE")
    selected_section = st.radio(
        "Navigate",
        options=allowed_sections,
        format_func=lambda section_id: f"{SECTION_ICONS.get(section_id, '•')}  {SECTION_LABELS[section_id]}",
        label_visibility="collapsed",
        key="claimshield_workspace_nav",
    )
    st.caption("Choose a workspace to manage each stage of the insurance journey.")

tab_contexts = {selected_section: st.container()}

if current_user["role"] == "customer":
    st.info(
        "Customer workspace: submit applications, view your own application and claim progress, "
        "file claims against your issued policies, and request permitted support actions. "
        "All insurance decisions and payments shown here are simulations requiring human review."
    )



# ---------------- APPLICATION FORM ----------------

if 1 in tab_contexts:
    with tab_contexts[1]:
        st.header("New Insurance Application")

        with st.form("application_form"):

            name = st.text_input("Full Name")
            age = st.number_input("Age", min_value=18, max_value=100, value=25)
            email = st.text_input("Email Address")

            policy_type = st.selectbox(
                "Policy Type",
                [
                    "Individual Health Insurance",
                    "Family Floater Health Insurance",
                    "Senior Citizen Health Insurance"
                ]
            )

            sum_insured = st.selectbox(
                "Sum Insured (INR)",
                [100000, 300000, 500000, 1000000, 2000000]
            )

            conditions = st.text_input(
                "Declared Medical Conditions",
                placeholder="Enter conditions separated by commas, or leave blank"
            )

            medical_history = st.text_area(
                "Medical History"
            )

            smoking_status = st.selectbox(
                "Smoking Status",
                ["Not provided", "Yes", "No"]
            )

            submitted = st.form_submit_button(
                "Submit Application",
                width="stretch"
            )

            if submitted:

                if not name.strip():
                    st.error("Please enter your full name.")

                elif not email.strip():
                    st.error("Please enter your email address.")

                elif not medical_history.strip():
                    st.error("Please enter your medical history or explicitly state that none is declared.")

                else:

                    application = {
                        "applicant_name": name.strip(),
                        "age": int(age),
                        "email": email.strip(),
                        "policy_type": policy_type,
                        "sum_insured": float(sum_insured),
                        "declared_conditions": [
                            item.strip()
                            for item in conditions.split(",")
                            if item.strip()
                        ],
                        "medical_history": medical_history.strip(),
                        "smoking_status": smoking_status
                    }

                    result = submit_application(application, owner_user_id=current_user['user_id'])

                    if result["success"]:

                        st.success("Application submitted successfully!")

                        st.code(result["application_id"])

                        st.write("Status:", result["status"])

                        st.session_state["last_application_id"] = (
                            result["application_id"]
                        )

                    else:
                        st.error(str(result["issues"]))


    # ---------------- TRACK APPLICATION ----------------

if 2 in tab_contexts:
    with tab_contexts[2]:
        st.header("Track Your Application")

        application_id = st.text_input(
            "Enter Application ID",
            value=st.session_state.get("last_application_id", "")
        )

        if st.button("Track Application"):

            if current_user["role"] == "customer":
                application = get_application_for_owner(
                    application_id.strip(),
                    current_user["user_id"]
                )
            else:
                from tools.claim_database import get_application
                application = get_application(application_id.strip())

            if application:

                st.success("Application found!")

                st.write("**Applicant:**", application["applicant_name"])
                st.write("**Application ID:**", application["application_id"])
                st.write("**Policy:**", application["policy_type"])
                st.write("**Sum Insured:**", f"₹{application['sum_insured']:,.0f}")
                st.write("**Status:**", application["application_status"])

                if application["underwriting_notes"]:
                    st.text_area(
                        "Underwriting Notes",
                        application["underwriting_notes"],
                        height=200,
                        disabled=True
                    )

            else:
                st.error("Application not found. Check your Application ID.")

        if current_user["role"] == "customer":
            st.divider()
            st.subheader("My Issued Policies")
            customer_policies = get_policies_for_owner(current_user["user_id"])
            if customer_policies:
                for customer_policy in customer_policies:
                    with st.expander(
                        f"{customer_policy['policy_id']} — {customer_policy['status']}"
                    ):
                        st.write("**Application ID:**", customer_policy["application_id"])
                        st.write("**Policy Type:**", customer_policy["policy_type"])
                        st.write(
                            "**Sum Insured:**",
                            f"₹{float(customer_policy['sum_insured']):,.2f}"
                        )
                        st.write("**Start Date:**", customer_policy["start_date"])
                        st.write("**End Date:**", customer_policy["end_date"])
                        st.download_button(
                            "Download my simulated policy PDF",
                            data=generate_policy_pdf(customer_policy),
                            file_name=f"{customer_policy['policy_id']}.pdf",
                            mime="application/pdf",
                            key=f"customer_policy_pdf_{customer_policy['policy_id']}"
                        )
            else:
                st.info("No issued policies are linked to your account yet.")


    # ---------------- UNDERWRITING REVIEW ----------------

if 3 in tab_contexts:
    with tab_contexts[3]:
        st.header("Underwriting Management")

        applications = get_all_applications()

        if applications:

            application_options = {
                f"{a['applicant_name']} — {a['application_id']}": a["application_id"]
                for a in applications
            }

            selected = st.selectbox(
                "Select an application",
                list(application_options.keys())
            )

            selected_id = application_options[selected]

            if st.button("Run AI Underwriting Review"):

                try:
                    with st.spinner("CrewAI is reviewing the application..."):

                        result = review_saved_application(selected_id)

                    st.success("AI review completed.")

                    st.write("Status:", result["status"])

                    st.text_area(
                        "AI Underwriting Report",
                        result["underwriting_result"],
                        height=350
                    )

                except Exception as error:
                    st.error(f"Review failed: {error}")

        else:
            st.info("No applications have been submitted yet.")


    # ---------------- DASHBOARD ----------------

if 4 in tab_contexts:
    with tab_contexts[4]:
        st.markdown(
            """
            <div class="cs-dashboard-welcome">
              <div>
                <div class="cs-kicker">OPERATIONS OVERVIEW</div>
                <h2 style="margin:.25rem 0 .2rem 0;">Good to see you 👋</h2>
                <div class="cs-subtitle">A clear view of applications, claims and pending work.</div>
              </div>
              <div class="cs-welcome-icon">🛡️</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        applications = get_all_applications()
        claims = get_all_claims()
        policies = get_all_policies()

        pending = sum(1 for a in applications if a.get("application_status") == "PENDING_HUMAN_REVIEW")
        issued = len(policies)
        open_claims = sum(1 for c in claims if str(c.get("claim_status", "")).upper() not in {"SETTLED", "CLOSED"})

        metric_cols = st.columns(4)
        metric_cols[0].metric("Applications", len(applications), help="All submitted applications")
        metric_cols[1].metric("Issued policies", issued, help="Policies generated in this demo")
        metric_cols[2].metric("Total claims", len(claims), help="Claims recorded in the system")
        metric_cols[3].metric("Open claims", open_claims, help="Claims not marked settled or closed")

        left, right = st.columns([1.15, 1], gap="large")
        with left:
            st.subheader("Recent applications")
            if applications:
                app_rows = [{
                    "Application ID": a.get("application_id", "—"),
                    "Applicant": a.get("applicant_name", "—"),
                    "Policy type": a.get("policy_type", "—"),
                    "Status": str(a.get("application_status", "—")).replace("_", " ").title(),
                } for a in applications[:6]]
                st.dataframe(app_rows, hide_index=True, width="stretch")
            else:
                st.info("No applications yet. Submitted applications will appear here.")
        with right:
            st.subheader("Work queue")
            st.markdown(
                f"<div class='cs-queue-card'><span class='cs-queue-number'>{pending}</span><div><b>Applications awaiting human review</b><br><span>Require an authorised review before policy issuance.</span></div></div>",
                unsafe_allow_html=True,
            )
            st.markdown(
                f"<div class='cs-queue-card'><span class='cs-queue-number'>{open_claims}</span><div><b>Claims still in progress</b><br><span>Track assessment, grievance and settlement status.</span></div></div>",
                unsafe_allow_html=True,
            )
            st.caption("AI-generated analysis is preliminary. Final insurance decisions require human review.")

        st.subheader("Recent claims")
        if claims:
            claim_rows = [{
                "Claim ID": c.get("claim_id", "—"),
                "Patient": c.get("patient_name", "—"),
                "Hospital": c.get("hospital_name", "—"),
                "Bill amount": f"₹{float(c.get('bill_amount') or 0):,.0f}",
                "Status": str(c.get("claim_status", "—")).replace("_", " ").title(),
            } for c in claims[:6]]
            st.dataframe(claim_rows, hide_index=True, width="stretch")
        else:
            st.info("No claims have been filed yet.")
    # ---------------- FILE A CLAIM ----------------

if 5 in tab_contexts:
    with tab_contexts[5]:
        st.header("File a Health Insurance Claim")

        st.info(
            "Upload a hospital bill to run a simulated claim assessment. "
            "Use synthetic documents only."
        )

        uploaded_file = st.file_uploader(
            "Upload Hospital Bill (PDF)",
            type=["pdf"]
        )

        issued_policies = (
            get_policies_for_owner(current_user["user_id"])
            if current_user["role"] == "customer"
            else get_all_policies()
        )
        if not issued_policies:
            st.warning("No simulated policies have been issued yet. Issue a policy before filing a linked claim.")
            selected_policy = None
            policy_start_date = None
            selected_preauth_id = ""
        else:
            policy_options = {
                f"{p['policy_id']} — {p['applicant_name']} (₹{float(p['sum_insured']):,.0f})": p
                for p in issued_policies
            }
            selected_policy_label = st.selectbox(
                "Select Issued Policy",
                list(policy_options.keys()),
                key="claim_policy_selection"
            )
            selected_policy = policy_options[selected_policy_label]
            policy_start_date = date.fromisoformat(selected_policy["start_date"])
            st.caption(
                f"Linked application: {selected_policy['application_id']} · "
                f"Policy period: {selected_policy['start_date']} to {selected_policy['end_date']}"
            )

            available_preauths = (
                get_preauthorizations_for_owner(current_user["user_id"])
                if current_user["role"] == "customer"
                else get_all_preauthorizations()
            )
            matching_preauths = [
                item for item in available_preauths
                if item["policy_id"] == selected_policy["policy_id"]
            ]
            preauth_options = {"No pre-authorisation reference": ""}
            preauth_options.update({
                f"{item['preauth_id']} — {item['hospital_name']} — {item['status']}": item["preauth_id"]
                for item in matching_preauths
            })
            selected_preauth_label = st.selectbox(
                "Link Pre-Authorisation (optional)",
                list(preauth_options.keys()),
                key="claim_preauth_selection"
            )
            selected_preauth_id = preauth_options[selected_preauth_label]

        condition_type = st.selectbox(
            "Condition Category",
            [
                "initial",
                "pre_existing",
                "specified"
            ],
            format_func=lambda x: {
                "initial": "Initial Waiting Period",
                "pre_existing": "Pre-existing Disease",
                "specified": "Specified Disease"
            }[x]
        )

        if st.button("Submit Claim for Assessment", width="stretch"):

            if uploaded_file is None:
                st.error("Please upload a hospital bill PDF.")

            elif selected_policy is None:
                st.error("An issued policy is required before filing a linked claim.")

            else:

                temp_path = None

                try:
                    with tempfile.NamedTemporaryFile(
                        delete=False,
                        suffix=".pdf"
                    ) as temp_file:

                        temp_file.write(uploaded_file.getvalue())
                        temp_path = Path(temp_file.name)

                    with st.spinner(
                        "Processing documents and assessing your claim..."
                    ):

                        flow = ClaimLifecycleFlow()

                        flow.kickoff(
                            inputs={
                                "pdf_path": str(temp_path),
                                "policy_start_date": policy_start_date.isoformat(),
                                "policy_end_date": selected_policy.get("end_date", ""),
                                "condition_type": condition_type,
                                "application_id": selected_policy["application_id"],
                                "policy_id": selected_policy["policy_id"],
                                "preauth_id": selected_preauth_id,
                                "policy_sum_insured": float(selected_policy["sum_insured"]),
                                "owner_user_id": (
                                    (
                                        get_application_for_owner(
                                            selected_policy["application_id"],
                                            current_user["user_id"]
                                        )
                                        if current_user["role"] == "customer"
                                        else get_application(selected_policy["application_id"])
                                    ) or {}
                                ).get(
                                    "owner_user_id",
                                    current_user["user_id"] if current_user["role"] == "customer" else ""
                                ),
                                "policy_terms": selected_policy.get("policy_terms") or {}
                            }
                        )

                    result = flow.state.assessment

                    st.success("Claim assessment completed!")

                    st.subheader("Claim Reference")

                    st.code(flow.state.claim_id)

                    st.subheader("Assessment Result")

                    st.write("**Status:**", result.get("status", "Unknown"))

                    st.write("**Patient:**", result.get("patient_name", "Not extracted"))

                    st.write("**Hospital:**", result.get("hospital_name", "Not extracted"))

                    st.write(
                        "**Bill Amount:**",
                        f"₹{result.get('bill_amount', 0):,.2f}"
                    )

                    st.write(
                        "**Reason:**",
                        result.get("reason", "No reason provided.")
                    )

                    if flow.state.rejection_analysis:
                        st.subheader("AI Rejection Analysis")
                        st.markdown(flow.state.rejection_analysis)

                    if result.get("status") in {"APPROVED", "PARTIAL"}:
                        try:
                            proposal = create_pending_settlement(result, flow.state.claim_id)
                            st.info("Settlement proposal saved for authorised human approval. No payment has been made.")
                            st.write("Settlement reference:", proposal.get("settlement_reference"))
                        except Exception as settlement_error:
                            st.warning(f"Settlement proposal not created: {settlement_error}")

                    st.warning(
                        "This is a simulated assessment, not an actual insurer "
                        "decision or payment. Human review is required."
                    )

                except Exception as error:
                    st.error(f"Claim processing failed: {error}")

                finally:
                    if temp_path and temp_path.exists():
                        temp_path.unlink()

        st.divider()

        st.subheader("Claim Document Evidence Vault")
        st.caption(
            "Upload synthetic demonstration documents against a saved Claim ID. "
            "Files are stored locally; uploads are not automatically treated as verified."
        )

        evidence_claim_id = st.text_input(
            "Claim ID for evidence upload",
            key="evidence_claim_id"
        )

        if evidence_claim_id.strip():
            evidence_claim = get_claim(evidence_claim_id.strip())
            if not evidence_claim:
                st.warning("Claim ID not found. Create the claim before uploading evidence.")
            else:
                evidence_type = st.selectbox(
                    "Document type",
                    get_required_documents("Reimbursement") + [
                        "Other supporting document"
                    ],
                    key="evidence_document_type"
                )
                evidence_file = st.file_uploader(
                    "Choose PDF, JPG or PNG (maximum 15 MB)",
                    type=["pdf", "jpg", "jpeg", "png"],
                    key="evidence_file_upload"
                )
                if st.button("Upload claim evidence", key="upload_claim_evidence"):
                    if evidence_file is None:
                        st.error("Choose a document before uploading.")
                    else:
                        try:
                            saved_document = store_claim_document(
                                claim_id=evidence_claim_id.strip(),
                                document_type=evidence_type,
                                original_filename=evidence_file.name,
                                content=evidence_file.getvalue(),
                                content_type=evidence_file.type or "application/octet-stream"
                            )
                            st.success(
                                f"Document saved. Reference: {saved_document['document_id']}"
                            )
                            st.info("Review status: PENDING_REVIEW. A reviewer must inspect it.")
                        except Exception as error:
                            st.error(f"Document upload failed: {error}")

                evidence_records = get_claim_documents(evidence_claim_id.strip())
                if evidence_records:
                    st.write("**Uploaded evidence**")
                    st.dataframe(
                        [
                            {
                                "Document ID": item["document_id"],
                                "Type": item["document_type"],
                                "Filename": item["original_filename"],
                                "Size (bytes)": item["file_size"],
                                "Review status": item["review_status"],
                                "Uploaded": item["created_at"]
                            }
                            for item in evidence_records
                        ],
                        width="stretch",
                        hide_index=True
                    )
                    selected_document_id = st.selectbox(
                        "Select document for integrity/review action",
                        [item["document_id"] for item in evidence_records],
                        key="review_evidence_document"
                    )
                    selected_record = next(
                        item for item in evidence_records
                        if item["document_id"] == selected_document_id
                    )
                    integrity = verify_document_integrity(selected_document_id)
                    if integrity["intact"]:
                        st.success("Stored file integrity check passed (SHA-256).")
                    else:
                        st.error("Stored file integrity check failed or file is missing.")
                    st.caption(
                        "SHA-256: " + selected_record["sha256"]
                    )
                    review_note = st.text_input(
                        "Reviewer note (required to record a decision)",
                        key="evidence_review_note"
                    )
                    review_col1, review_col2 = st.columns(2)
                    with review_col1:
                        if st.button("Mark as verified", key="verify_evidence"):
                            if not review_note.strip():
                                st.error("Enter a reviewer note before verification.")
                            elif not integrity["intact"]:
                                st.error("Cannot verify a missing or modified file.")
                            else:
                                set_document_review_status(
                                    selected_document_id, "VERIFIED", review_note.strip()
                                )
                                st.success("Document marked VERIFIED in the demonstration workflow.")
                                st.rerun()
                    with review_col2:
                        if st.button("Reject document", key="reject_evidence"):
                            if not review_note.strip():
                                st.error("Enter a reviewer note before rejection.")
                            else:
                                set_document_review_status(
                                    selected_document_id, "REJECTED", review_note.strip()
                                )
                                st.warning("Document marked REJECTED in the demonstration workflow.")
                                st.rerun()

        st.divider()
        st.subheader("Claim Document Checklist")

        checklist_claim_id = st.text_input(
            "Claim ID for document checklist",
            key="document_checklist_claim_id"
        )

        claim_type = st.selectbox(
            "Claim Type",
            ["Reimbursement", "Cashless"],
            key="document_claim_type"
        )

        accident_case = st.checkbox(
            "Is this an accident-related claim?",
            key="document_accident_case"
        )

        if checklist_claim_id.strip():

            checklist_claim = get_claim(checklist_claim_id.strip())

            if not checklist_claim:

                st.warning(
                    "Save the claim first before maintaining its checklist."
                )

            else:

                required_documents = get_required_documents(
                    claim_type,
                    accident_case
                )

                saved_status = get_checklist(
                    checklist_claim_id.strip()
                )

                st.write(
                    "Mark each document that has been collected and verified."
                )

                document_status = {}

                for document in required_documents:

                    document_status[document] = st.checkbox(
                        document,
                        value=saved_status.get(document, False),
                        key=f"doc_{checklist_claim_id}_{document}"
                    )

                if st.button(
                    "Save Document Checklist",
                    key="save_document_checklist"
                ):

                    save_checklist(
                        checklist_claim_id.strip(),
                        document_status
                    )

                    st.success("Document checklist saved.")

                validation = validate_checklist(document_status)

                st.progress(
                    validation["available_count"]
                    / validation["total_count"]
                )

                st.write(
                    f"Documents collected: "
                    f"{validation['available_count']} / "
                    f"{validation['total_count']}"
                )

                if validation["complete"]:

                    st.success("All checklist items are marked collected.")

                else:

                    st.warning("Some documents are still outstanding.")

                    for missing_document in validation["missing_documents"]:
                        st.write(f"- {missing_document}")

                st.caption(
                    "This checklist records user-confirmed document availability. "
                    "It does not inspect or verify the contents of each document. "
                    "Actual requirements depend on the insurer and policy."
                )

    # ---------------- POLICY ADVISOR ----------------

if 6 in tab_contexts:
    with tab_contexts[6]:
        st.header("AI Health Insurance Policy Advisor")

        st.info(
            "Compare available synthetic policies based on your requirements."
        )

        with st.form("policy_advisor_form"):

            age = st.number_input(
                "Your Age",
                min_value=18,
                max_value=100,
                value=25
            )

            family_size = st.number_input(
                "Family Members",
                min_value=1,
                max_value=15,
                value=1
            )

            coverage = st.selectbox(
                "Preferred Coverage",
                [
                    "Hospitalisation",
                    "Hospitalisation and daycare",
                    "Comprehensive coverage"
                ]
            )

            budget = st.selectbox(
                "Budget Preference",
                ["Affordable", "Moderate", "Flexible"]
            )

            priority = st.selectbox(
                "Your Priority",
                [
                    "Low co-payment",
                    "Shorter waiting periods",
                    "Higher sum insured",
                    "Fewer exclusions"
                ]
            )

            submitted = st.form_submit_button(
                "Get AI Policy Recommendation",
                width="stretch"
            )

        if submitted:

            customer_profile = {
                "age": age,
                "family_size": family_size,
                "coverage_preference": coverage,
                "budget_preference": budget,
                "priority": priority
            }

            try:
                with st.spinner("AI Advisor is comparing policies..."):

                    result = recommend_policy(customer_profile)

                st.subheader("AI Policy Recommendation")
                st.markdown(str(result))

                st.warning(
                    "Demonstration recommendation based on synthetic policies. "
                    "Verify actual policy documents before purchasing."
                )

            except Exception as error:
                st.error(f"Policy recommendation failed: {error}")



    # ---------------- GRIEVANCE & APPEAL ----------------

if 7 in tab_contexts:
    with tab_contexts[7]:
        st.header("Grievance & Ombudsman Assistance")

        st.info(
            "Prepare an AI-assisted complaint draft for a simulated claim. "
            "The customer must review and submit it independently."
        )

        with st.form("grievance_form"):

            claim_id = st.text_input("Claim ID")

            grievance_type = st.selectbox(
                "Grievance Category",
                [
                    "Claim Rejection",
                    "Partial Claim Settlement",
                    "Claim Processing Delay",
                    "Incorrect Claim Assessment",
                    "Other"
                ]
            )

            complaint = st.text_area(
                "Describe your complaint",
                placeholder="Explain what happened and what resolution you are requesting..."
            )

            submitted = st.form_submit_button(
                "Generate Grievance Draft",
                width="stretch"
            )

        if submitted:

            if not claim_id.strip() or not complaint.strip():
                st.error("Please enter the Claim ID and complaint details.")

            else:

                claim = get_claim(claim_id.strip())

                if not claim:
                    st.error("Claim ID not found.")

                else:
                    try:
                        with st.spinner("CrewAI is preparing your grievance..."):

                            result = create_grievance(
                                claim,
                                complaint,
                                grievance_type
                            )

                        st.success("Grievance draft generated and saved!")

                        st.write("Grievance ID:")
                        st.code(result["grievance_id"])

                        st.subheader("AI-Generated Grievance Letter")
                        st.text_area(
                            "Review your letter",
                            result["draft"],
                            height=400
                        )

                        st.warning(
                            "This is a draft. Review all facts and submit "
                            "it through the insurer's official grievance channel."
                        )

                    except Exception as error:
                        st.error(f"Grievance generation failed: {error}")

        st.divider()

        st.subheader("Track Grievances")

        grievances = get_all_grievances()

        if grievances:

            selected_grievance = st.selectbox(
                "Select Grievance",
                grievances,
                format_func=lambda g: (
                    f"{g['grievance_id']} — {g['claim_id']} — {g['status']}"
                )
            )

            st.write("**Claim ID:**", selected_grievance["claim_id"])
            st.write("**Current Status:**", selected_grievance["status"])

            new_status = st.selectbox(
                "Update status",
                [
                    "DRAFT",
                    "SUBMITTED_BY_CUSTOMER",
                    "INSURER_RESPONSE_RECEIVED",
                    "ESCALATION_PREPARED",
                    "CLOSED"
                ],
                index=[
                    "DRAFT",
                    "SUBMITTED_BY_CUSTOMER",
                    "INSURER_RESPONSE_RECEIVED",
                    "ESCALATION_PREPARED",
                    "CLOSED"
                ].index(selected_grievance["status"])
            )

            if st.button("Update Grievance Status"):

                if update_grievance_status(
                    selected_grievance["grievance_id"],
                    new_status
                ):
                    st.success("Grievance status updated.")
                    st.rerun()

        else:
            st.info("No grievances have been created yet.")

        st.caption(
            "Ombudsman escalation is not automatic. Eligibility and applicable "
            "timelines must be verified against current official rules. "
            "This application does not submit complaints externally."
        )

    # ---------------- CLAIM TRACKING ----------------

if 8 in tab_contexts:
    with tab_contexts[8]:
        st.header("Claim Tracking & Follow-up Management")

        if current_user["role"] == "customer":
            st.caption("Your claims and their latest recorded progress.")
            customer_claims = get_claims_for_owner(current_user["user_id"])

            if not customer_claims:
                st.info("No claims have been filed under your account yet.")
            else:
                for customer_claim in customer_claims:
                    claim_id = customer_claim["claim_id"]
                    with st.expander(
                        f"{claim_id} — {customer_claim.get('status', 'STATUS UNAVAILABLE')}",
                        expanded=False
                    ):
                        st.write("**Hospital:**", customer_claim.get("hospital_name") or "Not available")
                        st.write("**Bill amount:**", f"₹{float(customer_claim.get('bill_amount') or 0):,.2f}")
                        st.write("**Estimated payable:**", f"₹{float(customer_claim.get('estimated_payable') or 0):,.2f}")
                        st.write("**Last updated:**", customer_claim.get("updated_at") or "Not available")
                        st.markdown("**Claim timeline**")
                        timeline = get_claim_timeline_for_owner(
                            claim_id, current_user["user_id"]
                        )
                        if timeline:
                            for event in timeline:
                                st.write(
                                    f"**{event.get('status', 'Update')}** — "
                                    f"{event.get('created_at', '')}"
                                )
                                if event.get("notes"):
                                    st.caption(event["notes"])
                        else:
                            st.caption("No tracking events have been recorded yet.")
        else:

            st.subheader("Human Claim & Settlement Review")
            review_claims = get_all_claims()
            pending_review_claims = [c for c in review_claims if c.get("claim_status") in {"APPROVED", "PARTIAL", "REJECTED", "MANUAL_REVIEW"}]
            if pending_review_claims:
                review_options = {f"{c['claim_id']} — {c.get('claim_status')} — ₹{float(c.get('bill_amount') or 0):,.2f}": c for c in pending_review_claims}
                review_label = st.selectbox("Select claim for human review", list(review_options), key="human_claim_review_select")
                review_claim = review_options[review_label]
                st.write("**Assessment reason:**", review_claim.get("rejection_reason") or "No reason recorded")
                review_note = st.text_input("Reviewer decision note", key="human_claim_review_note")
                if review_claim.get("claim_status") in {"APPROVED", "PARTIAL"}:
                    pending = get_settlement(review_claim["claim_id"])
                    if pending and pending.get("settlement_status") == "PENDING_HUMAN_APPROVAL":
                        st.write(f"Proposed insurer payable: ₹{float(pending['insurer_payable']):,.2f}")
                        if st.button("Approve simulated settlement", key="approve_sim_settlement"):
                            try:
                                approved = approve_simulated_settlement(review_claim["claim_id"], current_user["user_id"], review_note)
                                add_claim_update(review_claim["claim_id"], "SETTLED", "Human-approved simulated settlement recorded. No funds transferred.")
                                st.success(f"Simulated settlement approved: {approved['settlement_reference']}")
                                st.rerun()
                            except Exception as exc:
                                st.error(str(exc))
                    elif pending and pending.get("settlement_status") == "SIMULATED_SUCCESS":
                        st.success("Settlement already human-approved (simulation).")
                    else:
                        st.caption("No settlement proposal exists for this claim yet.")
                else:
                    st.info("This claim requires manual assessment. Do not approve a settlement from this screen.")
            else:
                st.info("No claims are currently available for human review.")

            st.divider()
            st.info(
                "Maintain claim progress, record important updates, "
                "and schedule your next follow-up."
            )

            st.subheader("Add a Claim Update")

            with st.form("claim_tracking_form"):

                tracking_claim_id = st.text_input(
                    "Enter Claim ID",
                    key="tracking_claim_id"
                )

                tracking_status = st.selectbox(
                    "Current Claim Status",
                    CLAIM_STATUSES
                )

                tracking_notes = st.text_area(
                    "Update Notes",
                    placeholder=(
                        "Example: Documents submitted to insurer. "
                        "Waiting for claim assessment."
                    )
                )

                set_follow_up = st.checkbox(
                    "Schedule a follow-up date"
                )

                follow_up_date = None

                if set_follow_up:
                    follow_up_date = st.date_input(
                        "Next Follow-up Date",
                        min_value=date.today()
                    )

                save_update = st.form_submit_button(
                    "Save Claim Update",
                    width="stretch"
                )

            if save_update:

                if not tracking_claim_id.strip():
                    st.error("Please enter a Claim ID.")

                else:

                    existing_claim = get_claim(
                        tracking_claim_id.strip()
                    )

                    if not existing_claim:
                        st.error("Claim ID not found in the claims database.")

                    else:

                        try:

                            event_id = add_claim_update(
                                claim_id=tracking_claim_id.strip(),
                                status=tracking_status,
                                notes=tracking_notes,
                                follow_up_date=follow_up_date
                            )

                            st.success(
                                f"Claim update saved! Event ID: {event_id}"
                            )

                            st.rerun()

                        except Exception as error:
                            st.error(f"Could not save update: {error}")

            st.divider()

            # CLAIM TIMELINE

            st.subheader("Claim History")

            history_claim_id = st.text_input(
                "Enter Claim ID to view its timeline",
                key="history_claim_id"
            )

            if history_claim_id.strip():

                history_claim = get_claim(history_claim_id.strip())

                if not history_claim:
                    st.warning("No claim found with this ID.")

                else:

                    timeline = get_claim_timeline(
                        history_claim_id.strip()
                    )

                    latest_status = get_latest_claim_status(
                        history_claim_id.strip()
                    )

                    if latest_status:
                        st.metric(
                            "Latest Recorded Status",
                            latest_status.replace("_", " ")
                        )

                    if timeline:

                        for event in timeline:

                            with st.container(border=True):

                                st.write(
                                    "**Status:**",
                                    event["status"].replace("_", " ")
                                )

                                st.caption(
                                    f"Recorded: {event['created_at']}"
                                )

                                if event["notes"]:
                                    st.write(event["notes"])

                                if event["follow_up_date"]:

                                    due_date = date.fromisoformat(
                                        event["follow_up_date"]
                                    )

                                    if due_date < date.today():
                                        st.error(
                                            f"Follow-up overdue since {due_date}"
                                        )

                                    elif due_date == date.today():
                                        st.warning(
                                            "Follow-up is due today."
                                        )

                                    else:
                                        st.info(
                                            f"Next follow-up: {due_date}"
                                        )

                    else:
                        st.info(
                            "No tracking updates have been recorded "
                            "for this claim yet."
                        )

            st.divider()

            # FOLLOW-UP OVERVIEW

            st.subheader("Follow-up Overview")

            followups = get_all_followups()

            if followups:

                today = date.today()

                overdue = [
                    item for item in followups
                    if date.fromisoformat(item["follow_up_date"]) < today
                ]

                due_today = [
                    item for item in followups
                    if date.fromisoformat(item["follow_up_date"]) == today
                ]

                upcoming = [
                    item for item in followups
                    if date.fromisoformat(item["follow_up_date"]) > today
                ]

                col1, col2, col3 = st.columns(3)

                col1.metric("Overdue", len(overdue))
                col2.metric("Due Today", len(due_today))
                col3.metric("Upcoming", len(upcoming))

                for item in followups:

                    due_date = date.fromisoformat(
                        item["follow_up_date"]
                    )

                    with st.container(border=True):

                        st.write(
                            f"**Claim:** {item['claim_id']}"
                        )

                        st.write(
                            f"**Status:** {item['status'].replace('_', ' ')}"
                        )

                        st.write(
                            f"**Follow-up Date:** {due_date}"
                        )

                        if due_date < today:
                            st.error("Overdue follow-up")

                        elif due_date == today:
                            st.warning("Due today")

                        else:
                            st.info("Upcoming follow-up")

            else:
                st.info("No follow-ups have been scheduled yet.")

            st.caption(
                "This is a user-maintained tracking log. It does not connect "
                "to insurer systems, send notifications, or verify actual "
                "claim status."
            )


    # ---------------- POLICY ISSUANCE ----------------

if 9 in tab_contexts:
    with tab_contexts[9]:
        st.header("Policy Issuance Centre")

        st.info(
            "Convert a human-approved insurance application into a "
            "simulated policy and generate a downloadable policy schedule."
        )

        st.subheader("Review Application")

        issuance_app_id = st.text_input(
            "Enter Application ID",
            key="issuance_app_id"
        )

        if issuance_app_id.strip():

            application = get_application(issuance_app_id.strip())

            if not application:
                st.error("Application not found.")

            else:

                st.write("**Applicant:**", application["applicant_name"])
                st.write("**Policy Type:**", application["policy_type"])
                st.write(
                    "**Sum Insured:**",
                    f"₹{float(application['sum_insured']):,.2f}"
                )
                st.write(
                    "**Application Status:**",
                    application["application_status"]
                )

                if application["application_status"] == "POLICY_ISSUED":

                    policies = [
                        p for p in get_all_policies()
                        if p["application_id"] == issuance_app_id.strip()
                    ]

                    if policies:
                        policy = policies[0]

                        st.success("Policy has already been issued.")

                        st.write("**Policy Number:**", policy["policy_id"])

                        st.download_button(
                            "Download Policy PDF",
                            data=generate_policy_pdf(policy),
                            file_name=f"{policy['policy_id']}.pdf",
                            mime="application/pdf"
                        )

                elif application["application_status"] == "PENDING_HUMAN_REVIEW":

                    st.warning(
                        "AI underwriting review is complete, but human "
                        "approval is still required."
                    )

                    st.subheader("Human Underwriting Approval")

                    st.caption(
                        "Only an authorized reviewer should approve after "
                        "checking the application and underwriting findings."
                    )

                    human_approval = st.checkbox(
                        "I have reviewed this application and explicitly "
                        "approve it for simulated policy issuance."
                    )

                    policy_start = st.date_input(
                        "Policy Start Date",
                        value=date.today(),
                        key="policy_start_date"
                    )

                    policy_end = st.date_input(
                        "Policy End Date",
                        value=date.today().replace(
                            year=date.today().year + 1
                        ),
                        key="policy_end_date"
                    )

                    if st.button(
                        "Approve & Issue Simulated Policy",
                        width="stretch"
                    ):

                        if not human_approval:
                            st.error("Human approval confirmation is required.")

                        elif policy_end <= policy_start:
                            st.error("End date must be after start date.")

                        else:

                            try:

                                update_application_status(
                                    issuance_app_id.strip(),
                                    "APPROVED_BY_HUMAN",
                                    "Explicit human approval recorded in "
                                    "the ClaimShield-A demonstration."
                                )

                                policy = issue_policy(
                                    issuance_app_id.strip(),
                                    policy_start,
                                    policy_end
                                )

                                st.success(
                                    "Simulated policy issued successfully!"
                                )

                                st.write("**Policy Number:**", policy["policy_id"])

                                st.write(
                                    "**Policyholder:**",
                                    policy["applicant_name"]
                                )

                                st.write(
                                    "**Coverage Amount:**",
                                    f"₹{float(policy['sum_insured']):,.2f}"
                                )

                                st.download_button(
                                    "Download Policy PDF",
                                    data=generate_policy_pdf(policy),
                                    file_name=f"{policy['policy_id']}.pdf",
                                    mime="application/pdf"
                                )

                            except Exception as error:
                                st.error(f"Policy issuance failed: {error}")

                else:

                    st.warning(
                        "This application is not yet eligible for issuance. "
                        "Complete the underwriting review and obtain "
                        "PENDING_HUMAN_REVIEW status first."
                    )

        st.divider()

        st.subheader("Issued Policies")

        policies = get_all_policies()

        if policies:

            st.dataframe(
                [
                    {
                        "Policy Number": p["policy_id"],
                        "Application ID": p["application_id"],
                        "Policyholder": p["applicant_name"],
                        "Sum Insured": f"₹{float(p['sum_insured']):,.2f}",
                        "Start Date": p["start_date"],
                        "End Date": p["end_date"],
                        "Status": p["status"]
                    }
                    for p in policies
                ],
                width="stretch",
                hide_index=True
            )

        else:
            st.info("No policies have been issued yet.")

        st.caption(
            "All policy numbers and documents generated here are simulated. "
            "No real insurer contract or coverage is created."
        )
    # ---------------- CASHLESS PRE-AUTHORIZATION ----------------

if 10 in tab_contexts:
    with tab_contexts[10]:
        st.header("Cashless Hospitalisation & Pre-Authorisation")

        st.info(
            "Create a simulated hospital pre-authorisation request "
            "using an issued ClaimShield-A policy."
        )

        with st.form("preauthorization_form"):

            if current_user["role"] == "customer":
                customer_policies_for_preauth = get_policies_for_owner(
                    current_user["user_id"]
                )
                policy_choices = {
                    f"{item['policy_id']} — {item['policy_type']} — ₹{float(item['sum_insured']):,.0f}":
                    item["policy_id"]
                    for item in customer_policies_for_preauth
                }
                if policy_choices:
                    selected_policy_label = st.selectbox(
                        "Select your issued policy",
                        list(policy_choices.keys())
                    )
                    preauth_policy_id = policy_choices[selected_policy_label]
                else:
                    preauth_policy_id = ""
                    st.info("No issued policies are currently linked to your account.")
            else:
                preauth_policy_id = st.text_input(
                    "Issued Policy Number",
                    placeholder="Example: POL-XXXXXXXXXX"
                )

            patient_name = st.text_input("Patient Name")

            hospital_records = get_all_hospitals()

            hospital_options = {
                f"{h['name']} — {h['city']} ({h['network_status'].replace('_', ' ')})": h["hospital_id"]
                for h in hospital_records
            }

            if hospital_options:
                selected_hospital_label = st.selectbox(
                    "Select Hospital",
                    list(hospital_options.keys())
                )
                selected_hospital_id = hospital_options[selected_hospital_label]
                selected_hospital = get_hospital(selected_hospital_id)
                hospital_name = selected_hospital["name"]
                st.caption(
                    f"Hospital network status: "
                    f"{selected_hospital['network_status'].replace('_', ' ')}"
                )
            else:
                hospital_name = ""
                st.warning("No hospitals are available in the demonstration directory.")

            diagnosis = st.text_area(
                "Treatment / Diagnosis",
                placeholder="Describe the planned treatment or hospitalisation."
            )

            admission_date = st.date_input(
                "Expected Admission Date",
                value=date.today(),
                key="preauth_admission_date"
            )

            estimated_expense = st.number_input(
                "Estimated Hospital Expense (₹)",
                min_value=1.0,
                value=50000.0,
                step=5000.0
            )

            condition_type = st.selectbox(
                "Applicable Waiting Period Category",
                [
                    "initial",
                    "pre_existing",
                    "specified"
                ],
                format_func=lambda value: {
                    "initial": "Initial waiting period",
                    "pre_existing": "Pre-existing disease",
                    "specified": "Specified disease / procedure"
                }[value]
            )

            submit_preauth = st.form_submit_button(
                "Submit Pre-Authorisation Request",
                width="stretch"
            )

        if submit_preauth:

            if not all([
                preauth_policy_id.strip(),
                patient_name.strip(),
                hospital_name.strip(),
                diagnosis.strip()
            ]):
                st.error("Please complete all required fields.")

            else:

                try:

                    with st.spinner("Evaluating simulated pre-authorisation..."):

                        result = submit_preauthorization(
                            policy_id=preauth_policy_id.strip(),
                            patient_name=patient_name.strip(),
                            hospital_name=hospital_name.strip(),
                            diagnosis=diagnosis.strip(),
                            admission_date=admission_date,
                            estimated_expense=estimated_expense,
                            condition_type=condition_type,
                            owner_user_id=(
                                current_user["user_id"]
                                if current_user["role"] == "customer"
                                else None
                            )
                        )

                    st.success("Pre-authorisation request recorded.")

                    st.write("**Request ID:**", result["preauth_id"])

                    st.write("**Policy Number:**", result["policy_id"])

                    st.write("**Hospital:**", result["hospital_name"])

                    st.write(
                        "**Preliminary Status:**",
                        result["status"]
                    )

                    col1, col2, col3 = st.columns(3)

                    col1.metric(
                        "Estimated Expense",
                        f"₹{result['estimated_expense']:,.2f}"
                    )

                    col2.metric(
                        "Eligible Amount",
                        f"₹{result['eligible_amount']:,.2f}"
                    )

                    col3.metric(
                        "Estimated Insurer Share",
                        f"₹{result['estimated_payable']:,.2f}"
                    )

                    st.write(
                        "**Estimated Co-payment:**",
                        f"₹{result['copay_amount']:,.2f}"
                    )

                    st.write("**Assessment:**", result["reason"])

                    st.warning(
                        "This is a preliminary software simulation, not "
                        "cashless approval from an insurer or hospital. "
                        "Actual coverage depends on policy wording, available "
                        "sum insured, medical necessity, hospital network "
                        "status and insurer verification."
                    )

                except Exception as error:
                    st.error(f"Pre-authorisation failed: {error}")

        st.divider()

        st.subheader("Pre-Authorisation History")

        preauth_records = (
            get_preauthorizations_for_owner(current_user["user_id"])
            if current_user["role"] == "customer"
            else get_all_preauthorizations()
        )

        if preauth_records:

            st.dataframe(
                [
                    {
                        "Request ID": item["preauth_id"],
                        "Policy Number": item["policy_id"],
                        "Patient": item["patient_name"],
                        "Hospital": item["hospital_name"],
                        "Admission": item["admission_date"],
                        "Estimated Expense": f"₹{item['estimated_expense']:,.2f}",
                        "Status": item["status"]
                    }
                    for item in preauth_records
                ],
                width="stretch",
                hide_index=True
            )

            selected_preauth_id = st.selectbox(
                "View Request Details",
                [item["preauth_id"] for item in preauth_records]
            )

            selected_record = (
                get_preauthorization_for_owner(
                    selected_preauth_id,
                    current_user["user_id"]
                )
                if current_user["role"] == "customer"
                else get_preauthorization(selected_preauth_id)
            )

            if selected_record:

                st.write("**Diagnosis:**", selected_record["diagnosis"])
                st.write("**Assessment:**", selected_record["reason"])
                st.write(
                    "**Estimated Insurer Share:**",
                    f"₹{selected_record['estimated_payable']:,.2f}"
                )

        else:
            st.info("No pre-authorisation requests recorded yet.")

        st.caption(
            "All requests and decisions are simulated. No hospital or "
            "insurer is contacted, and no real cashless authorisation "
            "is issued."
        )

    # ---------------- HOSPITAL NETWORK DIRECTORY ----------------

if 11 in tab_contexts:
    with tab_contexts[11]:
        st.header("Hospital Network Directory")

        st.info(
            "Search the demonstration hospital directory and check "
            "the synthetic network status."
        )

        col1, col2 = st.columns(2)

        with col1:
            hospital_city = st.text_input(
                "Filter by city",
                placeholder="Example: Bengaluru"
            )

        with col2:
            hospital_keyword = st.text_input(
                "Search hospital or speciality",
                placeholder="Example: Cardiology"
            )

        network_only = st.checkbox(
            "Show only hospitals marked in-network"
        )

        hospitals = search_hospitals(
            city=hospital_city,
            keyword=hospital_keyword,
            network_only=network_only
        )

        st.write(f"**Hospitals found:** {len(hospitals)}")

        if hospitals:

            for hospital in hospitals:

                with st.container(border=True):

                    col1, col2 = st.columns([3, 1])

                    with col1:
                        st.subheader(hospital["name"])
                        st.write(
                            f"{hospital['city']}, {hospital['state']}"
                        )
                        st.caption(
                            f"Specialities: {hospital['specialities']}"
                        )
                        st.caption(
                            f"Hospital ID: {hospital['hospital_id']}"
                        )

                    with col2:

                        if hospital["network_status"] == "IN_NETWORK":
                            st.success("In-network")
                        else:
                            st.warning("Out-of-network")

        else:
            st.warning("No matching hospitals found.")

        st.divider()

        st.subheader("Select a Hospital for Pre-Authorisation")

        all_hospitals = get_all_hospitals()

        selected_hospital_id = st.selectbox(
            "Choose a demonstration hospital",
            [h["hospital_id"] for h in all_hospitals],
            format_func=lambda hospital_id: next(
                (
                    f"{h['name']} — {h['city']} "
                    f"({h['network_status'].replace('_', ' ')})"
                    for h in all_hospitals
                    if h["hospital_id"] == hospital_id
                ),
                hospital_id
            )
        )

        selected_hospital = get_hospital(selected_hospital_id)

        if selected_hospital:

            st.write("**Hospital:**", selected_hospital["name"])
            st.write("**City:**", selected_hospital["city"])
            st.write(
                "**Network Status:**",
                selected_hospital["network_status"].replace("_", " ")
            )

            if selected_hospital["network_status"] == "IN_NETWORK":
                st.success(
                    "This demonstration hospital is marked in-network. "
                    "Actual cashless eligibility still requires insurer approval."
                )
            else:
                st.warning(
                    "This demonstration hospital is marked out-of-network. "
                    "Cashless treatment may not be available under a real policy."
                )

        st.caption(
            "Synthetic hospital directory for demonstration only. "
            "No real hospital affiliations or cashless arrangements are verified."
        )