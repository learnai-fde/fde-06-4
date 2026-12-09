# fde-06-4: Executive Readout, Handoff & Iteration Plan

Reference implementation for **FDE Module 06.4 (Executive Readout, Handoff & Iteration Plan)**.

## What This Covers

- **Post-pilot ownership & 30-60-90 day verifier (`evaluate_handoff_readiness`):** Validates primary/backup owners across all five operational domains, domain-matched milestone owners, 30-60-90 day iteration horizons, positive 12-month net benefit with payback, and signatory/timestamp fields.
- **Executive readout brief (`docs/northwind_executive_readout.md`):** Summarizes illustrative pilot outcomes, explicit limitations, ownership SLAs, and post-handoff iteration milestones.

## Setup & Running Tests

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
cp .env.example .env
python -m pytest -v
