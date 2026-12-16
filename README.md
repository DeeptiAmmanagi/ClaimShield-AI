# ClaimShield AI
### Multi-Agent Health Insurance Claims Management System

## Overview

ClaimShield AI is a Python-based multi-agent system designed to support health insurance workflows, from underwriting and policy analysis to claim assessment and grievance handling.

The project uses specialised AI agents, document processing and deterministic rule-based validation to organise different stages of the insurance claims lifecycle.

## Key Features

- **Multi-Agent Architecture:** Four specialised agents handle underwriting analysis, policy recommendations, rejection analysis and grievance drafting.
- **Document Processing:** Extracts information from PDF documents using PyMuPDF, with Tesseract OCR for scanned documents.
- **Policy Validation:** Python-based checks for policy dates, waiting periods, coverage and claim limits.
- **Workflow Orchestration:** CrewAI Flows coordinate claim lifecycle stages.
- **State Persistence:** SQLite stores application and claim information.
- **Human-in-the-Loop:** Approval checkpoints are included in underwriting and simulated settlement workflows.

## Technology Stack

- Python
- CrewAI and CrewAI Flows
- Google Gemini
- PyMuPDF
- Tesseract OCR
- SQLite

## System Architecture

The system uses four specialised agents:

1. **Underwriting Analyst:** Analyses applicant information during underwriting.
2. **Policy Advisor:** Provides policy recommendations.
3. **Rejection Analyst:** Analyses claim rejection reasons.
4. **Grievance Specialist:** Assists in preparing grievance drafts.

CrewAI Flows coordinate the workflow, while Python-based validation rules and SQLite support processing and state persistence.

## Workflow

1. Application information is submitted.
2. Underwriting analysis is performed.
3. Human approval is requested at the relevant checkpoint.
4. Policy issuance is simulated.
5. Claim documents are processed.
6. Extracted information is checked against policy rules.
7. Claims are assessed, with rejection analysis and grievance support where required.
8. Settlement and claim tracking are simulated.

## Current Status

This is a working project prototype. Policy issuance and settlement are simulated. It is intended for demonstration and experimentation, not as a live insurance decision-making system.

## Future Improvements

- Expand automated testing across claim scenarios.
- Improve document extraction and error handling.
- Add systematic agent evaluation.
- Strengthen workflow recovery and auditability.

## Author

Deepti Ammanagi

GitHub: https://github.com/DeeptiAmmanagi
