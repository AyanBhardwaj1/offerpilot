.PHONY: test demo init validate-skills

PYTHON ?= $(shell if [ -x .venv/bin/python ]; then echo .venv/bin/python; else echo python3; fi)

test:
	$(PYTHON) -m pytest

init:
	$(PYTHON) -m offerpilot init

validate-skills:
	$(PYTHON) scripts/validate_skills.py

demo:
	OFFERPILOT_HOME=data/demo $(PYTHON) scripts/seed_demo.py
	OFFERPILOT_HOME=data/demo $(PYTHON) -m offerpilot cadence scan --as-of 2026-08-03T07:30:00-05:00 --json > /dev/null
	OFFERPILOT_HOME=data/demo $(PYTHON) -m offerpilot render pulse --as-of 2026-08-03T08:00:00-05:00 --output out/pulse_demo.md
	OFFERPILOT_HOME=data/demo $(PYTHON) -m offerpilot render funnel --as-of 2026-08-03T17:00:00-05:00 --output out/funnel_demo.md
	OFFERPILOT_HOME=data/demo $(PYTHON) -m offerpilot render dashboard --as-of 2026-08-03T17:00:00-05:00 --output out/dashboard_demo.html
	OFFERPILOT_HOME=data/demo $(PYTHON) scripts/simulate_drill.py
	OFFERPILOT_HOME=data/demo $(PYTHON) -m offerpilot brief validate --type company_brief --file data/demo/briefs/google_swe.json --json > /dev/null
	OFFERPILOT_HOME=data/demo $(PYTHON) -m offerpilot brief validate --type company_brief --file data/demo/briefs/jane_street_quant.json --json > /dev/null
	@echo "Demo complete: out/dashboard_demo.html, out/funnel_demo.md, out/pulse_demo.md"
