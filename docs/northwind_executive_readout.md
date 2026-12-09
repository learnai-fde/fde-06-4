# Northwind Freight Exception Triage Copilot: Executive Readout & Handoff Plan

## 1. Pilot Outcomes & Known Limitations
- **Measured Quality & Latency:** 91% golden-set pass rate, 1,420 ms P95 end-to-end latency, and 88% weekly active champion adoption across Rotterdam, Chicago, and Singapore hubs.
- **Unit Economics:** $233,112.00 modeled 12-month net benefit with Month 2 payback under baseline assumptions.
- **Known Limitations:** Low-confidence scanned customs documents trigger mandatory human escalation; external customer emails and billing credits remain human-approved actions.

## 2. Post-Pilot Operational Ownership Matrix
- **Model & Prompts:** ML Platform Lead (backup: Senior AI Engineer), 4-hour SLA.
- **Retrieval & Data Pipelines:** Data Engineering Lead (backup: Integration Engineer), 4-hour SLA.
- **On-Call & Incident Response:** SRE On-Call Rotation (backup: FDE Transition Lead), 1-hour SLA.
- **Governance & Audit:** Security & Compliance Officer (backup: Enterprise Architect), 8-hour SLA.
- **Operator Enablement:** Regional Dispatch Ops Manager (backup: Hub Champion Lead), 8-hour SLA.

## 3. 30-60-90 Day Iteration Plan
- **30-Day Horizon:** Expand from champions to all 60 regional dispatchers and run weekly golden-set + trajectory regression checks.
- **60-Day Horizon:** Automate daily SOP/tariff freshness syncs and reconcile first two months of actual token/cloud invoices against TCO baseline.
- **90-Day Horizon:** Evaluate fine-tuned or open-weight routing candidates for high-volume carrier hold templates after offline eval and canary gates pass.
