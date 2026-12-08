# CyberGuard – Streamlit Cybersecurity Audit Checklist
live application link: https://network-security-checklist-mxmvtf2iuqds4x3uhxs88x.streamlit.app/

## Included files
- `app.py`: interactive Streamlit dashboard
- `Infosec_project_Nada_network_security_completed.xlsx`: source checklist workbook
- `requirements.txt`: Python dependencies

## Run locally
1. Install Python 3.10+.
2. Open a terminal in this folder.
3. Install dependencies:
   `pip install -r requirements.txt`
4. Start the dashboard:
   `streamlit run app.py`

## Interactive features
- Six functional-domain sections
- Search and filters for domain, risk, urgency, and status
- Per-action-item checkboxes
- Open / In Progress / Completed control status
- Hide completed controls
- Popovers for standards, justifications, and auditor notes
- Live progress metrics and domain summary
- CSV export of the audit results

## Important notes
- The dashboard loads the English `Checklist` worksheet and uses its 32 populated controls.
- No external standard URLs are invented. The source standard/control references are shown in popovers.
- Progress is stored in `audit_progress.json` beside the app. For a cloud deployment, use persistent storage or a database if progress must survive redeployments or be shared across users.
- This is a working audit interface, not a substitute for verifying each control against the authoritative standard.
