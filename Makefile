PYTHON ?= python3
# These targets are local development entry points. config.py treats an unset
# WRITAI_ENV as production; WRITAI_DEFAULT_ENV only fills in when WRITAI_ENV is not
# set in the shell or in .env, so an explicit WRITAI_ENV=production still wins.
LOCAL_ENV = WRITAI_DEFAULT_ENV=$${WRITAI_DEFAULT_ENV:-development}

.PHONY: install demo demo-crustdata-replay test check authority agent executor frontend stack neo4j cli

install:
	$(PYTHON) -m pip install -e ".[dev]"

demo:
	$(LOCAL_ENV) PYTHONPATH=backend $(PYTHON) -m writai.demo

demo-crustdata-replay:
	$(LOCAL_ENV) PYTHONPATH=backend $(PYTHON) -m writai.crustdata_demo

test:
	$(LOCAL_ENV) PYTHONPATH=backend $(PYTHON) -m pytest

# One gate, one definition. scripts/check.sh is what CI runs, so a step added
# there reaches every reviewer without anyone remembering to edit this file too.
check:
	$(LOCAL_ENV) PYTHON_BIN=$(PYTHON) bash scripts/check.sh

authority:
	$(LOCAL_ENV) PYTHONPATH=backend $(PYTHON) -m uvicorn writai.services.authority_api:app --port 8001 --reload

agent:
	$(LOCAL_ENV) PYTHONPATH=backend $(PYTHON) -m uvicorn writai.services.agent_api:app --port 8002 --reload

executor:
	$(LOCAL_ENV) PYTHONPATH=backend $(PYTHON) -m uvicorn writai.services.executor_api:app --port 8003 --reload

frontend:
	cd frontend && npm run dev

stack:
	$(LOCAL_ENV) ./scripts/run_stack.sh

neo4j:
	docker compose up neo4j

cli:
	$(LOCAL_ENV) PYTHONPATH=backend $(PYTHON) -m writai.cli --help
