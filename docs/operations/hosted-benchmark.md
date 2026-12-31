# Hosted factory benchmark — acceptance criteria

A disposable GitHub runner tests the approved pilot without publishing candidate commits.

- H1: PRs and manual preflight verify the sealed design, PostgreSQL, tests and headless
  Codex sandbox with DB access. They never receive an LLM credential or call an LLM.
- H2: only a manual trial from main may start the factory. Models are chosen separately
  for Advisor, Executor and Reviewer, initial limit 3 sessions, hard maximum 12;
  invalid input or missing key fails before dispatch. Time and retries are bounded.
- H3: native workspace-write sandbox remains enabled. Checkout does not persist GitHub
  credentials, workflow has read-only contents permission, factory uses local publishing.
  Agent subprocess environment excludes provider and GitHub credentials; verification
  clears them too. This is not a security boundary against a malicious same-user process:
  use a dedicated restricted API key, disposable data and no other secrets.
- H4: deterministic summary contains only seed/head SHAs, model names, counts, elapsed
  time, status and exit code; no raw prompts, logs, holdouts or keys are uploaded.
  A candidate bundle is retained only for an integrated slice in a private repository,
  with an exact-key check. Public repositories retain only the summary.
- H5: exit 4 is a successful bounded checkpoint only if a slice was actually integrated;
  other nonzero exits fail. No fake delivery and no automatic push or merge.
- H6: test inputs and exit classification without contacting a model; verify actual
  runtime in the PR CI. A real trial needs a user-provisioned API key.

## Provider diagnostics (H7)

Before any agent starts, a live trial queries the OpenAI model metadata endpoint for
each configured role. No inference is performed; a denied or unavailable model stops
the trial with zero sessions. The API key must allow model metadata reads; access to
metadata does not establish inference permissions, capacity, or billing availability.
PR checks remain credential-free. The same Codex configuration overrides are exercised
in the native sandbox during CI; strict config validation is enabled for exec only.

On an immediate agent/host failure, the runner retains only an allow-listed role,
numeric exit code and finite error category derived heuristically from the local log.
An unmatched or inaccessible log yields UNKNOWN_ERROR. These categories are diagnostic
hints, not trusted evidence or authorization for retry, publication or security changes.
No provider response, raw agent log or prompt is exposed. The existing session and
time budgets, read-only GitHub permissions and no-publication policy are unchanged.

The CLI also logs in explicitly with the dedicated API key over stdin before launching
the factory. Its file-backed authentication state is isolated under runner temp and
removed on normal shell exit. The CLI's login status is checked without exposing output;
the agent receives that isolated home and explicit provider environment. This is still
not a privilege boundary against an untrusted process under the same runner user.
