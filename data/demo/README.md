# Demo fixtures

This directory is safe to commit. `scripts/seed_demo.py` deterministically builds a 25-application, three-month hunt from its reviewed fixture records, then loads the JSON briefs and mock reports stored here. The database `offerpilot.db` is generated, ignored, and rebuilt on every `make demo` run.

Company briefs are dated research examples with `demo_fixture: true`; they are not current interview guidance. Email addresses use the reserved `.invalid` domain. Mock reports and drill history are synthetic.
