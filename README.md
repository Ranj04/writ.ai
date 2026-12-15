# writ.ai

**Continuous decision-provenance control for autonomous coding agents.**

> Tests prove the code works. writ.ai proves the work is still wanted.

[![checks](https://github.com/Ranj04/writ.ai/actions/workflows/writai-check.yml/badge.svg)](https://github.com/Ranj04/writ.ai/actions/workflows/writai-check.yml)

## Fastest start

Requires Python 3.11+ and Node 22.22.2+ (or 24.15+; `frontend/.npmrc` sets `engine-strict`, so an older
Node fails at install with a clear message instead of later in `make check`).

```bash
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -e ".[dev]"
npm --prefix frontend ci   # needed by make check (vitest, tsc, Vite build)
make demo   # zero configuration; prints the six-stage proof (~0.1 seconds measured)
make check  # full gate: pytest, ruff, mypy, compileall, vitest, tsc, Vite build (~32.7 seconds measured)
```

No Anthropic key or Neo4j database is required for those commands. Run `make demo`
first for the proof, then `make check` when you are ready for the complete gate.

writ.ai detects when an approved upstream company decision changes while a coding-agent run is active. It traces the change through a typed provenance graph, selectively invalidates only affected downstream work, rejects authorizations bound to stale graph snapshots, and moves the agent loop to `REPLAN`, `BLOCK`, or `HUMAN_REVIEW`.

The deterministic proof runs with no API keys and no database: `make demo` walks six stages end to end in about a tenth of a second. Behind it is one gate — `bash scripts/check.sh`, the same script CI runs and `make check` delegates to: the backend and frontend suites, ruff, mypy, a coverage floor with per-module sub-floors, typecheck and build. The badge above reports it on every push, which is a better source for the current counts than a number written here would be. Neo4j and Anthropic are optional extension points; the graph-store contract suite runs against a real Neo4j service container in CI.

What is real and what is simulated is stated explicitly rather than implied — see [Where the trust boundary is](#where-the-trust-boundary-is), [Known limits](#known-limits), and the open-items register. Those sections are load-bearing: tests read them back, so they cannot drift from the code without CI going red.

## Read first

Run `make demo` first for the zero-configuration deterministic proof.
The design lives in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).
Known defects and trade-offs live in [`outputs/OPEN-ITEMS-REGISTER.md`](outputs/OPEN-ITEMS-REGISTER.md).
Deliberate weaknesses, and how to report one that is not, live in [`SECURITY.md`](SECURITY.md).
Every environment variable, and what `WRITAI_ENV` actually changes, is in [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md).

<details>
<summary>Full document index</summary>

- [`AGENTS.md`](AGENTS.md) — implementation rules and non-negotiable invariants.
- [`writai.md`](writai.md) — complete product brief.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — service and data flow.
- [`docs/GRAPH_SCHEMA.md`](docs/GRAPH_SCHEMA.md) — nodes, edges, scopes, and traversal semantics.
- [`ASSUMPTIONS.md`](ASSUMPTIONS.md) — implementation assumptions.
- [`HANDOFF.md`](HANDOFF.md) — build handoff notes.
- [`INTEGRATION_REPORT.md`](INTEGRATION_REPORT.md) — integration history.
- [`REPO_MANIFEST.md`](REPO_MANIFEST.md) — repository inventory.

</details>

## What already works

The starter contains a deterministic in-memory implementation of the core proof:

1. `graph-v17` authorizes a plan to create CSV exports for all users.
2. The agent completes the plan and tests pass.
3. An approved compliance decision creates `graph-v18` and changes only `export.authorization`.
4. A multi-hop traversal reaches the active plan without the new decision mentioning the ticket.
5. `TASK-102` is invalidated while sibling `TASK-101` remains valid.
6. The executor rejects the old snapshot-bound grant.
7. The loop returns `REPLAN`, preserves CSV generation, adds the admin constraint, and receives a new valid grant.

## Examples

Examples extend the canonical CSV proof into 12 deterministic requirement-change cases:

1. CSV exports become admin-only.
2. A payment provider is no longer approved.
3. Customer data must remain in the United States.
4. A public launch is canceled while internal testing continues.
5. API access becomes read-only.
6. Logs may not contain personal data.
7. AI-generated changes require human approval.
8. Third-party model use is prohibited.
9. File uploads are limited to PDFs.
10. Database migrations must be reversible.
11. Production access is removed from the agent.
12. User deletion must remove derived data.

Each `graph-v17` seed contains approved, role-authoritative baseline decisions whose combined
requirements authorize the initial plan. The changed decision supersedes only the baseline
decision responsible for its affected scopes; companion decisions continue to govern unaffected
scopes.

The browser provides a searchable Examples catalog and a presenter-controlled guided story.
**Guided story** explains each decision and enforcement step in plain language. **Impact map**
shows the exact returned relationships and selective outcomes. **Technical evidence** expands the
grant metadata, ordered timeline, evaluation, and source references. The backend catalog and
`outcome_summary` remain the typed source of truth; the browser does not traverse the graph, decide
verdicts, sign grants, calculate pass results, or invent loop state. Example runs retain a real
`AgentRun` that transitions through `ACT`, `REPLAN`, and `COMPLETE`.

Examples always create an isolated in-memory authority context per run. This remains true when
the canonical demo is configured to use Neo4j, so running one or all Lab scenarios does not reset or
mutate the configured Neo4j database. The agent orchestrates each run over HTTP through the intent
authority and independent executor. Signed grant tokens stay server-side; public agent responses
contain only grant payload metadata.

Run All is serialized and keeps only the latest summary per scenario plus a bounded set of detailed
runs. This history is process-local and session-only: restarting the agent service clears it.

## Live Workspace

Live Workspace is the practical, user-owned path. Import structured YAML or JSON, or choose a PDF,
Word document, Markdown file, text file, or PNG/JPEG/WebP screenshot. Screenshot text is read with
a locally bundled English OCR model. Document uploads are converted into an untrusted draft
containing a decision proposal, specification, ticket, tasks, plan, scopes, and authority roles.
The OCR confidence is preserved in evidence metadata, and the user must explicitly confirm the
extracted fields before server validation. That human confirmation is recorded separately;
extraction never approves a decision or issues a verdict. writ.ai then persists the workspace,
constructs and validates its provenance graph, and walks you through the real enforcement
lifecycle:

```text
import → approve baseline → authorize plan → approve change
       → reject stale grant → correct plan → verify replacement grant
```

The authority and executor boundaries are unchanged: the browser and CLI cannot mint a verdict,
approve their own proposal, or verify a signed grant locally. Public responses expose grant
metadata and verification codes but never the signed token.

Start the stack and open:

```text
http://127.0.0.1:5173/
```

Use the built-in refund example, choose a `.yaml`, `.yml`, `.json`, `.pdf`, `.docx`, `.md`, `.txt`,
`.png`, `.jpg`, `.jpeg`, or `.webp` file, or download the document template from the page. The web
Workspace gives both the built-in starter and each selected file a fresh visible run ID, so the
demo can be rehearsed repeatedly without deleting earlier audit records. Direct API and CLI imports
retain their declared IDs and still reject duplicates:

```bash
writai workspace import examples/writai-workspace.yaml
# Approve the baseline in the authenticated Workspace UI after `make stack`:
# http://127.0.0.1:5173/
# Without Hexclave, explicitly opt into the local-only authentication bypass and
# approve the baseline of the workspace imported above:
export WRITAI_DEMO_UNAUTHENTICATED_APPROVAL=1
PYTHONPATH=backend python3 scripts/demo/approve_in_process.py \
  refund-operations finance-admin
writai workspace authorize refund-operations
```

For a pending change, the authenticated CLI command requires
`HEXCLAVE_APPROVER_USER_API_KEY` at the point of use:

```bash
export HEXCLAVE_APPROVER_USER_API_KEY=your-approver-user-api-key
writai approve change refund-operations DEC-REFUND-002
```

There is no credential-free production approval route. On a local demo machine only, the same
explicit opt-in can approve that pending change through the in-process demo seam:

```bash
export WRITAI_DEMO_UNAUTHENTICATED_APPROVAL=1
PYTHONPATH=backend python3 scripts/demo/approve_in_process.py \
  refund-operations finance-admin DEC-REFUND-002
```

The complete CLI flow, exit-code contract, and reusable GitHub Action are documented in
[`docs/LIVE_WORKSPACE_CLI.md`](docs/LIVE_WORKSPACE_CLI.md). Persistent state defaults to
`.writai/live-workspaces.json`; change it with `WRITAI_WORKSPACE_STORE`.

## Run the full stack

Start all three APIs and the frontend, with readiness checks and coordinated cleanup. This command
pins the local stack to `127.0.0.1` on ports `8001`–`8003` and `5173`, overriding conflicting
service URL values from the root `.env` for the processes it launches. It explicitly enables the
demo reset flow, which deletes and reseeds the selected graph backend; configure only a dedicated
local/demo database before running it:

```bash
make stack
```

Open `http://127.0.0.1:5173`.

Browser routes:

- `http://127.0.0.1:5173/` — Workspace: import and enforce user-owned work;
- `http://127.0.0.1:5173/live-workspace` — compatibility alias for Workspace;
- `http://127.0.0.1:5173/scenario-lab` — seeded Examples catalog;
- `http://127.0.0.1:5173/scenario-lab?demo=1` — presenter entry for the CSV example;
- `http://127.0.0.1:5173/scenario-lab?scenario=api-read-only` — open a named example.

In Examples, choose a scenario and select **Start with authorized work**. Advance deliberately with
**Approve the change**, **Show affected work**, **Check old authorization**, and the final
correction action. **Run all scenarios** executes the 12 isolated scenarios and opens the measured
session-only report. The `?demo=1` route waits for all three services, resets the CSV example,
obtains its real baseline authorization, and opens directly on the first guided stage.

## Run services separately

Open three terminals after installing dependencies:

```bash
make authority   # http://localhost:8001
make agent       # http://localhost:8002
make executor    # http://localhost:8003
```

Then run the frontend:

```bash
cd frontend
npm ci
npm run dev
```

The Vite UI runs at `http://localhost:5173` by default.

## Optional external services

Copy the environment template:

```bash
cp .env.example .env
```

- Set `WRITAI_GRAPH_BACKEND=neo4j` and provide Neo4j credentials to use a real graph database.
- The optional Anthropic adapter is an explicit extension point, not part of the live demo path.
  Install `.[llm]`, set `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL`, then wire the adapter through
  `TrustedDecisionContext` supplied by authenticated ingestion. Exact source spans are checked
  deterministically; model-proposed approval, role, confidence, effective time, scope,
  supersession, and pre-existing invalidation state are ignored and never control mutation.
- Keep the deterministic authority engine as the final source of `ALLOW`, `REPLAN`, `BLOCK`, and `HUMAN_REVIEW` verdicts.

The local memory backend keeps zero-config fixture seeding in development/demo environments.
Neo4j never enables destructive startup seeding or `/graph/reset` by default: set
`WRITAI_DEMO_RESET_ENABLED=true` explicitly and use only a dedicated writ.ai demo database.
Scenario Lab does not use this destructive reset path; its per-run stores are always isolated
`MemoryGraphStore` instances.

### Hexclave provisioning

The checked-in `hexclave.config.ts` records the project apps and RBAC permission definitions.
It contains no API keys or other credentials. Authenticate the CLI, then pull the live project
configuration into a clean worktree before editing so dashboard changes are not overwritten:

```bash
npx --yes @hexclave/cli@1.0.66 login
npx --yes @hexclave/cli@1.0.66 config pull \
  --cloud-project-id "$HEXCLAVE_PROJECT_ID" \
  --config-file ./hexclave.config.ts \
  --overwrite
git diff -- hexclave.config.ts
```

After reviewing the pulled state, edit the file and inspect the diff before explicitly syncing it:

```bash
git diff --check -- hexclave.config.ts
npx --yes @hexclave/cli@1.0.66 config push \
  --cloud-project-id "$HEXCLAVE_PROJECT_ID" \
  --config-file ./hexclave.config.ts
```

`config push` changes the live Hexclave project, so it is deliberately not part of `make check`.
The current config schema records the `approve_compliance` team-permission definition, but not the
concrete Dragback team, its members, or their grants. Manage those live server-side and keep
Hexclave credentials only in the ignored `.env`.

Configure the Hexclave Webhooks app to send `team_permission.created`,
`team_permission.deleted`, `team_membership.created`, and `team_membership.deleted` to the
authority service at `https://<public-authority-host>/webhooks/hexclave`, then set:

```dotenv
HEXCLAVE_WEBHOOK_SECRET=<svix-endpoint-secret>
HEXCLAVE_WEBHOOK_EVIDENCE_STORE=.writai/hexclave-webhook-events.json
```

The endpoint verifies the raw delivery with the Svix signature headers, stores only redacted event
identifiers and a body digest, and clears the authority and agent permission caches. It never
produces an authorization verdict or mutates the graph, policy, grants, or sessions. The next
approval still performs the live server-side Hexclave permission check; an unavailable agent
service returns `503` so Svix retries the invalidation.

### CrustData person watcher

CrustData is a review signal, never an authority source. A role change or departure can flag
decisions that person previously approved, but it cannot mutate the graph or revoke authority
without human confirmation.

Create an account with the sponsor code, obtain an API key, and configure:

```dotenv
CRUSTDATA_API_KEY=...
CRUSTDATA_API_VERSION=2025-11-01
CRUSTDATA_WEBHOOK_BEARER=<strong-random-callback-secret>
CRUSTDATA_REPLAY_BEARER=<different-strong-random-operator-secret>
CRUSTDATA_CAPTURE_DIR=.writai/crustdata-captures
CRUSTDATA_PERSON_IDENTITY_BINDINGS={"schema_version":1,"people":[{"crustdata_person_id":<CRUSTDATA_PERSON_ID>,"hexclave_user_id":"<HEXCLAVE_USER_ID>","evidence_ref":"provisioning://crustdata/person/<CRUSTDATA_PERSON_ID>"}]}
```

The identity binding is human-provisioned server configuration. writ.ai never infers a Hexclave
identity from a name, title, email address, or webhook claim. The two bearer values must be
different: CrustData receives only the callback credential, while deliberate replay is an
operator-only capability. The service fails closed if they match.

Start the agent service with `WRITAI_DEMO_RESET_ENABLED=false`. Put a controlled HTTPS gateway in
front of it that permits only `POST /intake/crustdata/person/capture` and rejects every other
method and path. Do **not** point an unrestricted `ngrok http 8002` tunnel at the agent service:
that port also carries demo and state surfaces. For a temporary callback, the checked-in ngrok
Traffic Policy provides that narrow boundary and disables request-body inspection:

```bash
# Terminal 1
WRITAI_DEMO_RESET_ENABLED=false make agent

# Terminal 2
ngrok http 8002 \
  --traffic-policy-file ./examples/crustdata-ngrok-traffic-policy.yml \
  --inspect=false
```

The existing key has been accepted by the current read-only Person Watcher list endpoint, but
there are currently zero watchers and no genuine callback has been captured. Do not provision one
until a human supplies the exact LinkedIn target and the matching Hexclave user id; writ.ai never
guesses either identity.

List active watchers without changing vendor state:

```bash
curl --fail-with-body \
  'https://api.crustdata.com/watch/person?status=active&limit=50&offset=0' \
  --header "Authorization: Bearer ${CRUSTDATA_API_KEY}" \
  --header 'Accept: application/json' \
  --header 'x-api-version: 2025-11-01'
```

Once the target and identity binding are confirmed, create the Person watcher with
`POST https://api.crustdata.com/watch/person`, `Authorization: Bearer
<CRUSTDATA_API_KEY>`, `x-api-version: 2025-11-01`, `Content-Type:
application/json`, and this complete body:

```json
{
  "entities": {
    "professional_network_profile_urls": [
      "<LINKEDIN_PROFILE_URL>"
    ]
  },
  "track": {
    "op": "or",
    "conditions": [
      {
        "field": "experience.employment_details.current",
        "type": "added"
      },
      {
        "field": "basic_profile.current_title",
        "type": "changed"
      }
    ]
  },
  "fields": [
    "basic_profile",
    "experience"
  ],
  "config": {
    "trigger": {
      "type": "interval",
      "every_hours": 24
    },
    "max_results_per_run": 100,
    "refresh_frequency_days": 30
  },
  "notifications": [
    {
      "type": "webhook",
      "url": "https://<PUBLIC_AGENT_HOST>/intake/crustdata/person/capture",
      "headers": {
        "Authorization": "Bearer <CRUSTDATA_WEBHOOK_BEARER>"
      }
    }
  ]
}
```

The 24-hour trigger is an 86,400-second interval; the documented minimum is one hour. The first
run establishes a silent baseline, so creating a watcher is not a stage-time change event.
The callback only writes an owner-readable replay file; it does not create a review or mutate the
graph. CrustData does not document a vendor webhook signature, so the capture records that it
arrived with the configured shared bearer and explicitly records that no vendor signature was
verified. The retained file is minimized to the watched identity/profile fields and delivered
change evidence, but it still contains personal data; delete it after the review/demo according to
your retention policy. After a later change is captured, replay the returned file deliberately:

```bash
writai workspace replay-crustdata \
  .writai/crustdata-captures/crustdata-capture-<id>.json
```

The CLI reads `CRUSTDATA_REPLAY_BEARER` from the environment, keeping it out of process arguments.
Before processing captured provenance, the service requires an exact match with its immutable
server-side capture; a caller cannot self-assert that a payload was captured. Captured files are
labelled `configured CrustData callback payload, replayed from server capture (not live; no vendor
signature verified)`. The original documentation-reconstructed fixture remains available as an
explicitly simulated fallback.

For a deterministic rehearsal that does not call CrustData or require a callback:

```bash
make demo-crustdata-replay
```

That command is reconstructed fallback evidence only, never a live sponsor demonstration. After
the real watcher is no longer needed, delete it explicitly and verify it no longer appears in the
read-only list:

```bash
curl --fail-with-body --request DELETE \
  'https://api.crustdata.com/watch/person/<WATCHER_ID>' \
  --header "Authorization: Bearer ${CRUSTDATA_API_KEY}" \
  --header 'x-api-version: 2025-11-01'
# Expected: HTTP 204. Then repeat the active-watcher GET above.
```

See the current [API authentication reference](https://docs.crustdata.com/openapi-specs/2025-11-01/introduction)
and [Person Entity Watcher contract](https://docs.crustdata.com/watcher-docs/person/entity).

### Neo4j parity tests

The Neo4j suite is opt-in because it resets the configured database. Use only a disposable
database, provide connection values through the environment, and keep credentials out of
command history and source control.

```bash
pip install -e ".[dev,graph]"
WRITAI_RUN_NEO4J_TESTS=1 python -m pytest -m neo4j
```

The suite seeds `graph-v17` repeatedly and compares persisted graph content, the selective
invalidation report, and `ALLOW`/`REPLAN` behavior with the in-memory store. Its
`_canonical_graph` helper sorts both sides before comparison, so it establishes content parity
only. Ordering and error parity are covered by the graph-store contract suite,
`backend/tests/test_graph_store_contract.py`, which runs each case against the in-memory store
and, under the same marker, against the Neo4j store; the `neo4j` job in
`.github/workflows/writai-check.yml` runs it against a real `neo4j:5-community` server. Without
the opt-in variable, the tests skip and the normal deterministic suite needs no Neo4j
credentials.

## Where the trust boundary is

The three services expose 49 mutating routes. 26 are authenticated and 23 are open. The
inventory that produces those numbers is `backend/tests/test_route_authentication.py`; it walks
every registered route, refuses any mutating route that has not been assigned a tier, and reads
this section back, so the counts here cannot go stale without that test going red. Five of the
26 are guarded by a configuration flag rather than an identity, and one of those five creates
authority; the second bullet below is about them.

- **What is authenticated.** Five mechanisms are in use, each enforced inside a route handler.
  Service-to-service hops carry an HMAC capability derived from the grant secret
  (`backend/writai/services/support.py:177`, enforced at
  `backend/writai/services/support.py:187`). It guards all seven workspace-authority routes,
  including `authorize` and `grants/verify` (`backend/writai/services/authority_api.py:1912` and
  `backend/writai/services/authority_api.py:1926`), the two notification dispatch routes, the
  agent service's three `/internal/...` routes, and the executor's only route, `POST /execute`
  (`backend/writai/services/executor_api.py:90`). The executor forwards the same capability when
  it verifies the grant upstream (`backend/writai/services/executor_api.py:116`), as do both
  transports (`backend/writai/workspaces/transport.py:273` and
  `backend/writai/workspaces/transport.py:298`; `backend/writai/scenarios/transport.py:159`).
  Human approvals from the CLI or the Workspace UI resolve a Hexclave access token to a user
  before any permission is checked (`backend/writai/services/agent_api.py:1175` and
  `backend/writai/services/agent_api.py:1902`). Inbound webhooks verify a signature before the
  body is trusted: Svix for Hexclave (`backend/writai/services/authority_api.py:448`) and
  Composio for the two Slack intakes (`backend/writai/services/authority_api.py:1404` and
  `backend/writai/services/authority_api.py:1517`). Email and push approvals redeem a signed,
  single-use link (`backend/writai/services/authority_api.py:1264-1266`). The CrustData intakes
  require a bearer, and capture and replay must use different ones
  (`backend/writai/services/agent_api.py:905-907` and
  `backend/writai/services/agent_api.py:951-953`).
- **What sits behind the demo gate, and why it is not a lesser tier.** Five more routes are
  guarded by a configuration flag rather than an identity: the four reset routes
  (`backend/writai/services/authority_api.py:202`; `backend/writai/services/agent_api.py:704`)
  and `POST /decisions/ingest` on the authority service
  (`backend/writai/services/authority_api.py:250`). Each refuses with `403` unless
  `demo_reset_enabled` is true, and none checks who is calling. The ingest route is
  authority-creating: it accepts a caller-asserted **approved** `DecisionMutation` and applies it
  to the shared authority runtime (`backend/writai/services/authority_api.py:258`), the same
  runtime the open `/authorize` route evaluates plans against
  (`backend/writai/services/authority_api.py:1696`). The gate is open by default in development:
  the flag defaults to on whenever `WRITAI_ENV` is one of the demo environments and the graph
  backend is `memory` (`backend/writai/config.py:100` and `backend/writai/config.py:112`), and
  the local entry points (`make demo`, `make stack`, `make authority|agent|executor`,
  `scripts/run_*.sh` and the `scripts/demo/` harness) fill in `WRITAI_ENV=development` whenever it
  is not set in the shell or `.env`. So on a fresh clone started that way, anyone who can reach
  the authority port can ingest an approved decision nobody approved. A process started any other
  way with no `WRITAI_ENV` at all is treated as `production` (`_resolve_environment` in
  `backend/writai/config.py`), so the gate is closed and the secret guard is on.
  What closes it: `WRITAI_ENV=production`, or any value outside the demo set
  (`backend/writai/config.py:68`), makes the route answer `403 FIXTURE_INGEST_DISABLED`, and
  `require_production_secrets` (`backend/writai/config.py:290`) refuses to boot such a
  deployment on a published placeholder signing secret, so the closed gate cannot be paired with
  the public key. `backend/tests/review/test_pr2_trust_boundary.py` pins both states of the gate.
- **What is deliberately open, and why.** 23 routes carry no guard: 7 on the authority service
  (the shared-runtime `/authorize` and `/grants/verify`, and the five Scenario Lab context
  routes) and 16 on the agent service (the four `/demo/*` steps, the Scenario Lab run routes,
  and the Workspace import, authorize, propose, cancel, plan, reauthorize and grant-verify
  routes). These are the routes the browser calls. The frontend posts to them directly
  (`frontend/src/live-workspace/api.ts:591`) with no session layer, and the only way to hand it
  a credential today would be a `VITE_*` variable, which Vite inlines into the bundle and ships
  to every visitor; `frontend/src/approvals/api.ts:100-121` refuses exactly that and reads the
  approval token from the runtime instead. Guarding this tier therefore needs a session layer
  this repository does not have, not another header, and a sweep that added one would have to
  ship a secret to the browser to keep the UI working. Until then the exposure is bounded by
  deployment: `make stack` binds every service to `127.0.0.1` (`scripts/run_stack.sh:32`), the
  separate `make authority`, `make agent` and `make executor` targets pass no `--host` and
  inherit uvicorn's loopback default (`Makefile:23`, `Makefile:26`, `Makefile:29`), and CORS is
  pinned to the Vite dev origin (`backend/writai/services/support.py:27-30`).
- **What the open routes cannot do.** On their own they cannot create authority. A workspace
  context returns `HUMAN_REVIEW` and no grant until its baseline Decision has been approved
  (`backend/writai/workspaces/authority_contexts.py:452-458`), and baseline approval reaches the
  authority only through the guarded route above. `evaluate_plan`
  (`backend/writai/authority/engine.py:359`) derives its requirements from approved Decisions
  alone and answers any mismatch with `REPLAN` and no grant
  (`backend/writai/authority/engine.py:485-487`); a grant is issued only on the `ALLOW` path
  (`backend/writai/authority/engine.py:504`). Swapping the proposal under an approver is refused:
  an approval is bound to the fingerprint and instance of the exact proposal the human saw, and
  a mismatch is recorded as `STALE_CONFIRMATION`
  (`backend/writai/services/agent_api.py:1261-1273`). Even a verified grant can dial only the
  configured demo target, because the executor resolves the plan's phone reference through an
  allowlist with one entry (`backend/writai/services/executor_api.py:189`,
  `backend/writai/integrations/callwright.py:525-527`). The residual exposure, stated plainly:
  anyone who can reach these ports can re-trigger an already-approved action and can reset or
  corrupt demo state. On a deployment where demo reset is disabled they cannot create authority
  a human did not grant. On the default development configuration they can: `POST
  /decisions/ingest` accepts a caller-asserted approved decision, so an anonymous caller who can
  reach the authority port can ingest a decision whose requirement they chose and then `POST
  /authorize` a plan that satisfies it, and the answer is `ALLOW` with a signed grant. A plan
  that does not match the ingested requirement still gets `REPLAN` and no grant, which is why a
  casual probe misses this. `backend/tests/review/test_pr2_trust_boundary.py` runs that two-step
  chain both ways: refused at step 1 with the gate closed, and a grant returned with it open.

## Known limits

- **The default signing secret.** The default at `backend/writai/config.py:120` comes from the
  repository-published constant at `backend/writai/config.py:61`. It is the HMAC key accepted for
  every `SignedGrant`, with only non-emptiness validated (`backend/writai/grants.py:13-17`); the
  derivation key for the internal-service capability that gates authority write routes
  (`backend/writai/services/support.py:177`, enforced at
  `backend/writai/services/support.py:187`); and the seed for each per-workspace context secret
  (`backend/writai/workspaces/authority_contexts.py:188`). `writai doctor` validates six
  integrations, not this secret. A startup guard now refuses to boot outside a demo environment
  when the secret is the default or any placeholder the repository itself publishes.
- **The enforcement hot path.** The JSON store is reparsed on every `get()`
  (`backend/writai/workspaces/repository.py:108`) through the `PreToolUse` assignment gateway
  (`backend/writai/workspaces/session_enforcement.py:246`), behind a three-second fail-open hook
  (`backend/writai/config.py:229`). As the store grows, degradation can therefore become silent
  enforcement loss instead of an error. Measured by Track B on this tree (Linux/WSL2,
  Python 3.11, median of 20 `get()` calls on the last id in a store of N workspaces; recorded
  under Track B in `outputs/OPEN-ITEMS-REGISTER.md`): JSON `get()` took 0.24 ms at N=1,
  3.79 ms at N=50 and 17.05 ms at N=200, a t200/t1 ratio of 72.5. The SQLite store, the default
  since B1, measured 0.30 / 0.35 / 0.26 ms over the same N (t200/t1 ≈ 0.9), so this limit
  applies only to a deployment still on the legacy JSON path.
- **The world-readable write window.** The JSON repository calls `chmod(0o600)` only after
  replacing the destination (`backend/writai/workspaces/repository.py:82-83`), leaving a window
  on a file that serialises signed grant tokens. The SQLite store is created owner-only.
- **Store and graph parity.** Track A closed the duplicate-id, artifact-ordering and
  missing-endpoint divergences: the Neo4j backend now raises on a duplicate artifact
  (`backend/writai/graph/neo4j_store.py:152`), orders `list_artifacts` by id
  (`backend/writai/graph/neo4j_store.py:176`) and raises on a missing edge endpoint
  (`backend/writai/graph/neo4j_store.py:189`), matching `backend/writai/graph/memory.py:45`,
  `backend/writai/graph/memory.py:60` and `backend/writai/graph/memory.py:64`. One divergence is
  still open: `MemoryGraphStore.outgoing_edges` returns insertion order
  (`backend/writai/graph/memory.py:70-75`) while the Neo4j backend orders by target then kind
  (`backend/writai/graph/neo4j_store.py:207`). It is latent because the authority traversal
  re-sorts edges with `authority_edge_sort_key` in Python, and the contract test inserts its
  edges already in sorted order, so neither can observe it.

See the [full open-items register](outputs/OPEN-ITEMS-REGISTER.md).

## Repository layout

```text
AGENTS.md                         Codex operating instructions
TASKS.md                          prioritized implementation queue
writai.md                       complete product brief
docs/                             architecture, graph, API, demo, and test docs
fixtures/                         seeded company artifacts and decision changes
backend/writai/                 Python package
  authority/                      authority and selective invalidation engine
  graph/                          in-memory and Neo4j stores
  llm/                            fixture and Anthropic extraction adapters
  loop/                           agent-loop controller and LangGraph adapter
  scenarios/                      typed catalog, isolated contexts, runner, and evaluation
  services/                       FastAPI authority, agent, and executor apps
frontend/                         React Workspace and Examples interface
scripts/                          bootstrap, demo, service, and validation scripts
```

## Add an Example

1. Add a definition in `backend/writai/scenarios/catalog.py`. Use scenario-namespaced artifact,
   action, plan, ticket, and run IDs; only the canonical CSV scenario retains its familiar IDs.
2. Provide the graph seed, initial `AgentRun`, approved `DecisionMutation`, fixture-driven corrected
   `AgentPlan`, presentation copy, and assertion-only expectations. Keep expectations separate from
   the data that drives authority behavior.
3. Add every changed scope and authoritative role to `SCENARIO_AUTHORITY_POLICY`, and assign every
   seeded scope an approved owner in `SCENARIO_BASELINE_AUTHORITY_BY_SCOPE`.
4. Let `ScenarioDefinition` validation check unique IDs, edge endpoints, role and scope authority,
   exact mutation requirement scopes, scope-continuous provenance, downstream-ID non-mention, and
   initial/corrected plan requirements.
5. Run:

   ```bash
   python -m pytest backend/tests/test_scenario_catalog.py \
     backend/tests/test_scenario_authority_contexts.py \
     backend/tests/test_scenario_runner.py \
     backend/tests/test_scenario_service_flow.py
   make check
   ```

The catalog API and UI discover valid definitions automatically; no scenario-specific browser
component is required.

## Real versus fixture-driven

Real behavior includes graph writes and versioning, deterministic authority policy, multi-hop
traversal, selective invalidation, plan hashing, signed grant issuance, structured grant
verification, executor rejection, corrected reauthorization, and expected-versus-actual
evaluation. Scenario definitions, Slack/Linear-style evidence references, approved decision input,
corrected-plan wording/actions, and pull-request creation are fixture-driven or simulated for the
prototype. Corrective actions are explicitly labeled fixture-generated `plan-action` previews;
they are not persisted or presented as graph Task artifacts.

## Scope: what is built for real

Build the reasoning and enforcement for real. Keep OAuth, webhooks, real PR creation, multitenancy, and production key management simulated. Route authentication is not simulated: it is real where it exists and absent where it does not, and [Where the trust boundary is](#where-the-trust-boundary-is) lists which is which. The exact scope boundaries are in [`AGENTS.md`](AGENTS.md).
