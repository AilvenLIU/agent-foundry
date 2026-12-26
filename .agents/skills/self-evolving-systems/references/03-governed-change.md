# 03 Governed change: proposal, activation, monitoring and rollback

This article defines the four governed content targets, their versions and the active pointer, the content delivery contract into the pure kernel, the records and flow of a change, rollback and start-up
validation, provider and model scope changes, the link to mode promotion and the automatic adoption flow. Statistics and independent recomputation belong to `04-evidence-and-statistics.md` sections 2 to 6, the campaign that ends in a nomination to `05-auto-research.md` section 11, mode promotion to
`06-operating-modes-and-autonomy.md` section 3 and roles to `01-model-and-boundaries.md` section 2. The rules here come from a frozen design that has never been implemented or run (`01-model-and-boundaries.md` section 1).

## 1. Change targets, versions and the active pointer

### 1.1 Four targets and what a version is

A version of a governed target is identified by a version identifier and a content digest. Canonical
JSON and the digest rule belong to `04-evidence-and-statistics.md` section 1; this article names
which document carries which digest.

| Target | Content of a version | Identifier and digest |
|---|---|---|
| `card_policy` | The governed parameter document of section 1.2 | `version_id` matches `[a-z0-9][a-z0-9._/-]*`, has no empty path segment and does not end with `/`; `version_digest` is the SHA-256 of the canonical JSON of the complete document |
| `prompt` | A version document `{"format_version": 1, "target": "prompt", "version_id": "<version_id>", "files": [{"path": "<name>", "digest": "<sha256 of the raw file bytes>"}, ...]}` over a fixed file set (in the reference design the four template files `plan.md`, `decide.md`, `card_extraction.md` and `card_compression.md`), sorted by `path`; any other or missing file is refused | `version_digest` is the SHA-256 of the canonical JSON of the document |
| `knowledge` | The same shape with `"target": "knowledge"` over `manifest.json` and the files it lists, sorted by `path`; unknown or missing files are refused | `version_digest` is the SHA-256 of the canonical JSON of the document |
| `provider_config` | A projection document `{"provider_kind", "endpoint_config_id", "endpoint_config_digest", "requested_model", optional "reasoning_effort", "approved_model_list", "model_scope"}`; `reasoning_effort` is keyed by call type (`plan`, `decide`, `card_extraction`, `card_compression`), keys sorted, omitted when none; `model_scope` is defined in section 6 | `version_id` is the `endpoint_config_id`; `version_digest` is the `endpoint_config_digest`, the SHA-256 of the canonical endpoint configuration document |

- A candidate is a frozen proposed change identified by its digest and evaluated as one unit; its content is copied byte for byte to an immutable location before a proposal is created and is never edited after the activation check. A research candidate uses the identifier `<campaign_id>/cand-nnnnnn`.
- Drafting a prompt or knowledge change is the project's choice: a model or a person may draft, and the
  flow starts when a proposal is recorded.
- A target absent from the pointer has no active version. These four target names are the reference design's closed list; an adopting project declares its own closed target list in its parameter table (`01-model-and-boundaries.md`, Parameters to set for your own project) and never treats a parameter set as a separate target.

### 1.2 The `card_policy` document and the boundary of governed parameters

A `card_policy` version holds numeric parameters only. Structural definitions - the structure of the feature-key
table (its keys, section prefixes and bucket schemes), the execution-quality field set and the check table - belong
to the software version of the adopting project and change with a software release, not through a governed version;
the value of each `similarity_scale_<key>` is a `card_policy` parameter.

A `card_policy` version is this JSON document:

```json
{"format_version": 1, "version_id": "<version_id>", "parameters": {"<name>": "<value>"}}
```

- `parameters` holds exactly the parameters declared governed for this target: no governed key missing, no other key present. A parameter owned by another part of the project is static for this purpose and its presence is rejected.
- Values are canonical decimal strings (integer-valued parameters without a fractional part) within the declared range of each parameter. A loaded document is validated against the same parameter table as the compiled defaults.
- Only a closed, declared set of parameters may be overridden per instance; every other parameter is run-level configuration or a compile-time constant.
- A change to a non-governed parameter alters the configuration digest or the software version and invalidates promotion evidence; it is a deployment change.
- The first version of a new installation is `card_policy-v1`, generated at first install from the declared defaults; the release tree carries no `card_policy-v1` file.
- In the reference design the governed set is every parameter owned by the experience system: retrieval and ranking weights, quotas, store caps, budgets, narrative caps, the embargo, the recency half-life, the exploration period, the cross-model weight, calibration thresholds, similarity scales and the stress multiplier. The one owner setting, the monthly assessment spend cap, is excluded and changed only through the owner-settings path.

### 1.3 Active pointer and activation log

The active pointer is a canonical JSON file with exactly this shape, keys in this sequence and no
other keys:

```json
{"format_version": 1, "targets": {"<target>": {"version_id": "<string>", "version_digest": "<sha256>", "proposal_id": "<prop-id>", "decision_id": "<gd-id>", "previous_version_id": "<string>", "previous_version_digest": "<sha256>"}}}
```

- `proposal_id` is omitted when the active version was installed without a proposal: a first install, or a rollback restoring a first-install entry. `previous_version_id` and `previous_version_digest` are omitted exactly on a target's first activation.
- The pointer is written atomically (temporary file, flush, fsync, rename) only after the matching activation log entry is appended. The core never writes it and never reads it.

The activation log is an append-only line ledger. Every entry has exactly this shape:

`{activation_id, target, version_id, version_digest, candidate_digest, previous_version_id, previous_version_digest, cause, proposal_id, decision_id, mode_at_activation, guardrail_required, at, entry_digest}`

- `activation_id` is `act-nnnnnn`, a store-assigned monotonic six-digit number; `cause` is `activation` or `rollback` (a first-install entry has `cause = activation`).
- `candidate_digest` is copied from the decision: the decision's `scope_digest.candidate_digest` on a rollback (the restored digest); on a first install it equals `version_digest`. A barred row always carries the `candidate_digest` of the version being barred, which is the withdrawn version's digest after a rollback (`scope_digest.base_version_digest` of the rollback decision) and the failed candidate's digest after a guardrail failure.
- `mode_at_activation` is the mode in force when the activation was applied; `guardrail_required` is true exactly when that mode is a real-consequence mode (one of the two highest modes of the ladder, where real consequences can occur: `limited` and `full` in the reference ladder). Both are present only on an `activation` entry other than a first-install entry, and omitted on rollback and first-install entries.
- `previous_version_id` and `previous_version_digest` are omitted only on a first-install entry. `proposal_id` is omitted on a first-install entry and on a rollback entry whose restored activation entry has no `proposal_id`.
- `entry_digest` is the digest of the entry without `entry_digest`. The `content_activated` event's `activation_record_digest` equals it, and the pointer's `decision_id` equals the log entry's.

The log is the commit journal for the pair:

- If the latest log entry for a target is newer than the pointer, its decision verifies and its `previous_version_digest` equals the pointer digest (or the target had none), the application completes the pointer from that entry without appending a second entry; a running process that missed delivery receives the same `content_activated` before its next decision request.
- When the latest log entry is newer than the pointer and its `previous_version_digest` differs from the pointer's `version_digest`, start-up refuses closed (exit 3) and a running control request refuses with exit 3; the pointer is not overwritten.
- Both files store identifiers and digests only; the approved model list and the model scope are read from the provider version document and the latest `content_activated.provider_config` or `session_started.provider`.

### 1.4 First install

At start-up, each target with no active version and no activation log entry is installed once:
`prompt` and `knowledge` with the shipped v1 content, `provider_config` with the validated startup
configuration, and `card_policy` with the generated `card_policy-v1` document of section 1.2.

- Bootstrap applies independently per target and is not limited to a fresh data root: a target first used later is installed once by the same deterministic decision.
- The application writes one deterministic governance decision: `decision_kind: bootstrap`, `rule: first_install_default`, `reason_code: first_install_default`, `subject` `{target, version_id, version_digest, candidate_digest}` with `candidate_digest = version_digest`, `scope_digest` over `{"target", "base": "bootstrap", "candidate_digest"}`, `evidence_ids: []`, `failed_checks: []`, verdict `pass`, `decision_id` by the formula of section 3.1, no evaluation record, and no `policy_digest`, `thresholds_digest`, `protocol_digest`, `inputs_digest`, `look_index`, `alpha_used`, `decided_at` or `verifier`.
- Write sequence: the content document, the bootstrap decision, the log entry with `previous_*` and `proposal_id` omitted, the pointer. A leftover temporary file from an interrupted write is ignored and overwritten on rerun.
- A verified bootstrap decision with the same subject and no log entry is reused: its index line is appended once if missing, then the log entry, then the pointer. An unverified bootstrap decision with the same subject is invalid.
- No `content_activated` event is emitted: versions and decisions enter the first session through `session_started.active_versions` and `session_started.decision_ids`; the event writer rejects a `content_activated` whose log entry has no `previous_version_id`. A second first install for a target with an active version or activation entry is invalid. A bootstrap decision never satisfies a mode step (section 7).

## 2. Content delivery contract

The kernel is pure and deterministic: it has no file, clock, network, randomness or model
dependency. An **instance** is one configured unit of the system that runs decisions on one partition
subject and granularity; its **effective parameters** are its parameter table after the active
versions, the mode's limit block and the owner settings are applied. `state_generation` is the
per-instance counter that increments only when an accepted input changes decision-relevant state. It never reads a file to learn any governed value. Every behaviour change arrives as an
input event, enters canonical state, is frozen in session snapshots and is rebuilt by replay.

- Runtime delivery uses a local control channel with two request classes: the control class writes an `operator_command` input event; the content class carries the automatic application of a governance decision, the optional manual rollback and calibration delivery, and validates the existing governance decision, activation log entry or calibration record first.
- When a process is running, the application, as single writer, writes the activation log entry and the pointer, appends the `content_activated` or `calibration_recorded` input event and applies it to every matching running instance, and writes no `operator_command`. With no process running it writes the log entry and pointer only (or records the calibration so the next `session_started` reads it), and the next `session_started` reads them.
- Offline start carries the pointer entries and the latest current calibration records in `session_started`. Every decision request and decision record carries the version identifiers and digests in force (`card_policy_version`, `card_policy_digest`, `endpoint_config_id`, `endpoint_config_digest` and the prompt and knowledge versions), so replay reproduces which version answered each request. The decision schema and the render version belong to the software release, not to a governed target: a change to either is a deployment change that alters the build identity, and evidence bound to an older build does not apply.
- `session_started.provider` and `content_activated.call_profile` carry the call profile (per-call cost entries and call limits) in the core's risk state; a `provider_config` activation or rollback replaces both provider state and call profile. The core computes no hash; derived digests are computed at the record boundary (`04-evidence-and-statistics.md` section 1).

**Single contract table.** This is the one definition of how every change of kernel behaviour
reaches the kernel.

| Change | Produced by | Event and fields | Kernel state | Snapshot and replay |
|---|---|---|---|---|
| Governed version in force (any target) | Application of a governance decision after independent verification, or optional manual rollback | `content_activated`: `target`, `version_id`, `version_digest`, `cause` (`activation` or `rollback`), `previous_version_id`, `previous_version_digest` (required on every event), `decision_id`, `activation_record_digest`, `proposal_id` (omitted only on a rollback whose restored entry has none), `at`; `parameters` for `card_policy`; a nested `provider_config` object (`provider_kind`, `endpoint_config_id`, `endpoint_config_digest`, `requested_model`, optional `reasoning_effort`, `approved_model_list`, `model_scope`); `call_profile` exactly when the target is `prompt`, `knowledge` or `provider_config` and a provider is used | Active versions per target; provider state; call profile when present; `state_generation` increments | `session_started.active_versions` and `session_started.provider`, plus replay of `content_activated` |
| New experience card | Kernel extraction slot after a validated extraction result | Effect `card_extracted` with the complete card record, `card_revision: 1`, `content_digest`, `slot_index` | Card catalogue and store | `session_started.card_catalogue` plus replay |
| Compressed card revision | Kernel compression slot after a validated compression result | Effect `card_revised`: the complete new revision carrying `card_id` and the new `card_revision`, `content_digest`; several revised cards in ascending `card_id` | Card catalogue and store (revision 1 uses `card_extracted` only) | Replay of `card_extracted` and `card_revised`; store rebuild matches recorded digests |
| Card retirement | Kernel deterministic rule (`cap_eviction`, `cost_stress`, `calibration`) | Effect `card_retired`: `card_id`, `card_revision`, `reason` | Removed from the active catalogue; the store archives all revisions | `session_started.card_catalogue` plus replay |
| Calibration record | Study evaluation writing and validating the record, then automatic delivery | `calibration_recorded` with the complete calibration record object | `calibrations`: latest record per partition and version; `state_generation` increments for matching enabled instances; derived stress state and calibration factor recomputed, emitting `card_retired(calibration)` where required | `session_started.calibrations` plus replay |
| Arm switches (`study`, `research`, `guardrail`) | Application at session start | `session_started.study`: kind, arm identity, call and card flags, exploration override, split and dataset presence; decision identifiers in top-level `session_started.decision_ids` | Arm flags and frozen catalogue in canonical state | `session_started` fields and replay |

- Card revisions, retirements, compression scheduling state and content-call results are canonical state but do not increment `state_generation`; `effective_parameters`, `active_versions` and `calibrations` do.
- Every study, research or guardrail arm session carries the frozen catalogue snapshot as `session_started.card_catalogue`; both arms load the same snapshot. No configuration file is edited at runtime to change a governed value.

## 3. Records and decisions

### 3.1 Identifiers and digests

- Store-assigned identifiers are monotonic six-digit numbers: `prop-nnnnnn` (proposal), `eval-nnnnnn` (evaluation record and reserved look identifier), `act-nnnnnn` (activation log entry), `ev-nnnnnn` (evidence record), `cal-nnnnnn` (calibration record), `grd-nnnnnn` (guardrail record); an adoption is `adopt-` plus the first 16 lowercase hex characters of the SHA-256 of the canonical JSON of `{campaign_id, candidate_digest}`. Exhaustion refuses the record; a number is never reused, wrapped or truncated.
- A governance decision identifier is `decision_id = "gd-" + first 16 hex characters of SHA-256(canonical JSON of the record body without decision_id and record_digest)`; its `record_digest` covers the complete record including `decision_id`. A decision is referenced in logs, pointers, events and `session_started.decision_ids` by `decision_id` alone.
- Every record binding another record or document by digest recomputes it; canonical JSON and the digest rule belong to `04-evidence-and-statistics.md` section 1. Any change to a bound source breaks the binding and requires a fresh run (`04-evidence-and-statistics.md` section 6).
- Governance records are append-only, except the proposal lifecycle fields `status`, `evaluation_id` and `decision_id`, updated in place as the proposal moves; the governance index stores the proposal's latest digest beside its status. Every other record is immutable; a correction is a new record that supersedes the old one, which is moved unchanged and stays resolvable.
- One append-only governance index lists every proposal, evaluation, governance decision, calibration record, mode transition record, activation log entry, alert delivery record and owner-settings audit entry; it gains an entry on creation, on a proposal lifecycle change and on supersession. A decision is superseded only by a later valid decision for the same target, a scope change or a higher valid revision; superseded decisions stay indexed and auditable.

### 3.2 Records, who writes them and what they carry

| Record | Identifier | Written by | Key content | Changed in place? |
|---|---|---|---|---|
| Proposal | `prop-nnnnnn` | The application's proposal writer at creation | `target`, `base_version` `{version_id, digest}`, `candidate` `{version_id, digest, path}`, `provenance_id` (required for `prompt` and `knowledge`, forbidden otherwise), `scope_digest`, optional research `candidate_id` and `screening_id` (present together), `evaluation_id`, `decision_id`, `status`, `record_digest` | Only `status`, `evaluation_id`, `decision_id`; the candidate copy `<proposal_id>-candidate.json` is immutable |
| Evaluation record | `eval-nnnnnn` | The study evaluator | Identity, protocol digest, `plan_digest` for an adoption evaluation, dataset manifest digest, card snapshot digest, candidate, baseline and model configuration digests, `subject` (`proposal_id` for a content change), `arms`, `result`, `metrics`, `diagnostics`, `sample`, `isolation`, optional `model_results` and `reused_reply_count`, `environment`, `verdict`, timestamps, `record_digest` | No; a superseded evaluation is moved unchanged and linked through the index |
| Verification result | Embedded `verifier` object | The independent verifier | `{verifier_version, binary_digest, inputs_digest, recomputed_digest, result}`; `result` is `verified` or `mismatch`; the verifier writes no files | No |
| Governance decision | `gd-<16 hex>` | The application's governance writer | `decision_kind`, `rule` (bootstrap only), `subject`, `scope_digest`, policy, threshold and protocol digests where applicable, `evidence_ids`, `look_index` and `alpha_used`, `verifier`, `verdict`, `reason_code`, `failed_checks`, `decided_by`, `plan_digest`, `holdout_evaluation_id`, `guardrail_record_id`, `inputs_digest`, `actor` and `operator_id` (manual rollback only), `uncalibrated_parameters` (one mode step only), `decided_at`, `record_digest` | No |
| Content provenance record | `ev-nnnnnn`, evidence kind `content_provenance` | The evidence recorder | For one `prompt` or `knowledge` change: target, version identifier and digest, author, `author_read_original: false`, design sources, per-file `{path, digest, result}`, and a comparison by a reviewer who differs from the author, with `blocks` of `{block_id, result}` | No |
| Activation log entry | `act-nnnnnn` | The application, single writer | The shape of section 1.3 | No; append-only |
| Guardrail record | `grd-nnnnnn` | The guardrail runner through the evidence store | `adoption_id`, `candidate_digest`, `plan_digest`, `mode`, partition, `blocks_required`, `blocks_completed`, `block_ids`, cursor times, timestamps, `status` (`passed`, `failed`, `invalid`), `guards`, `integrity`, `shadow_look_ids`, `record_digest` | No; resolved by its own record, not the evidence index |
| Monitoring record | `ev-nnnnnn`, evidence kind `content_monitor` | The monitor timer | `proposal_id`, `target`, `version_id`, `version_digest`, `activation_decision_id`, partition, `affected_instances`, `cohort_episode_ids`, `episodes_observed`, `window_complete`, window times, `M`, `guards`, `integrity_failures`, `rollback_required`, `record_digest`; `result` is `informational`, `pass` or `fail` | No |
| Rollback decision and barred ledger | `gd-<16 hex>`; `barred_candidates.jsonl` rows | Governance evaluator; the application through the evidence store | A `content_rollback` decision as in section 5; the barred row `{candidate_digest, decision_id, rolled_back_at, record_digest}` with no reason field. For a rollback bar `decision_id` is the `content_rollback` decision and `rolled_back_at` its `decided_at`; for a guardrail-failure bar `decision_id` is that candidate's holdout-pass governance decision and `rolled_back_at` is the guardrail record's `completed_at` | No; append-only |

**Provenance record.** Every `prompt` or `knowledge` change carries one `content_provenance`
evidence record, referenced by the proposal's `provenance_id` and the decision's `evidence_ids`. The
comparison procedure is project-defined: the project names the source text the new text must not
copy or paraphrase (the original), the block unit, and how a reviewer reaches each block's result.
The guide fixes the record and the pass condition. The comparison covers every text block of every
text file once, in file and block sequence. A block's
result is `pass`, `close`, `close_pending_rewrite`, `rewritten_pass` or `rewritten_fail`; a
rewritten block carries the rewritten version digest and a re-comparison by a reviewer different
from the author. `comparison.result` is `pass` only when every block passes or is `rewritten_pass`
with matching digest and a `pass` re-comparison. Activation is refused with `verdict: invalid` and
no version change when the record is missing, is not for this change, any digest differs, any file
result is not `pass`, `author_read_original` is true, the author equals a reviewer, or any block is
`close`, `close_pending_rewrite` or `rewritten_fail`. A provenance record is never a substitute for
the evaluation record.

### 3.3 Governance decision, verdicts and evidence resolution

- `decision_kind` is one of `content_activation`, `content_rollback`, `research_adoption`, `mode_promotion`, `mode_demotion`, `halt_recovery`, `halt_clear`, `bootstrap`; `halt_recovery` and `halt_clear` are the recovery decisions of `07-safety-and-reliability.md` section 3. `verdict` is one of `pass`, `fail`, `inconclusive`, `invalid`, `blocked`. `decided_by` is `auto_rule` for every automatic decision and `human` only for an optional manual rollback, with `actor` and `operator_id`.
- `scope_digest` binds a decision to its scope: for content activation and research adoption it is the SHA-256 of the canonical JSON of `{"target", "base_version_digest", "candidate_digest"}`, adding `endpoint_config_digest` and the activated `model_scope` array for `provider_config`; for a rollback the candidate is the restored digest and the base the current active digest. The decision and the proposal carry the same scope digest. For `halt_recovery` and `halt_clear` the subject is `{"causes": [...], "scope": "all"}` as defined in `07-safety-and-reliability.md` section 3, and their `scope_digest` is the SHA-256 of the canonical JSON of that subject. For `content_activation` and `research_adoption` the `subject` is `{target, version_id, version_digest, candidate_digest, proposal_id}`; for `content_rollback` it is `{target, version_id, version_digest}` with `proposal_id` only when the restored activation entry has one.
- `evidence_ids` is a fixed sequence with no duplicate. Every identifier must resolve in its store with matching type and digest; an unresolved identifier, duplicate, type mismatch or digest mismatch makes the decision `invalid` or the verifier result `mismatch`. Every record cited by a passing decision must pass in its own class, with one declared exception: a `content_monitor` record with `rollback_required: true`, or (for a manual rollback only) an incomplete window record at `monitor_window_max_days` with `rollback_required: false` and no integrity failure, is the qualifying evidence of a passing `content_rollback` decision and is valid for that decision only.
- For a passing proposal-backed `content_activation` or `research_adoption`, `evidence_ids` is `[<provenance_id>, <eval-id>]` for `prompt` and `knowledge`, and `[<eval-id>]` for `card_policy`, `provider_config` and a research nomination; a `fail`, `inconclusive` or `invalid` decision uses the same sequence with the evaluation record of that decision, or `[]` when no evaluation record exists. A screening record `scr-` is rejected (`decision_grade: false`), and an orphan look minimal record is rejected. A decision `blocked` with `reason_code: budget_exhausted` has `evidence_ids: []` and no evaluation record.
- `verifier.result: mismatch` makes the decision `invalid`, changes no active version, pointer, mode or state, and notifies through the `governance_decision` warning alert of `07-safety-and-reliability.md` section 9.

## 4. The change flow

| Step | Precondition | Writer | Exit behaviour |
|---|---|---|---|
| Proposal | A proposal host (research root and offline run mode); on any other host exit 2 and no record; `base_version` equals the active pointer version at creation; for a research candidate the digest equals the screening record's `candidate_digest` | The application's proposal writer | Proposal `prop-nnnnnn`, status `draft`, immutable candidate copy; a stale base is refused with no proposal; a screening record is never evaluation evidence and a nomination opens no holdout data |
| Freeze the adoption plan and study protocol | The proposal exists; before any decision-grade data is read | The adoption controller | Immutable plan and study protocol with digests; proposal `evaluating`; at most `adoption_parallel_candidates` candidates and `adoption_parallel_guardrails` guardrails per partition; a further candidate is queued without a look |
| Holdout evaluation | Frozen plan; an exclusive unused segment; the preceding look index has a committed terminal outcome; next look index and `alpha_k` from the look ledger (`04-evidence-and-statistics.md` section 4) | The study evaluator | Complete paired evaluation record with verdict `pass`, `fail`, `inconclusive` or `invalid`, or `blocked` with no evaluation record when the study budget is exhausted; the look is consumed in every case |
| Guardrail | Runs after a passing statistical decision and its verified governance decision (the decision is written before the guardrail), on new live input after candidate freeze in simulated effects only, with no external effect adapter, credential, effect command or pointer change; its `passed` record is required for activation only in a real-consequence target mode | The guardrail runner through the evidence store | `grd-nnnnnn` with status `passed`, `failed` or `invalid`; failed or invalid bars the candidate and emits `owner_action_required`; otherwise waits, advancing at most one block per UTC day |
| Independent verification | A terminal evaluation outcome, or a blocked budget outcome with no evaluation record; the verifier starts from empty state and reads only raw records | The independent verifier | A `verifier` object with `result` `verified` or `mismatch`; a verifier process failure yields no object; the verifier writes no files |
| Governance decision | A verifier result for a terminal outcome | The application governance writer | One `gd-*` decision: on `verified` it takes the outcome's verdict (`pass`, `fail`, `inconclusive`, `invalid` or `blocked`) and its notification; on `mismatch` it is `invalid` with no state change and an alert |
| Activation | Decision `pass` with verifier `verified`; a `passed` guardrail for the same candidate and plan in a real-consequence mode; automation freeze flag false; base version still active; scope digest matches; provenance passes for `prompt` and `knowledge`; a passing provider contract record for an openai-compatible endpoint | The application, single writer | Log entry appended, pointer updated, `content_activated` delivered to every running instance; a refusal changes no state and writes no event; the core updates the version and increments `state_generation`; the next decision request carries the new identifiers and digests |
| Monitoring | Activation applied; affected instances are the enabled instances of the authorising evaluation's partition whose active versions show the activated version in the window and whose session mode equals the activation entry's `mode_at_activation`. The monitor cohort is the set of closed episodes of those instances observed after activation, up to `monitor_window_episodes`; `M` is the number of closed episodes observed so far, and each guard is computed over the cohort by its definition in `04-evidence-and-statistics.md` section 3 on the active arm | The monitor timer | `content_monitor`: `pass` when the window is complete with `rollback_required` false, `fail` when complete with it true, `informational` while incomplete; the four guards and thresholds come only from the authorising evaluation record named by `holdout_evaluation_id` |
| Automatic rollback | A `content_monitor` record with `rollback_required: true`, or a manual rollback with qualifying monitor evidence | Governance evaluator writes `content_rollback`; the application applies it | The previous qualified version is restored, the log entry has `cause: rollback`, the pointer is updated, `content_activated(cause=rollback)` is delivered, the owner is notified, the candidate digest is barred |

**Closed outcome table.** Every case the flow can reach has one outcome.

| Case (step and outcome) | Decision written | Proposal status | Effect and next step |
|---|---|---|---|
| Proposal refused: base differs from the active pointer | None | No proposal | No record; exit 2 |
| Plan frozen, candidate admitted | None | `evaluating` | A look line is appended before holdout data is read; no other candidate shares the segment |
| Holdout evaluation `pass`, verifier `verified` | `research_adoption` or `content_activation`, `pass` | `evaluated` | Guardrail where the target mode requires it, then activation |
| Holdout evaluation `pass`, verifier `mismatch` | `invalid` | `rejected` | No state change, alert; the look counts once and is not a discovery |
| Holdout evaluation `fail`, verifier `verified` | `fail`, `reason_code: fail` | `rejected` | Notify; no state change |
| Holdout evaluation `invalid`, verifier `verified` | `invalid`, `reason_code: invalid` | `rejected` | Notify; no state change |
| Holdout evaluation `inconclusive`, retries remaining | None | `evaluated` | Retry the same candidate on new unviewed data with a new segment and plan; the proposal returns to `evaluating` |
| Holdout evaluation `inconclusive`, retries exhausted | `inconclusive`, `reason_code: retry_exhausted`, carrying the last `look_index`, `alpha_used`, `holdout_evaluation_id` | `rejected` | No new plan; notify |
| Holdout study budget exhausted (exit 75) | `blocked`, `reason_code: budget_exhausted`, `failed_checks: ["budget.max_model_tokens"]`, `evidence_ids: []`, carrying the open look's `look_index` and `alpha_used` | `rejected` | No evaluation record; the look settles as a non-discovery; notify |
| Verifier process failure: no verifier object | None | `evaluated` | Look unsettled, next look line waits; a later adoption pass reruns verification; one `owner_action_required` warning `adoption_verifier_failure` |
| Guardrail `passed` | None | `evaluated`, or `activated` if activated before the guardrail | Real-consequence activation allowed; no alpha spent |
| Guardrail `failed` or `invalid` | None | `rejected` before activation, `activated` if already activated in a lower mode | Candidate barred, `owner_action_required`; real-consequence activation refused; a later promotion is blocked with `content_guardrail_failed`; a change active in a lower mode is not rolled back for this |
| Guardrail incomplete or running | None | Unchanged | Real-consequence activation refused without `content_activated`; waits for blocks, at most one per UTC day; no deadline, no repeated alert, and no `owner_action_required` while no `passed` record exists |
| Activation refused: automation freeze flag true | None | Unchanged | No state change, log entry, event or repeated notification; the package is retried after unfreeze |
| Activation refused: base or environment changed | For a changed base a terminal decision with the existing verdict `invalid` and `reason_code = invalid` (the queue ledger records `stale_base`); for a changed environment the same terminal decision with the existing verdict `invalid` and `reason_code = invalid` (the adoption state records `stale_inputs`); neither is a discovery, each settles the look, and each raises the usual `governance_decision` warning alert of `07-safety-and-reliability.md` section 9 | `rejected` | Closed without retry; the next activity nominates a new candidate |
| Activation refused: provenance fails, a scope digest differs for the same base, or provider contract missing | `invalid` for a failing provenance record; a refusal with no state change for a scope mismatch or missing contract. A changed base is the row above, not this row | `rejected` for failing provenance; unchanged otherwise | No version, pointer or state change |
| Monitoring complete, no guard fails, no integrity failure | None | `activated` | Monitor `pass`; the version stays in force |
| Monitoring incomplete at `monitor_window_max_days` | None | `activated` | Monitor `informational`; one `owner_action_required` warning with detail `content_monitor_incomplete`; no rollback; the version stays in force until a manual rollback or a later activation |
| Monitoring complete with a failed guard, or any non-empty `integrity_failures` | `content_rollback`, `pass` | `rolled_back` | Previous qualified version restored; candidate barred; owner notified |

**Fail-closed rules.**

- Missing evidence, a missing look line, a digest mismatch, insufficient sample, an unresolved guardrail record or an unreadable decision input is held or closed as `invalid` or `blocked`, never treated as a pass.
- An adoption holdout look is never orphaned: an evaluation `pass` with no committed decision after a verifier process failure leaves its look unsettled, holds the next look line, keeps the proposal `evaluated` and reruns verification on the next adoption pass; a changed base or environment settles it as the terminal decision of the row above.
- A `fail`, `invalid` or `blocked` decision changes no active version, pointer, mode or state and produces proposal status `rejected`. After `activated`, any further plan freeze, evaluation, activation decision or retry is refused; only a late guardrail record and a `content_rollback` decision remain accepted. `rejected` and `rolled_back` are terminal; a new candidate needs a new digest and a new proposal.
- `rollback_required` is true when the monitoring window is complete and a listed guard fails, or when `integrity_failures` is non-empty even for an incomplete window. The integrity codes are `missing_guardrail_record` and `content_call_failure_rate` (at least `monitor_content_call_min_attempts` content calls over the cohort and a failure share at or above `monitor_content_call_failure_rate`).
- Other configured partitions run the activated version without an automatic monitor cohort or rollback for this activation; no threshold is borrowed across partitions. A monitoring record that triggers a rollback is valid evidence for that `content_rollback` decision only and never counts towards an activation; the same holds for a manual rollback in section 5.

## 5. Rollback and start-up validation

### 5.1 Which version a rollback returns to

- A rollback restores the previous digest of a target and records why: the monitor evidence identifier, or the operator's evidence identifier for a manual rollback.
- Choose from the active pointer version: take the latest activation log entry (largest `activation_id`) with `cause = activation` whose `version_id` and `version_digest` equal the active version (rollback entries are never sources) and read its `previous_*` pair as the first candidate.
- If that candidate's latest activation entry has an unresolved `content_monitor` with `rollback_required: true`, or its `candidate_digest` is in `barred_candidates.jsonl`, skip it along its own activation entry to the next previous candidate; repeat until a target qualifies.
- If the search reaches a first install with no `previous_*` pair, or no candidate qualifies, no decision is written and the command exits 2. Only an `activated` proposal can become `rolled_back`; a rollback entry is not itself subject to rollback; a rollback opens no monitor window and never triggers a further automatic rollback; a first install is not monitored.

A `content_rollback` decision has `subject` `{target, version_id, version_digest}` (with
`proposal_id` only when the restored activation entry has one); `scope_digest` over
`{"target", "base_version_digest": current, "candidate_digest": restored}`; no `policy_digest`,
`thresholds_digest`, `protocol_digest`, `look_index` or `alpha_used`; `evidence_ids` containing
exactly the qualifying monitor record; and `decided_by` `auto_rule`, or `human` with `actor` and
`operator_id`.

- A manual rollback requires a monitor record with `rollback_required: true`, or an incomplete window that has reached `monitor_window_max_days` with `rollback_required: false` and no integrity failure; it also sets the automatic-adoption freeze until the operator clears it.
- The verifier recomputes from the pointer, the activation log, the barred list and the cited record that the current digest is active, every skipped target is unqualified, the restored pair is the first qualified previous pair, the cited record qualifies (including the four guards and `rollback_required`), and `inputs_digest` matches. `verdict` is `pass` only when the verifier result is `verified` and the condition holds.
- The rolled-back candidate digest is permanently barred from automatic adoption; a new attempt needs a new digest and a full new evaluation.
- Rollback commit recovery: a pass `content_rollback` decision is the commit journal for its rollback. When it exists with verdict `pass` and `verifier.result: verified`, its `decision_id` has no log entry, it is the latest content decision for the target, and the pointer's `version_digest` equals its `scope_digest.base_version_digest`, the application appends the log entry with `cause: rollback` and updates the pointer without writing a second decision or entry. If the pointer digest differs or verification fails, start-up exits 3 and a running control request refuses without overwriting the pointer.

### 5.2 Start-up validation

The full start-up sequence and pending mode transitions belong to
`06-operating-modes-and-autonomy.md` section 6. An external-service mode is one whose actions can
leave the system: the three upper modes of the ladder, from the demo mode through the two
real-consequence modes (see `06-operating-modes-and-autonomy.md` section 1).

| Check | Condition | Outcome |
|---|---|---|
| Required active entries | Every mode requires an active pointer entry for `prompt`, `knowledge` and `card_policy`, and for `provider_config` when a provider is configured or used | The session starts with the pointer's active versions from `session_started.active_versions` |
| First install | A required target has no active version and no activation log entry | Installed once by the deterministic first-install decision of section 1.4, in its fixed write sequence |
| Pointer behind log | No active entry, or the latest log entry is newer than the pointer, and the entry's decision verifies and its previous digest equals the pointer digest (or the target had none) | The application completes the pointer from the log entry without a second log entry |
| Pointer and log disagree | The latest log entry is newer than the pointer and its `previous_version_digest` differs from the pointer's `version_digest` | Start-up refuses closed (exit 3) and does not overwrite the pointer; a running control request refuses with exit 3 |
| Activation decision validity | External-service mode: a target's active version lacks a valid activation entry and decision (log entry version and digest equal the pointer entry, `entry_digest` recomputes, `decision_id` names a `gd-*` record with verdict `pass` and either `decision_kind = bootstrap` or `verifier.result: verified`) | Start-up refuses |
| Unresolved rollback trigger | External-service mode: the latest content monitor record for the active version has `rollback_required: true` with no later rollback decision | Start-up refuses |
| Lower modes | A mode below the external-service modes | Pointer entries are required and read; the activation decision validity and rollback trigger checks are skipped |
| Second first install | A target that already has an active version or activation entry is presented for a first install | Invalid; start-up refuses |
| Rollback commit recovery | A pass `content_rollback` decision with no activation entry under section 5.1 | The log entry and pointer are completed; otherwise start-up exits 3 |

A missing item fails closed: an unverified bootstrap decision is invalid; a missing active entry is
installed only by the one-time first-install decision when neither an active version nor an
activation entry exists; a version without a valid decision or with an unresolved rollback trigger
may not be used in an external-service mode.

## 6. Provider configuration changes and model scope

A change of provider, endpoint configuration, requested model, reasoning effort or approved model
list changes the model configuration of every later request and the identity of the model behind
every decision. It is therefore a governed change: a proposal with target `provider_config`,
evaluated like any other content change.

- A first `provider_config` version has no active baseline; it is installed once by the first-install decision (section 1.4) without evaluation.
- Both evaluation arms use the same card catalogue snapshot. The two arms are `baseline` (current configuration and current scope) and `candidate` (candidate configuration and the candidate document's `model_scope`). The paired comparison is candidate against baseline; it passes only by the verdict rule of `04-evidence-and-statistics.md` section 3 (`p_value <= alpha_k`, lower bound strictly greater than `min_effect`, every guard passing).
- `model_scope` is the exact list of `{provider_kind, endpoint_config_id, returned_model}` objects, sorted ascending by that tuple, that the kernel uses for the scope guard (`model_identity` in `02-experience-store.md` section 5.2). It contains the candidate's approved model list and may also contain the previous model's identities. A wider scope is a normal proposal evaluated on the same two arms; there is no third arm and no second comparison.
- Cards outside the candidate's `model_scope` are excluded by the scope guard and retained unchanged under their labels; cards inside it are retrievable under retrieval and cross-model weight rules once active. No card is deleted or relabelled by a model change.
- The proposal's and a passing decision's `scope_digest` use the candidate document's `model_scope`. On activation the decision's `scope_digest`, `content_activated.provider_config.model_scope` and the active scope equal that array; a differing scope digest refuses activation with no state change.
- Reverting the model through a new proposal, or rolling back to the previous `provider_config` version, restores the previous scope and its cards become retrievable again.
- Prompt, schema and knowledge versions do not restrict retrieval: a card's value is its episode evidence. A `prompt` or `knowledge` change is evaluated against the same card store in both arms, and cards keep their recorded version labels for audit.
- For an endpoint kind that requires a contract test before use (in the reference design the OpenAI-compatible chat endpoint), activation requires a passing `provider_contract` evidence record whose endpoint identity and capability digest match.

**Variable model alias.** When either arm requests a variable-model alias, the evaluation record
carries `model_results`:

- One entry for each `returned_model` that occurs in at least one block where every deciding call in both arms returned that model (that entry's block set), sorted by `returned_model` ascending. A deciding call is a `plan` or `decide` call of a block; extraction and compression calls are not deciding calls. Blocks whose deciding calls returned different models belong to no entry, and a model in no such block has no entry.
- Each entry computes `value`, `lower`, `upper`, `p_value`, `min_effect` and `guards` with the same definitions on its block set, `N` equal to the number of blocks in that set, guards aggregated over both arms in that set.
- An entry's verdict is `inconclusive` when its block count or either arm's labelled count in that set is below the registered minimum; otherwise `pass` when `p <= alpha_k`, `lower > min_effect` and all listed guards pass, and `fail` otherwise. The independent verifier recomputes every entry from the raw arm logs.
- When the evaluation record's verdict is `pass` or `fail`, exactly one returned model occurred: its block set is all blocks and its entry verdict equals the primary verdict. When two or more distinct `returned_model` values occur in the evaluation's deciding calls, the verdict is `inconclusive`.
- On `provider_config` activation, calls already issued or dispatched are not interrupted or re-sent: they keep the captured endpoint identity, digest and cost entries, reservations remain held, daily counters do not reset, in-flight requests become stale and there is no automatic provider switch.

## 7. Link to mode promotion

Mode promotion, the mode ladder and the mode gate are owned by `06-operating-modes-and-autonomy.md`
sections 1 to 4. Two links from governed content to a `mode_promotion` decision are owned here.

1. **Entry into real consequences.** The promotion that enters the first real-consequence mode requires no calibration record, but its decision carries `uncalibrated_parameters`: an array of `{instance_id, name, value}` for every enabled instance and every effective parameter whose basis category is `explicit assumption (uncalibrated)`, sorted by `(instance_id, name)` ascending. Every parameter in the project's parameter table carries one basis category: `measured` (rests on a recorded study or calibration), `chosen policy` (set by the owner) or `explicit assumption (uncalibrated)` (a starting value not yet measured). The mode gate writes it, its notification displays the list, and every other decision omits it. At the moment real consequences begin, the list states which numbers rest on assumptions rather than measurement.
2. **The highest step.** The promotion from the first real-consequence mode to the highest mode requires every enabled instance partition to have a current valid calibration record whose `cost_model_version` equals the active version of the reference model that estimates the card's cost or outcome (the reference design's simulator cost model, `02-experience-store.md` section 5.4) and whose `verdict` is `within`, and the decision's `evidence_ids` to contain each such `calibration_id`. A missing, stale or `exceeds` record yields `blocked` with `reason_code: calibration_required`, `failed_checks` with exactly one element (the first failing partition in ascending sequence), and no promotion.

- A calibration record is governed content too: it arrives as a `calibration_recorded` input event (section 2), written and validated by a study evaluation and delivered through the content class of the control channel. An offline calibration study and a calibration built from recorded real outcomes both produce such a record `cal-nnnnnn`, resolved in the governance index; a passing promotion decision requires `verdict: within`.
- A policy parameter leaves the `explicit assumption (uncalibrated)` category through a registered offline study. The reference model's parameters change category only through a calibration record built from recorded realised outcomes.
- A `bootstrap` content decision never satisfies a mode step; only a `mode_promotion` decision with verdict `pass` and a verified verifier promotes.
- A content version activated in a lower mode without a guardrail must complete its guardrail and have a `passed` record for the same candidate and plan before promotion into a real-consequence mode; a first-install version (section 1.4) has no candidate or plan, so this condition does not apply to it. The gate blocks with `content_guardrail_required` while no passed record exists (including an incomplete guardrail) and with `content_guardrail_failed` when a failed or invalid record exists; the failed case takes precedence.
- The mode gate keeps its own attempt ledger per mode period and target; its statistical attempts are safety gates, never enter the content look ledger and are not discoveries (`06-operating-modes-and-autonomy.md` section 3).

## 8. The automatic adoption flow

### 8.1 Steps and writers

After a nomination or an operator proposal the program runs the whole sequence without an operator
step. A research nomination decides as `research_adoption`, an operator proposal as
`content_activation`; the rules are otherwise identical.

| Stage | What the program does | Record and writer |
|---|---|---|
| 1. Entry | A research nomination (at most one per campaign, `05-auto-research.md` section 11) or an operator proposal for any of the four targets enters the adoption path | For a nomination the controller invokes the proposal writer before any plan freeze (target `card_policy`, base version, candidate digest, candidate and screening identifiers); if creation fails no plan, look or spend is written and the candidate stays queued. An operator proposal already has its `prop-*` record; its queue line carries the partition and base version |
| 2. Pending adoption queue | A per-partition append-only queue of capacity `adoption_queue_capacity`. A research candidate enters only after screening and assessment committed with verdict `pass` and every guard passed; an operator proposal is admitted without a screening. A candidate whose base version differs from the current active version is marked `stale_base` without a look, and a later change of the active version removes queued candidates as `stale_base`. Two research entries for the same partition and option key: the later replaces the older, marked `candidate_superseded`; operator proposals neither replace nor are replaced. A full queue marks a new candidate `not_queued_queue_full`; no queued candidate is evicted. Operator proposals come first, then research candidates by their fixed validation score; the ranking is fixed before holdout data is read and never changed in response to outcomes | Queue ledger lines, written by the adoption controller |
| 3. Attempt plan | Before any decision-grade data is read, freeze an immutable attempt plan (attempt index, proposal and campaign identifiers, candidate and base version, target, partition, manifest digest, segment, blocks, holdout range, thresholds and digest, guardrail plan, strictness, owner settings revision and digest, freeze time, plan digest) and the paired study protocol registered at the freeze time. Any later change of threshold, sample, alpha, segment or owner setting requires a new plan | The plan and protocol by the adoption controller; the proposal moves to `evaluating` |
| 4. Holdout admission | Resolve the segment and append `segment_allocated`; freeze the plan; then, only when the immediately preceding look index has a committed terminal outcome, reserve the next `eval-` identifier, append `segment_sealed` with it, append exactly one line to the global look ledger and run the two-arm replay immediately | Segment ledger and look line through the study-registration interface; no second identifier allocated |
| 5. Evaluation and verification | The study evaluator writes the complete paired evaluation record; the independent verifier runs on every terminal outcome (`pass`, `fail`, `invalid`, terminal `inconclusive`, `blocked`) from raw records and an empty state; the governance writer writes one `gd-*` decision | Evaluation record and decision through the application's services |
| 6. Guardrail | After a decision `pass` with verifier `verified`, a shadow guardrail runs on new live input with simulated effects only, the card snapshot frozen at plan time, no external effect adapter, credential, effect command or pointer change. It evaluates only the four guards and integrity, never the primary metric, spends no alpha and can only veto; it advances at most one block per UTC day | `grd-nnnnnn` record and audit shadow-look lines through the evidence store |
| 7. Package and sync | For a passing candidate the controller writes a package: plan, protocol, environment, card snapshot, dataset manifest, candidate files, pre-write proposal snapshot, look line copy, arm logs and metrics, evaluation copy, guardrail record copy when one exists, digest listing, verifier output and the decision. A one-way sync copies it automatically to the live host inbox on a fixed cadence and retries a failed copy; no per-package action is needed. The live host never reads the research root; the research host never reads the live data root | Package under the research root; sync reads only the outbox and inbox |
| 8. Live apply | The live timer scans package directories in ascending name sequence and works only from their contents. It verifies every packaged file against the digest listing and every digest linking plan, protocol, look line, evaluation, proposal, guardrail record and decision; checks the packaged environment against the live pointer, version files and effective configuration; and checks that the target's active version equals the plan's base version. While the automation freeze flag is true it makes no further change. Otherwise: (1) if a log entry for the package decision and version exists, skip; (2) else if a matching decision record exists, activate from it without rewriting it or rerunning the verifier; (3) else register the packaged proposal and evaluation, write the candidate copy, install the content files byte for byte, rerun the independent verifier with the package as input root, and record the decision without a second identifier | The application, through its services |
| 9. Activation | Write the log entry, update the pointer and deliver `content_activated`. For a real-consequence target mode require a `passed` guardrail record for the same adoption, candidate digest and plan; refuse without writing `content_activated` while none exists or the record is failed or invalid | The application, as single writer |
| 10. Monitoring and closure | Run the content monitor over the frozen window; a breach writes `rollback_required: true`. Every terminal outcome writes one replayable decision record and notifies with `governance_decision`; a rolled-back or guardrail-failed candidate is barred. The next scheduled activity creates a new candidate without waiting for a person | Monitor record, rollback decision, barred row and notifications |

**Retry after `inconclusive`.** An `inconclusive` holdout verdict may retry the same nomination on
new unviewed data at most `adoption_inconclusive_retry_limit` times. A retry keeps the adoption
identifier, increments the attempt index, chooses a new unsealed segment, freezes a new plan with
the previous evaluation identifier, appends a new look line and records an `inconclusive_retry`
queue row. Intermediate attempts write evaluation records but no decision. When the count exceeds
the limit, a `retry_exhausted` row and one terminal decision (`inconclusive`,
`reason_code: retry_exhausted`, last `look_index` and `alpha_used`) close the candidate; no new plan
is frozen. The guardrail has no retry: an incomplete guardrail stays waiting on the same guardrail.

**Response reuse.** Enabled only for a `card_policy` candidate and only in the holdout phase. When
the candidate arm's full request digest equals the baseline arm's digest at the same decision point
(same prompt, knowledge, cards, schema, model and parameters), the candidate arm reuses the recorded
reply, records `isolation.reused_response_digest` and `reused_reply_count` and makes no provider
call. Reuse share is an audit quantity only; budgets use the worst case of no reuse. Screening arms,
the guardrail and other targets never reuse replies.

**Automation freeze and monthly cap.** While the automation freeze flag is true the controller
starts no new holdout evaluation and no new guardrail block, appends no look line, freezes no plan,
consumes no look index or alpha and emits no duplicate notification; queued candidates and passed
packages wait and resume when the flag clears, and committed blocks and calls are not undone. The
single monthly assessment spend cap `adoption_monthly_assessment_spend_cap_usd` applies to charged
endpoints across all adoption evaluations and guardrails: at cap zero no charged assessment spend
occurs, the trial queues with `waiting_reason: waiting_monthly_cap` and raises one
`owner_action_required` notification with detail `adoption_monthly_assessment_cap_zero` per charged
endpoint; a positive cap reached at a block boundary pauses without interrupting the block, and the
same trial resumes on the first day of the next UTC month without a new look or a restarted window.
Reaching the monthly cap is not a study budget exhaustion.

### 8.2 The three requirements on the evidence steps

- **Exclusive holdout segments.** Each segment belongs to one partition and one dataset manifest scope; overlap and reuse are checked only inside that scope by block range. The controller picks the lowest aligned range of `B = adoption_holdout_blocks_<strictness>` blocks not overlapping any allocated or sealed segment of the same scope. A sealed segment is never released, reused or overwritten; only a segment allocated and never sealed may be released (`segment_released`), for example after a stale base before any look. If no unused range exists the candidate stays queued without a look. The rule protects the independence of each look (`04-evidence-and-statistics.md` section 2).
- **Serial look settlement.** The next look line may be appended only after the immediately preceding look index has a committed terminal outcome: an evaluation record with verdict `fail`, `invalid` or `inconclusive`; a `study_holdout` pass evaluation; the governance decision following an adoption evaluation `pass`; or a blocked content decision with `reason_code: budget_exhausted`. Append and outcome commit happen under the evidence root lock in look index sequence. Candidates may be prepared, queued and planned in parallel, but look opening and settlement are global and serial, so every `alpha_used` is computed from discoveries already committed and cannot change later (`04-evidence-and-statistics.md` section 4).
- **Online error-rate control.** Holdout looks use one installation-wide append-only look ledger and the LORD++ online false-discovery-rate rule at the `alpha_budget` frozen on the first line (from `study_alpha`). A look is a discovery only through a `pass` governance decision with `verifier.result: verified`; an evaluation `pass` alone, or a decision `invalid`, is not. The guardrail and the monitoring window spend no alpha; the mode gate keeps an independent ledger. The formula and the ledger schema belong to `04-evidence-and-statistics.md` section 4.

### 8.3 What is recorded but does not pass

- Screening records (`scr-*`) are marked `decision_grade: false`, never enter `evidence_ids` and never open holdout data; a nomination is at most a proposal.
- A `study_holdout` pass consumes its look index but is not a discovery. `fail`, `invalid`, `inconclusive`, `blocked` and an orphan line are non-discoveries.
- An orphan look minimal evaluation record (`invalid` / `invalid` / `orphan_look`) settles a study holdout line with no committed result and is never evidence; an adoption holdout is never orphaned.
- An intermediate `inconclusive` attempt writes an evaluation record but no decision. A shadow look from a guardrail run is an audit line only; it advances no look index and spends no alpha.
- A `live_performance` evaluation record is observational: verdict `descriptive`, result `informational`, never decision evidence. A content provenance record is never a substitute for an evaluation record.
- Results that do not pass are kept: failed, aborted and invalid runs are retained with their logs and never pooled into statistics; a superseded evaluation is moved unchanged and stays indexed (`04-evidence-and-statistics.md` sections 6 and 7).

## Example: a governed change in a trading system

This section is an example. Setting: a single-account trading system on a crypto perpetual venue,
15-minute candles, a card-based experience store and the reference mode ladder (`offline`, `simulated`,
`demo`, `limited`, `full`).

A research campaign screens a `card_policy` candidate raising `cards_per_side` from 10 to 12 on the
validation split and nominates it. The controller creates `prop-000042` before freezing `plan-1`
with a sealed holdout segment of 30 blocks on the BTC 15-minute stream. The preceding look is
settled, so look 7 is appended and its `alpha_used` comes from the LORD++ rule. Both arms replay the
sealed segment with extraction disabled and the same card snapshot; the candidate passes the primary
metric and the four guards. The independent verifier returns `verified`, and decision `gd-...` with
verdict `pass` and `evidence_ids: ["eval-000123"]` is written.

The package is copied to the live inbox and applied in `demo`: no guardrail is required
there, so the log entry is appended, `active_versions.json` is updated and `content_activated`
reaches the running instance. The background guardrail runs for 12 blocks; a later promotion to
`limited` is blocked with `content_guardrail_required` until guardrail record `grd-000007` is
`passed`. After activation the monitor cohort of 40 closed episodes is collected; if a guard fails,
the monitor record has `rollback_required: true`, a `content_rollback` decision cites it, the
pointer returns to `card_policy-v1`, `content_activated(cause=rollback)` restores the old
parameters, the candidate digest is barred and the owner is told.

A separate change replaces the model: the candidate `provider_config` declares the new model and a
`model_scope` that also lists the previous model identity, so cards produced under the old model
stay retrievable. Because the endpoint is a variable-model alias returning two different model names
in deciding calls, the evaluation verdict is `inconclusive` and the change is not adopted until a
new attempt returns one model and passes.

## Parameters to set for your own project

| Parameter | What it controls | Set by | Reference default (example) |
|---|---|---|---|
| Governed targets | The closed list of content kinds a governed change may modify | project design | `card_policy`, `prompt`, `knowledge`, `provider_config` |
| Proposal authors | Who may create a proposal on the proposal host | owner and project design | Operators with access to the proposal host; research nominations |
| First-install content | The shipped prompt, knowledge and provider configuration and the defaults from which `card_policy-v1` is generated | project design | The project's own v1 content |
| `study_alpha` | The false-discovery-rate budget, frozen on the first look ledger line | owner | `0.05` |
| `study_min_effect`; `study_guard_max_block_drawdown`, `study_guard_uncertain_share`, `study_guard_invalid_decision_rate`, `study_guard_model_tokens_per_block` | The minimum effect a passing lower bound must strictly exceed, and the four guard thresholds | project design | `0`; `6.0`, `0.2`, `0.1`, `2000000` |
| `adoption_strictness` | Selects the holdout, guardrail and minimum-episode profile | owner | `standard` |
| `adoption_holdout_blocks_standard`, `_strict`, `_fast` | Holdout blocks per strictness profile | project design | `30`, `60`, `20` |
| `adoption_guardrail_blocks_standard`, `_strict`, `_fast` | Guardrail blocks per strictness profile | project design | `12`, `20`, `6` |
| `adoption_min_episodes_per_arm_standard`, `_strict`, `_fast` | Minimum labelled episodes per arm per profile | project design | `30`, `60`, `20` |
| `adoption_inconclusive_retry_limit` | New-data retries after an `inconclusive` holdout verdict | project design | `2` |
| `adoption_parallel_candidates` | Concurrent adoption candidates per partition | project design | `3` |
| `adoption_parallel_guardrails` | Concurrent guardrails per partition | project design | `3` |
| `adoption_queue_capacity` | Queued candidates per partition | project design | `12` |
| `adoption_monthly_assessment_spend_cap_usd` | Monthly cap on adoption assessment spend on charged endpoints; zero forbids charged spend | owner | `0` |
| `monitor_window_episodes` | Closed episodes in the cohort that complete a monitoring window | project design | `40` |
| `monitor_window_max_days` | Maximum span of a monitoring window before the incomplete-window warning | project design | `30` |
| `monitor_content_call_failure_rate` | Failure share of content calls that sets an integrity failure | project design | `0.20` |
| `monitor_content_call_min_attempts` | Minimum content-call attempts before the failure-share check applies | project design | `20` |
| `calibration_min_matched`, `calibration_min_samples` | Minimum matched executed units and matched episodes before a calibration record is issued | project design | `200`, `30` |
| Automation freeze | Operator flag that stops new evaluations, guardrail blocks and automatic activation until cleared | operator | No default freeze |

## Checklist

- [ ] The governed targets are a closed list with no separate parameter-set target, and each version has an identifier and a digest over one defined document.
- [ ] `card_policy` holds exactly the governed parameters, rejects other keys, and validates values against the parameter table.
- [ ] The kernel never reads a file: every governed value arrives as an input event, enters state, is frozen in snapshots and is rebuilt by replay.
- [ ] The pointer is written only after the activation log entry, a mismatch fails start-up closed, and every log entry names its governance decision (every non-bootstrap activation event carries `decision_id` and `activation_record_digest`).
- [ ] A first install happens once per target through a deterministic bootstrap decision, emits no `content_activated`, and never satisfies a mode step.
- [ ] A proposal has one immutable candidate copy and only `status`, `evaluation_id` and `decision_id` updated in place; every evaluation record is digest-bound and unedited, and a superseded record is kept and linked.
- [ ] A passing decision cites only records that pass in their own class, and no screening record appears in `evidence_ids`.
- [ ] Every activation path passes the independent verifier, and a `mismatch` makes the decision `invalid` with no state change.
- [ ] An adoption holdout uses an exclusive segment and a serial look line with the next look index.
- [ ] An `inconclusive` evaluation retries only within the limit and, when exhausted, writes one terminal decision.
- [ ] The guardrail runs after a passing decision, evaluates only guards and integrity, spends no alpha and can only veto.
- [ ] A rollback restores the first qualified previous version, leaves an append-only record, and bars the rolled-back candidate digest.
- [ ] Start-up applies the same pointer, log and decision consistency rules as a running control request and fails closed on a missing or mismatching item.
- [ ] A provider or model change is a governed `provider_config` proposal evaluated against the current configuration, and activation binds the same `model_scope`.
- [ ] A variable-model alias produces one `model_results` entry per returned model seen in blocks whose deciding calls all returned it, and two or more returned models in the deciding calls produce `inconclusive`.
- [ ] A promotion into real consequences records the uncalibrated parameters, and the next step requires a current `within` calibration record for every enabled partition.
- [ ] Monitoring records a complete or incomplete window, and a rollback happens only through a `content_rollback` decision with verdict `pass`.

## Common ways this goes wrong

### The proposal carries activation authority

What happens: a proposal, a nomination or a model-written draft writes the pointer or switches a
version directly, so an idea takes effect with no holdout evaluation, independent verifier or
governance decision. Why: an agent that can propose and apply in one path has no point at which an
objective gate can say no. Preventing rule: only the application applies a verified governance
decision; the proposal writer writes a `draft`, and the pointer is written only after the activation
log entry whose `decision_id` is a `gd-*` decision with verdict `pass`.

### The evaluation record can be edited by hand

What happens: an evaluation verdict or guard value is adjusted after the run and the decision cites
a result nobody recomputed. Why: records not bound by digest cannot tell an edit from a result.
Preventing rule: records are append-only and digest-bound; the independent verifier recomputes from
raw records and an empty state, and any difference is a `mismatch` that makes the decision
`invalid`.

### Activation does not cite a decision, or the pointer runs ahead of the log

What happens: after a crash a version appears in force with no log entry, or the pointer and log
disagree, and a reader cannot tell which version is active. Why: two files written independently can
diverge at any crash point. Preventing rule: the activation log is the commit journal written first,
the pointer after; start-up and control requests complete the pointer from the log, and a
`previous_version_digest` mismatch exits 3 without overwriting the pointer.

### Rollback has no qualified previous version

What happens: a rollback restores a version that already failed monitoring or is barred, or it
oscillates between two versions. Why: the previous version is not always a safe one, and a naive
previous-pair rule re-enters a failed state. Preventing rule: walk the activation log from the
active version to the first previous candidate whose latest activation has no unresolved
`rollback_required: true` and whose candidate digest is not barred; exit 2 when none qualifies; a
first-install entry has no previous version.

### The same rule is written in three places

What happens: the flow table, the record table and the mode gate each describe an activation
condition, and after one change two of them contradict each other. Why: several definition points
drift as soon as one is revised. Preventing rule: one owner per fact; the contract table of section
2, the record table of section 3.2 and the flow of section 4 are the sole definitions of their
facts, and the mode gate references the content guardrail rule without restating it.

### The model output becomes the approval

What happens: a nomination, a critique or a model-written summary is treated as passing, or a model
asserts a candidate is safe. Why: model text is untrusted, not repeatable and outside any measured
statistic. Preventing rule: a model may propose, critique, retrospect or write narrative text; a
nomination is at most a proposal; every verdict, threshold and state is computed by the
deterministic controller and can be recomputed by the independent verifier.

### The guardrail is treated as a second test of the primary effect

What happens: the guardrail reads the holdout p value or runs before the decision, or its outcome is
counted as a discovery and spends alpha. Why: it would be a second look at the same candidate, and
selecting on a later test breaks the error control the look ledger was built for. Preventing rule:
the guardrail runs only after a passing decision, evaluates only the four guards and integrity,
consumes no alpha, can only veto, and is recorded in audit lines separate from the look ledger.

### A missing item is treated as a pass, or as a wait with no end

What happens: a missing look line, provenance record or guardrail is ignored and the change
activates; or a monitoring window that never fills leaves the version in force with nobody told.
Why: failure paths are added last and easy to leave undefined. Preventing rule: missing evidence, a
missing look line, a digest mismatch or an unresolved guardrail is held, `invalid` or `blocked`,
never a pass; an incomplete monitoring window has a named end at `monitor_window_max_days`, where it
raises one warning and does not roll back.

### A holdout segment or look is shared to save time

What happens: two candidates evaluate on the same segment, or a look opens before the previous one
settles; the p values are no longer independent and `alpha_used` can change after the fact. Why:
parallelising the scarce step breaks the assumptions of online error-rate control. Preventing rule:
one exclusive segment per look in its scope, sealed before any data is read and never released or
reused; look opening and settlement are global and serial, and the next line waits for the committed
outcome of the previous index.
