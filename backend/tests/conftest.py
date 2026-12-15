from __future__ import annotations

import os

# Service modules create their runtime at import time. Keep the deterministic test
# suite on memory even when a developer's ignored .env selects Neo4j for the live app.
# Opt-in Neo4j parity tests construct their own explicit store.
os.environ["WRITAI_GRAPH_BACKEND"] = "memory"
# An unset WRITAI_ENV now means production (config.py fails closed). The suite runs as
# the local development configuration, exactly as `make test` does; a WRITAI_ENV in
# the shell or in .env still wins, as it does for the services.
os.environ.setdefault("WRITAI_DEFAULT_ENV", "development")
