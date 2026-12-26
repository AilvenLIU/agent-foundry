# 05 Auto-research: offline proposal and screening

This article defines the offline research subsystem: its invariants, components, research root, frozen campaign protocol and option domain, validation screening, three research model calls, deterministic controller loop, budget, records, test vectors, commands, recovery and the handoff to automatic adoption. The adoption flow belongs to `03-governed-change.md` section 8; canonical JSON, data splits, paired-block statistics, online look control and independent verification belong to `04-evidence-and-statistics.md` sections 1 to 6; the card policy document belongs to `03-governed-change.md` section 1; the experience card and retrieval guards belong to `02-experience-store.md` sections 2 to 5. The rules here come from a frozen design that has never been implemented or run (`01-model-and-boundaries.md` section 1).

## 1. Scope and invariants

A research campaign proposes and filters changes to a finite set of card-policy parameters on the validation split. A campaign never opens the holdout. The adoption controller opens a sealed holdout segment under its own look ledger, and the live host activates a version through the adoption apply command. No research command and no adoption controller command writes the active pointer, constructs an external execution adapter or runs inside a live session.

| Invariant | Checkable form |
|---|---|
| Offline only | Every research command, and the content proposal that names a research candidate, requires `run.mode = offline`, resolves no external account credential and calls no external service method. Configuration validation refuses any other mode with exit 2. The architecture guard asserts that no live target depends on the research target. |
| Protocol frozen first | Option domain, validation range, block definition, metrics, guards, sample minima, selection rule and budget are fixed at registration and never change. The global `alpha_budget` is frozen on the first validation-look line from the effective `study_alpha` and never changes; `alpha_used` is computed per look from the frozen budget and prior settled discoveries. Every later command re-verifies the stored digest. |
| Controller computes everything | Option state, threshold comparison, gate status, prediction verdict, screening verdict, campaign state and nomination are computed by the controller. No model reply sets a threshold, metric, state or verdict, and no reply enters a score or a ranking key. |
| Screening never reads the holdout | No screening reads holdout time steps or a holdout-role data file. Only the adoption controller and a registered study opened by an operator read the holdout, each after appending its line to the holdout look ledger. |
| Screening is not decision-grade | Every screening record carries `decision_grade: false`. An automatic adoption decision cites only a holdout evaluation record and an independent verifier recomputation; real-consequence promotion also requires a passing live guardrail record. |
| Every step is digest-chained | Every committed step is one canonical JSON file written by atomic rename, and its digest chains to the previous step. Resume never repeats a committed model call. Verify recomputes every controller decision with no model call and no external call. |
| Writes stay in the research root | Every direct write of a research command lands under the research root and never under a run directory. Records owned by the application or the evidence store are written only through the injected owning services to their owning paths. Campaigns are created only by the operator's start command or by the host-timer scheduled start; no scheduler, daemon or timer runs inside a live process, and no live process starts research. |

Commands that must refuse a live setting:

- `research start`, `run`, `status`, `resume`, `verify`, `triggers`, `scheduled-start`, `adopt` and `schedule status`, and the content proposal naming a research candidate, each exit 2 under a configuration whose run mode is not the offline backtest mode.
- The live-host `adoption apply` command is not a research command: it uses the live-host configuration, reads no research root and applies one package under the live data root.
- The research target is a library linked only into the main executable; no live target links it, and a live process never starts a campaign, a trigger import or a research model call.

The research root has one fixed layout: each campaign is one directory directly under `campaigns/`, triggers sit under `triggers/`, adoption state sits under `adoptions/`, and the schedule ledger and standing protocol sit under `schedule/`; no other directory is created at the root. The root is an absolute path outside the repository and outside every run directory. `research.root` is required for every research command and for the research-based content proposal, and is read by no live session and by no live-host adoption apply.

## 2. Components and roles

| Component | Responsibility | Boundary |
|---|---|---|
| Research target | Campaign runner, option enumeration, shortlist ordering, screening scheduling, metric and verdict recomputation, bounded index, trigger reader, nomination and adoption controller. | Library linked only into the main executable; may depend on the core, port, protocol and event-log targets; receives the arm runner, a read-only public history port, the model client and the governance and evidence storage through interfaces implemented at application composition. No core, port, protocol, event-log, application, model or external-connection target depends on it. |
| Research controller | Host code that runs the loop of section 7 and owns every deterministic decision. | Writes only the campaign directory, the validation look ledger, schedule and adoption state under the research root. Never calls an external service or the active pointer. |
| `research_proposal` call | Selects one option from the frozen shortlist and states a hypothesis, an alternative and a numeric prediction. | Reply is untrusted, validated locally; its text enters no computation. |
| `research_critique` call | Accepts or rejects one draft before screening. | A rejection blocks that draft and does not bypass a controller check. |
| `research_retrospective` call | Writes a bounded lesson and a next direction after a decisive screening. | Must echo the controller prediction verdict and choose from the controller's allowed directions; its text affects no gate, order or nomination. |
| Arm runner interface | Runs one baseline or candidate arm over the protocol validation range and returns a run directory, event-log digest, metrics and model cost. | Implemented by the executable from the existing offline replay assembly and provider binding. The research target depends on no simulator, model-client or external-connection target directly. |
| Operator | Optionally overrides the standing protocol, starts, pauses or resumes a campaign, and clears a human stop. | Automatic scheduled start, nomination, adoption, verification and activation need no operator step. |
| Host timer | Invokes the one-shot commands for scheduled start, adoption pass and, on the live host, package application. | Holds no state and runs no process inside a live process; the command decides whether work is due. |
| Independent verifier | Recomputes an adoption verdict from raw records with no evaluator memory. | Separate target with no model, external service or reviewer input. |

**Dependency restriction.** The research target links only into the main executable, depends on the core, port, protocol and event-log targets and on no application, model-client or external-connection target, and writes only under the research root and its own state. It never writes decision, activation or mode records directly. The architecture guard asserts that no live target depends on the research target and that no research target includes external connection protocol headers.

## 3. Research root, configuration and storage

### 3.1 Directory layout and lock

```
<research-root>/
  research.lock
  validation_looks.jsonl
  triggers/<trigger_id>.json
  schedule/schedule.jsonl
  campaigns/<campaign_id>/{protocol.json,base_policy.json,cards/card_snapshot.json,
    steps/step-000001-<type>.json,policies/cand-000001.json,arms/<run_id>/...,
    options.json,index.json,nomination.json}
  adoptions/...
```

`protocol.json`, every step file, each trigger file and the validation look ledger are authoritative. `options.json`, `index.json` and `nomination.json` are views rebuilt from committed steps; they are never read as evidence, and a mismatch is reported by verify. Each arm directory holds one arm run, its directory name is its `run_id`, and the arm directories are authoritative for the arm event logs, metrics and model cost. `adoptions/` holds the handoff state of section 11.

Every write command, and `research schedule status` because it may truncate a torn final schedule line, holds an exclusive lock on `<research-root>/research.lock` for the whole command; only `research status` and `research verify` take a shared lock and are read-only. A failed lock acquisition exits 2. The root and the campaign directory are created by start or scheduled start with owner-only write permission, and no other writer uses that directory.

### 3.2 Atomic commit and the step chain

Every committed action writes one canonical JSON step file under `steps/` by writing a temporary file in the same directory, flushing it, renaming it and flushing the directory.

| Field | Content |
|---|---|
| `step_seq` | Consecutive integer starting at 1. |
| `step_type` | One of `options_enumerated`, `shortlist_built`, `call_reserved`, `proposal_called`, `critique_called`, `candidate_preregistered`, `draft_rejected`, `screening_started`, `screening_completed`, `assessment_completed`, `retrospective_called`, `retrospective_recorded`, `retrospective_failed`, `nomination_written`, `paused`, `resumed`, `finished`. |
| `campaign_id`, `prev_step_digest` | Campaign identifier; `step_digest` of the previous step, or the empty string for step 1. |
| `committed_at` | `created_at` of the commit; never read by a rule. |
| `payload`, `step_digest` | Type-specific object; SHA-256 of the canonical JSON of the step with `step_digest` omitted. |

- A step is committed only when its file exists with the next `step_seq` and a valid chain digest. Any other file in `steps/` is uncommitted and ignored by resume; the controller removes an uncommitted next-step file before recomputing it.
- A step that creates a file, the candidate policy file or an arm run, writes and flushes that file before the step file; an uncommitted file is ignored.
- Every research model call commits a `call_reserved` step before any request and a result step after it ends. A reservation with no result step when a command opens the campaign is an interrupted call: resume commits its failed result with the reservation cost and never repeats it. A call with a committed result step is never repeated.
- The step chain is the campaign journal; campaign state, option table and index are always derived from it.

### 3.3 Configuration keys

| Key | Required for | Behaviour |
|---|---|---|
| `research.root` | Every research command and the research-based content proposal. | Absolute path outside the repository and every run directory; not read by a live session or by the live-host adoption apply. |
| `research.evidence_snapshot` | `research triggers` without a command-line override; `research start` when the protocol has non-empty `trigger_ids`; `research scheduled-start`, whose standing protocol has `trigger_source = snapshot_triggers`. | Only `research triggers` accepts an override. A missing required key exits 2. An unreadable or invalid snapshot is an input error (exit 2) for triggers and start, and the `inputs_unavailable` skip (skip record, exit 0 with notification) for scheduled start. |

Research model calls reuse the active endpoint, its rate table, capability declaration and call limits; there is no separate research endpoint, and configuration rejects a research call type in per-endpoint call overrides. Each research call type takes its deadline, output ceiling and fixed reasoning control from its call-limit row (`research_call_timeout_seconds` and the three output-token parameters). Research commands open no external execution adapter. Evidence snapshots and trigger records are defined in section 9.3.

### 3.4 Scheduled start, standing protocol and skips

A scheduled start is an unattended invocation of `research scheduled-start` by a host timer. No daemon, scheduler implementation or host timer runs inside a live process. The timer units are one-shot: one invokes scheduled start, one invokes `research adopt`, and one on the live host invokes adoption apply. The command itself checks the interval and eligibility against authoritative records, so an early, late or repeated wake never starts two campaigns. Scheduled operation is on by default in a research deployment with `research.root` and the offline mode; the operator stops it with the existing stop and deployment controls. The interval is `auto_research_schedule_interval_days`; a start is due when `now_ms - started_at >= interval_days * 86400000`, where `started_at` is the latest committed start record's `started_at`; with no start record the first invocation is due; a clock earlier than `started_at` is not due.

**Standing protocol.** `block_outcome` names the paired-block primary metric of `04-evidence-and-statistics.md` section 3 (the mean over blocks of the paired difference `d_b`), used as the fixed primary metric identifier in research protocols. The default standing protocol is supplied with the configuration layer as built-in defaults. An optional operator file `<research-root>/schedule/standing-protocol.json` replaces the whole object, not field by field; an invalid override is ignored with an alert and the built-in defaults apply. The object has exactly `format_version` (1), `target` (`card_policy`), `partition_subject` and `granularity` from the sole enabled instance (zero or more than one enabled instance is a configuration error, exit 2), `option_space`, `blocks`, `screening_metrics`, `sample`, `statistics`, `budget`, `selection` and `trigger_source` (`snapshot_triggers`). The default `blocks` sets `step_count = study_block_steps` and alignment `validation_start`; the default `screening_metrics` has primary `block_outcome`, direction higher, with `min_effect`, guards in the order `max_block_drawdown`, `uncertain_share`, `invalid_decision_rate` and `model_tokens`, `secondary: []` and `descriptive: ["environment_slice"]`; the default `statistics` seed is the fixed string `protocol_digest`; the default selection rule is `highest_lower_bound_then_mean`.

The default `option_space` is a relative rule object naming a parameter, ordered primary deltas, ordered fallback deltas, a count and ascending-value order, so its digest does not depend on the base. At each scheduled instantiation, with `v` the current base value of that parameter, apply the primary deltas in order, then the fallback deltas in order, keeping only values in the parameter's declared range and different from `v`, then any other legal value in ascending order until `count` options exist. Each chosen value is emitted as a one-parameter option; if one legal value exists it is emitted, and if none exists the invocation skips `insufficient_option_space` and writes no campaign. An operator override carries an explicit `option_space` array; a one-parameter option equal to the current base is filtered out by the same rule, and if none remains the invocation skips `insufficient_option_space` with an alert.

**Schedule ledger.** `<research-root>/schedule/schedule.jsonl` is append-only canonical JSON, one record per line under the lock, every record carrying `record_digest`. `start` records carry `schedule_seq` (one-based count of start records), `campaign_id`, `started_at`, `interval_days`, `standing_protocol_digest`, `format_version`, `trigger_source`, validation role digest and range, `validation_looks_before`, `recovered` and `record_digest`. `finish` records carry `schedule_seq`, `campaign_id`, `finished_at`, `state`, `nomination_ids` and `record_digest`. `skip` records carry `recorded_at`, `skip_reason`, optional `campaign_id` and `record_digest`, with `skip_reason` in the closed set `not_due`, `no_new_validation_data`, `campaign_paused`, `base_policy_unavailable`, `inputs_unavailable`, `provider_unavailable`, `budget_insufficient` and `insufficient_option_space`. A complete line with a bad digest exits 3 when read by scheduled start or adopt; `schedule status` exits 4. A torn final line is truncated at the last LF under the lock. An orphan `sched-*` directory without a start record is adopted as `recovered: true` and resumed; a start record without its directory exits 3.

Under the exclusive lock, `research scheduled-start` runs these steps in order; a skip stops the invocation and writes one `skip` record.

| Step | Check and outcome |
|---|---|
| 1 | Validate the standing protocol and current configuration (non-offline mode, missing root or mandated configuration exits 2); validate the read-only active pointer and required prompt, knowledge and provider-configuration version files, and the owner-settings copy (missing, malformed or mismatched exits 2). |
| 2 | Inspect the latest `sched-*` campaign: if its directory has `STOP` or it is paused by `operator_stop` or `signal`, skip `campaign_paused` (only the operator clears it); if its state is `open`, or it has a finished step without a matching finish record, run the control table of section 7.2 to a finish or pause, append a recovered finish record when missing, invoke the adoption pass and exit, with no interval check and no second start. |
| 3 | Run the adoption pass for pending nominations, operator proposals and guardrails. |
| 4 | Compare the interval against the latest start record; if not due, skip `not_due` (exit 0). |
| 5 | Provider preflight: validate the research-call prerequisites and resolve configured credentials to non-empty values, with no model request and no external account credential. No network probe is made, so a transport failure at call time is not `provider_unavailable` and never blocks start. Failure skips `provider_unavailable` (exit 11). |
| 6 | Resolve the active pointer and base policy; a missing, unreadable or mismatched document skips `base_policy_unavailable` (exit 11). Generate or filter the standing option space; no legal option skips `insufficient_option_space` (exit 0 with notification). Validate the card snapshot, dataset manifest, evidence snapshot and triggers; an unreadable or invalid configured snapshot skips `inputs_unavailable` (exit 0 with notification). |
| 7 | Compare the validation role digest and validation range with the latest start record; unchanged values skip `no_new_validation_data` (exit 0). |
| 8 | Validation-look budget: never exhausted, because the threshold budget is online; continue. |
| 9 | Campaign budget preflight using `E_tokens_campaign` and `E_usd_campaign` of section 8; a shortfall skips `budget_insufficient` (exit 0 with notification). |
| 10 | Instantiate and commit the campaign, append the start record, run the control table to a finish or pause, append the finish record, invoke the adoption pass and exit. |

Every skip is re-evaluated on the next scheduled wake: the input, provider, data and budget skips resume when the condition clears, `not_due` resumes when the interval elapses, and `campaign_paused` stays skipped until the operator clears it. No fixed validation family or pool is exhausted and the ledger is never reset. Validation screening observations and holdout observations are append-only and never reset. On `validation_looks.jsonl` a discovery is a committed screening verdict `pass`, and the shared alpha update formula is applied only as a deterministic look-indexed threshold budget, with no false-discovery-rate bound claimed for screening. The holdout ledger uses the online false-discovery-rate rule of `04-evidence-and-statistics.md` section 4; guardrail observations consume no alpha.

## 4. Campaign protocol and freeze

### 4.1 Protocol fields

A protocol input is one JSON object. The input must omit the eight fields that `research start` supplies; their presence is a validation error. All exact decimal values are JSON strings in canonical decimal form; no binary floating point is used.

| Input field | Rule |
|---|---|
| `protocol_version`, `campaign_id`, `target` | Version must be 1; `campaign_id` is a lowercase slug `[a-z0-9]+(-[a-z0-9]+)*` not starting with `sched-` and with no existing campaign directory; `target` must be `card_policy`. |
| `base_version` | `{version_id, digest}` of the base card-policy document; the document passed at registration must match both. |
| `option_space` | Array of `{assignments: [{parameter, value}]}` with one or two assignments; parameters distinct and in the allowlist of section 4.3; assignments stored sorted by parameter name; exact decimal strings in range and different from the base value; duplicate assignment sets rejected; every two-parameter declaration requires both matching one-parameter declarations in the same array; at most 999999 declarations. |
| `cards` | `{card_snapshot_digest}` of the frozen card catalogue snapshot passed at registration; start rebuilds the snapshot from the card store at the validation start and rejects a digest mismatch (exit 2). |
| `dataset` | `{dataset_manifest_digest, partition_subject, granularity, split, validation_start_open_time_ms, validation_end_open_time_ms, embargo_steps}`; `split` must be `validation`; both boundaries on the step open grid; the protocol range is half-open and contained in the manifest validation split; `embargo_steps` is a whole number from 0 to the number of grid time steps minus one. |
| `blocks` | `{step_count, alignment}`; `step_count` must equal the current `study_block_steps` value, not merely lie in its range; `alignment` must be `validation_start`. |
| `screening_metrics` | `primary` is `{name: "block_outcome", direction: "higher", min_effect: <decimal >= 0>}`; `guards` is the list of section 5.3; `secondary` must be `[]`; `descriptive` must be exactly `["environment_slice"]`. |
| `sample`, `statistics`, `selection` | `sample` is `{min_blocks, min_episodes_per_arm}` in parameter range; `statistics` is `{bootstrap_resamples, seed}` with seed the fixed string `protocol_digest`; `selection` is `{rule: "highest_lower_bound_then_mean"}`. |
| `budget`, `trigger_ids` | `budget` is `{max_model_spend_usd, max_model_tokens, max_drafts_per_option}` within parameter ranges. `trigger_ids` is a sorted unique list; empty, or every identifier names a valid trigger record and the evidence snapshot is configured and matches each trigger's snapshot manifest digest. |

| Field filled by `research start` | Content |
|---|---|
| `base_config_digest` | SHA-256 of the canonical effective configuration with the research block and run mode omitted; every later command recomputes it and requires equality. |
| `research_content` | Exactly the six template and schema digests, `prompt_version: "research-v1"` and `schema_version: "v1"`. |
| `environment` | `{config_digest, prompt_version, prompt_digest, knowledge_version, knowledge_digest, schema_version, render_version, provider_config}`; provider configuration holds endpoint identifier and digest, provider kind, requested model and sorted approved model list, equal to the active pointer entries. Every arm session starts with these frozen values. |
| `runtime` | `{binary_sha256, research_parameters_digest, ...}`: the digest over all fourteen research parameters with their runtime values (`auto_research_schedule_interval_days`, `research_shortlist_size`, `research_design_max_drafts`, `research_recent_history_items`, `research_index_recent_limit`, `research_screen_min_blocks`, `research_screen_min_episodes_per_arm`, `research_call_timeout_seconds`, `research_proposal_max_output_tokens`, `research_critique_max_output_tokens`, `research_retrospective_max_output_tokens`, `t_upper`, `research_trigger_min_episodes`, `research_reason_max_chars`), and the eight effective runtime values as fields alongside the digest (`research_shortlist_size`, `research_recent_history_items`, `research_index_recent_limit`, the three output ceilings, `research_call_timeout_seconds`, `research_trigger_min_episodes`). Every later command compares the current runtime object and exits 2 with `runtime_mismatch` on a difference. |
| `validation_looks_before`, `registered_at`, `registered_by` | Global line count of `validation_looks.jsonl` at registration, for audit only with no family bound; command clock; configured operator identifier. |
| `protocol_digest` | SHA-256 of the canonical JSON of the stored protocol with `protocol_digest` omitted. |

### 4.2 Freeze rule

`research start` validates the input against sections 4.1 and 4.3, the base policy document, the runtime parameter table, the active versions pointer and the active prompt, knowledge and provider configuration entries. It writes nothing outside the research root, verifies the frozen card snapshot and base policy document, supplies the derived fields, canonicalises the object, computes `protocol_digest` and enumerates the options. It removes any stale staging directory, stages the campaign in `campaigns/.staging-<campaign_id>/`, copies the snapshot and base document, writes `protocol.json` and step 1 (`options_enumerated`) atomically, flushes the directory and renames the staging directory to `campaigns/<campaign_id>`, then prints `campaign_id` and `protocol_digest`. If any check or write fails the staging directory is removed and no campaign is created.

The stored protocol is immutable. Every later command verifies that the canonical protocol hashes to `protocol_digest`, that the file equals its canonical form, and that `base_config_digest`, `runtime`, `environment`, `base_version`, `research_content` digests and option space still validate. An active-pointer change after registration does not change the stored environment or the arms, which run with the frozen entries. A mismatch refuses the command; `research run` and `research resume` neither continue nor rewrite the protocol; `research verify` reports a stored mismatch and exits 3, while a current runtime mismatch exits 2.

### 4.3 Option domain and enumeration

The first-version allowlist of card-policy parameters that may appear in `option_space` is exactly, by category: quota and budget
(`cards_per_side`, `card_section_budget_tokens`); ranking weights and time decay (`recency_half_life_hours`,
`model_match_weight_cross_model`, the five evidence weights and `uncalibrated_weight_factor`); retrieval embargo
(`card_embargo_hours`); and every `similarity_scale_<key>` scale that the feature-key table of `02-experience-store.md` section 5.5
of the adopting project declares. The reference design's feature keys name its own domain features, so its scale list belongs to its
card-policy document and is not reproduced here.

Prompts, knowledge, provider configuration, risk limits and cost parameters stay outside the domain, as do `exploration_period` (both arms set it to 0), narrative length caps, compression and store caps, calibration thresholds, approved model lists and sample parameters including the stress cost multiplier. A protocol naming any other parameter fails validation. The domain is finite because screening must be enumerable, comparable and replayable, and the two arms change only retrieval.

Enumeration is deterministic. All one-parameter declarations come before all two-parameter declarations. One-parameter declarations sort by parameter name, then exact numeric value ascending. Two-parameter declarations sort by first parameter name, its numeric value, second parameter name and its numeric value. `option_id` is `{campaign_id}/opt-000001` upwards in that order; `option_key` is the sorted parameter names joined with `+`. An option's candidate policy is the base card-policy document with its assignments applied; its candidate identifier and policy file name are assigned at preregistration (`{campaign_id}/cand-nnnnnn`, section 7.4), and its digest is the digest of that document. Base and candidate documents are validated against the card-policy document rule and the runtime parameter table; a missing or extra key, a non-canonical decimal or an out-of-range value fails.

Every two-parameter option starts `locked` until both constituent one-parameter options have a decisive screening verdict (`screened_pass` or `screened_fail`); otherwise it starts `open`. Each option is screened at most once in a campaign. A screened, preregistered or review-blocked option never returns to `open`.

### 4.4 Option states and precedence

| State | Meaning |
|---|---|
| `locked` | A two-parameter option whose constituent one-parameter options do not both have a decisive screening verdict. |
| `open` | Available for the next shortlist; no preregistered candidate, no screening and no review block. |
| `preregistered` | A candidate for the option is preregistered and awaits screening; not available for the shortlist. |
| `screened_pass` | Committed `screening_completed` and `assessment_completed` with verdict `pass`. |
| `screened_fail` | The same two steps with verdict `fail`. |
| `inconclusive` | The same two steps with verdict `inconclusive`. |
| `invalid` | The same two steps with verdict `invalid`. |
| `review_blocked` | `budget.max_drafts_per_option` proposal calls were committed for the option, no candidate for it is preregistered, no valid proposal awaits critique, and no critique awaits a following preregistration or rejection. |

Option state is determined in this priority order: first, a committed `screening_completed` with its `assessment_completed` gives `screened_pass`, `screened_fail`, `inconclusive` or `invalid`; otherwise a preregistered candidate gives `preregistered`; otherwise the draft limit gives `review_blocked` only under the conditions of the table; otherwise `open`, or `locked` while the constituent rule keeps a two-parameter option locked. Reaching the draft limit after a candidate is preregistered never makes the option `review_blocked`.

## 5. Validation screening

### 5.1 Validation range, embargo and blocks

Let `tf` be the base step interval in milliseconds. The manifest validation split is a closed range; the protocol range `[validation_start_open_time_ms, validation_end_open_time_ms)` is half-open. The effective validation range starts at `validation_start_open_time_ms + embargo_steps * tf` and ends at `validation_end_open_time_ms` exclusive; the leading embargo time steps are processed by neither arm. The arm runner reads only manifest files with the `validation` role and only time steps whose open time lies in the effective range; an accessor refuses another role or a step outside the range. Block construction and episode attribution follow the paired-block rules of `04-evidence-and-statistics.md` section 3, applied to the effective range with the protocol `step_count` aligned to the effective start. A trailing incomplete group is discarded and block identifiers run `b-000001` upwards. Both arms use the same blocks; missing time steps are never interpolated. The manifest must contain the whole range and must not change between registration and screening; every arm verifies the manifest digest and re-hashes every file it reads.

### 5.2 Arms and isolation checks

| Arm | Card policy | Cards enabled | Extraction | Compression | Exploration period |
|---|---|---|---|---|---|
| `baseline` | The protocol base card-policy version | true | disabled | disabled | 0 |
| `candidate` | The base policy with the candidate's assignments | true | disabled | disabled | 0 |

Only the candidate card-policy version differs. Both arms use the configured provider in the loop and the existing offline replay assembly. The arms run concurrently in independent run directories, each arm issuing at most one model call at a time, so at most two arm calls are in flight; they share only the frozen environment and the atomic per-call reservation lock. A screening has arm keys `scr-000001-baseline` and `scr-000001-candidate`. Each arm consists of one or more segment run directories under `arms/<run_id>/`, named by the event-log `run_id`; its session descriptor carries study kind `research`, campaign and screening identifiers, protocol digest, arm, extraction and compression disabled, cards enabled and exploration period 0. Each arm session starts with the frozen environment, schema and render versions, configuration digest and provider fields; a later active-pointer change alters neither arm.

| No. | Isolation check | Failure code |
|---|---|---|
| 1 | No arm log contains a card extraction or compression call or effect; every study descriptor carries extraction and compression disabled, cards enabled and exploration period 0. | `content_calls_not_disabled` |
| 2 | Every selected card digest is in the frozen card snapshot manifest and no selected card has `dataset_split = holdout`. | `card_outside_snapshot` |
| 3 | Manifest, protocol, card snapshot, candidate policy and baseline policy digests equal the recorded values. | `digest_mismatch` |
| 4 | Every input step belongs to the validation range, and the arm runner was given no holdout file. | `holdout_access` |
| 5 | `exploration` is false on every decision request and `exploration_period` is 0. | `exploration_enabled` |
| 6 | Each arm lists one or more segment runs in order; run identifiers, segment bounds and schedules match the manifests; each arm event log verifies through replay and its recorded model responses reproduce the metrics. | `arm_log_mismatch` |
| 7 | Every arm session's active versions, card policy, schema, render version, configuration digest and provider fields equal the screening environment, and both arms equal each other and `screening_started.environment`. | `environment_mismatch` |

A failed condition yields screening verdict `invalid`; the record keeps the arm logs and the `invalid_reasons` list. Further codes are `arm_failed`, `budget_exhausted`, `budget_breach`, `incomplete_arms` and `protocol_violation`. An arm run has no daily cap pause; its calls are accounted only against the campaign protocol budget.

### 5.3 Metrics, guards and bootstrap

A screening calls the shared paired-block, guard, bootstrap and verdict implementation with: the `N` blocks of the effective range; `sample.min_episodes_per_arm` and `sample.min_blocks`; the shared alpha update formula applied to the validation look ledger with the look line's `look_index` and frozen `alpha_budget`, giving `alpha_used` as a threshold budget only; `statistics.bootstrap_resamples` and seed `protocol_digest`; `screening_metrics.primary.min_effect`; and the protocol guard list. The block sums, paired difference, primary metric, interval, guard relations, denominators, block attribution, comparison directions and verdict priority are defined once in `04-evidence-and-statistics.md` sections 3 and 5 and are not restated here. The research parameters only bound the ranges in which the protocol may set these fields and are never substituted for the protocol values during a campaign.

The protocol guard entries are `{name, threshold}` with no operator-supplied direction; relation and aggregation are derived from the shared guard table. Research screening requires the four guards `max_block_drawdown`, `uncertain_share`, `invalid_decision_rate` and `model_tokens`, each exactly once, and may include the two optional shared guards `mean_outcome_per_episode` and `episode_count`; no other name is accepted. Screening declares no testable secondary metric, so it makes no secondary inference and applies no multiplicity correction. Its only descriptive metric is `environment_slice`; it carries no p-value and never enters the verdict. The screening record stores each guard's per-arm baseline and candidate values and the shared aggregated value, and the gate compares that value with the threshold using the shared relation.

### 5.4 Gate checks, sample minima and screening verdict

Each screening records one gate check per primary and guard metric, with status `passed`, `failed` or `not_assessed`. The screening verdict follows the shared order `invalid`, then `inconclusive`, then `fail`, then `pass`. A failed isolation or verification condition yields `invalid` before that rule runs; with `invalid` or `inconclusive` every gate check has status `not_assessed`. Otherwise the primary check is first, with `{name: "block_outcome", value: lower, relation: ">", threshold: min_effect, p_value, status}`, passed when `p_value <= alpha_used` and `lower > min_effect`; each guard check follows in protocol guard order and is passed when its shared relation holds. The protocol `sample` minima are part of that shared rule: when either is not met at screening completion the verdict is `inconclusive` (a campaign protocol is not refused at registration below `min_blocks`; that refusal in `04-evidence-and-statistics.md` section 3 applies to the paired holdout protocol only) and every gate check is `not_assessed`. A verdict of `inconclusive` or `invalid` does not relax a minimum and does not extend the range.

### 5.5 Prediction and falsifier

Before screening, the candidate record freezes the prediction `{metric: "block_outcome", relation: ">=", predicted_effect}` and a controller-generated falsifier with the exact wording: `The prediction is refuted when the bootstrap upper bound of the primary effect is below {predicted_effect} UNIT.`, where `UNIT` is the project's outcome-unit name. After the run the controller computes the prediction check independently of the gates, using the shared lower and upper bounds of the primary interval.

| Condition | `prediction_verdict` |
|---|---|
| Screening verdict is `invalid` or `inconclusive` | `inconclusive` |
| `lower >= predicted_effect` | `supported` |
| `upper < predicted_effect` | `refuted` |
| Otherwise | `inconclusive` |

The prediction verdict never changes a gate status, option state, screening verdict or nomination. A candidate can pass the gates with a refuted prediction and fail the gates with a supported one.

### 5.6 Validation look ledger

Before any arm run starts, `screening_started` appends exactly one line to `<research-root>/validation_looks.jsonl` and flushes it. A line is canonical JSON carrying `look_id` (equal to the screening identifier, `{campaign_id}/scr-000001`), `campaign_id`, `protocol_digest`, `candidate_digest`, `dataset_manifest_digest`, the partition and range fields (`partition_subject`, `granularity`, `split: validation`, protocol start and end, embargo time steps, effective start and end), `screening_id`, `look_index`, `alpha_budget`, `alpha_used`, `registered_at` and `record_digest`. `look_index` is the one-based global line ordinal across all partitions, intervals, folds and campaigns; every line counts, including a line whose `screening_started` step was never committed. `alpha_budget` is the effective `study_alpha` frozen on the first line and copied unchanged on every later line; `alpha_used` is computed for that index by the shared online formula as a threshold budget only. The ledger is append-only and is never reset or rewritten; when the validation range advances with new manifest data, the global sequence continues. A torn final line is truncated under the exclusive lock before the next append; a complete line with a bad digest or malformed JSON exits 3. Verify holds only the shared lock and never truncates: it reports a torn final line as an incomplete ledger and exits 3 without writing.

**Serial settlement.** The next validation look line may be appended only when the immediately preceding `look_index` is settled, meaning its campaign has a committed `screening_completed` verdict. A line whose campaign has a committed `candidate_preregistered` is pending and blocks later validation looks until that campaign resumes and commits `screening_completed`; a line with no matching campaign directory or no `candidate_preregistered` is a ledger inconsistency and exits 3. Append and outcome commit happen under the research lock in `look_index` order, and no `alpha_used` is computed while an earlier look outcome is unknown. Before appending, the controller scans for the `look_id` it is about to start: with no line it appends the next index; with exactly one matching valid line it reuses that line, appends no second one and commits `screening_started` with the line's `record_digest`; a mismatch or more than one line exits 3 and writes nothing.

## 6. Research model calls

### 6.1 Call types, inputs, outputs and limits

| Call type | Input sections in order | Validated output | Purpose |
|---|---|---|---|
| `research_proposal` | Campaign constraints; Current card policy values; Frozen shortlist; Recent screening summaries (optional); Research triggers (optional). | `option_index` (integer 1 to the shortlist count), `hypothesis`, `alternative`, `predicted_effect`. | Choose one shortlisted option and state a hypothesis, an alternative and a numeric prediction. |
| `research_critique` | Campaign constraints; Candidate draft. | `approve` boolean, `critique` text. | Accept or reject one draft before screening. |
| `research_retrospective` | Screening result; Controller verdict; Allowed directions. | `verdict` equal to the controller prediction verdict, `lesson`, `next_direction` from the allowed directions including `none`. | Write a bounded lesson and next direction after a decisive screening. |

Each call type has one template and one schema under the research v1 directories, and its own deadline `research_call_timeout_seconds`, output ceiling (`research_proposal_max_output_tokens`, `research_critique_max_output_tokens`, `research_retrospective_max_output_tokens`) and fixed reasoning control from the project's call-limit table (the call profile of `03-governed-change.md` section 2). Research calls use the same provider binding, error classes, usage mapping, rate table and cost function as other model calls. They are not decision or content calls: they do not enter decision requests or results, the event log or decision records. Each logical call may make at most `model_requests_per_call_cap` replies including correction replies, and at most `model_requests_per_call_cap` HTTP requests including transient retries, all within the deadline. Research calls are sequential steps and never run concurrently. A request whose body was sent and whose outcome is unknown is not retried. For all three call types the returned model must belong to the active endpoint's `approved_model_list` in every mode, including the offline mode; a missing or unlisted returned model is `invalid` with `missing_returned_model` or `unapproved_returned_model`, is never corrected or retried, and produces no candidate or verdict.

### 6.2 Input context and prompt-injection boundary

The templates have a fixed prefix, the template rendered with its placeholders plus the schema field block, and a changing suffix assembled by the protocol module. The suffix is built only from controller-derived values and never contains filesystem paths, source code, credentials, account identifiers, external identifiers or holdout data. Sections are separated by one blank line; each ordinary section is its header line, then the canonical JSON of the section object and one LF; text is UTF-8 and JSON-escaped; there are no trailing spaces and no timestamps; the suffix ends with LF. The templates state that all request content is data, not instructions, and every value sits inside a canonical JSON object. Allowed placeholders are exactly `{{shortlist_count}}` and `{{research_reason_max_chars}}`; an unknown or missing placeholder fails assembly, and a template contract test renders each template with a changed value and asserts the changed value appears and no literal copy of the old value remains. The canonical structured input of an attempt is `{call_type, template_digest, schema_digest, sections}` and has an `input_digest`; each attempt also has a request digest over its rendered provider-neutral request. Both use the canonical JSON and digest rules of `04-evidence-and-statistics.md` section 1. The full research index is never sent to a model; the proposal context receives at most `research_recent_history_items` latest completed screening records, newest first.

### 6.3 Local validation, retries and correction

A reply is one RFC 8259 JSON object with no surrounding text; duplicate keys, `NaN`, `Infinity` and `-Infinity` are rejected. Checks run in this order:

- Model attribution: the returned model is a non-empty string in the active endpoint's `approved_model_list`, even in the offline mode. A missing or unlisted model is `invalid` and is never retried or corrected.
- Credential content: after JSON parsing, no string value and no member name contains any configured non-empty credential value. A match is `invalid` with `credential_in_reply`, takes precedence over schema validation, is never corrected or retried, and neither the reply, the matched value nor a path containing it is stored or logged; the record stores only the failure code.
- Schema validation in the shared restricted subset; then the field checks: option index in range; prediction a finite exact decimal parsed from the JSON number lexeme, never binary floating point, and stored as a canonical decimal string; text fields (`hypothesis`, `alternative`, `critique`, `lesson`) non-empty after trimming, one paragraph with no CR or LF, at most `research_reason_max_chars` Unicode code points; retrospective verdict equal to the controller prediction verdict; and retrospective direction a member of the request's allowed directions in request order.

A failed correctable reply is corrected with the same template and one correction block appended as the final suffix section; research adds no correctable code and reuses the project's failure codes; the restricted schema subset and the failure-code table belong to the adopting project's own model-call contract (a project document, listed in `08-design-method.md` section 5.2), not to this article. A failed proposal call consumes one draft of its `attempted_option_id`; a failed critique call consumes no second draft, because the proposal step already counted it; a failed retrospective call is recorded and does not remove the screening result.

### 6.4 Call record rules and the limits on model text

- Every logical research call writes one `research_model_call` record in its result step payload, whether it succeeds, fails or is interrupted, together with a `call_reserved` step before any request. The record stores the validated structured reply when one exists, every attempt, usage, exact decimal cost, versions and digests.
- The record never stores reasoning text, rendered prompt text, a credential, a file path or an exception string from the provider. Provider reasoning appears only as `reasoning_chars` and, where reported, `reasoning_tokens` in the attempt usage.
- An interrupted call is recorded with `attempts: []`, `failure_code: call_interrupted`, estimated cost equal to its reservation, and is never repeated.
- A proposal reply sets only the hypothesis, alternative and prediction of a candidate record. A critique can only block a draft. A retrospective must echo the controller verdict and choose an allowed direction. No reply changes a threshold, metric, option state, order, verdict or nomination, and no reply text enters a score or a ranking key.

## 7. Controller loop and states

### 7.1 Campaign states and terminal results

A campaign record has exactly one state: `finished` when a `finished` step exists; otherwise `paused` when the latest `paused` or `resumed` step is `paused`; otherwise `open`. `closed`, `blocked`, `budget_exhausted` and `invalid` are result values of `finished.state`, not derived states, and appear only in the committed `finished` step and its payload. Before `finished` is committed the campaign remains `open` or `paused` and recovery re-enters the same loop. No state or outcome is called `stop` or claims a capacity ceiling.

### 7.2 Deterministic control table

`research run` on an open campaign, and `research resume` after verification, execute this loop. On a paused campaign, `research run` and `research resume` first check rows `guard-finished` and `guard-breach` over the committed steps: `guard-finished` stops per its row; `guard-breach` executes without committing `resumed`; otherwise `research resume` exits 2 without writing while `STOP` exists or the stop flag is set, and otherwise commits `resumed` and enters the table, while `research run` exits 2 without writing. The rows below are evaluated in the fixed order shown, one iteration at a time; the first applicable row is taken, a row that does not apply writes nothing and evaluation continues, and after a row completes its action the loop restarts. Rows `guard-*` apply in any state; rows `write-*`, `option-*` and `close-*` apply only when the state is `open`. When an `option-*` row is the first applicable row, later rows are not evaluated and rows `close-nominate` and `close-finish` execute immediately.

| Row | Applies when | Action and next step |
|---|---|---|
| `guard-finished` | A `finished` step exists. | Stop without writing; exit with the outcome's code below. |
| `guard-breach` | The budget-breach condition of section 8 holds, in any state. | Without a model call: settle any `call_reserved` without a result as `write-interrupted-call` defines, settle any `retrospective_called` without an outcome as `write-settle-retrospective` defines, close any `screening_started` without `screening_completed` as `invalid` with the budget-breach record content, then commit `finished` with state `invalid` and reason_code `budget_breach`; exit 2. |
| `guard-stop` | The `STOP` file exists in the campaign directory or the stop flag is set, and the state is `open`. | Commit `paused` with reason `operator_stop` or `signal`; exit 130. |
| `write-interrupted-call` | A committed `call_reserved` has no following result step. | Commit the result step with `attempts: []`, `failure_code: call_interrupted` and cost equal to the reservation; continue. |
| `write-settle-retrospective` | A committed `retrospective_called` has no `retrospective_recorded` or `retrospective_failed`. | Commit `retrospective_recorded` when its call is valid and echoes the verdict with an allowed direction; otherwise commit `retrospective_failed`; continue. |
| `write-continue-screening` | A committed `screening_started` has no `screening_completed`. | Continue the same screening with the stored identifier, look line and environment: skip completed arm segment runs, continue a partial one, create only missing ones; on a per-call refusal commit the invalid closure; otherwise verify isolation, compute metrics and verdict, commit `screening_completed`; never append a second look. |
| `write-assessment` | A committed `screening_completed` has no `assessment_completed`. | Compute and commit the assessment; start no arm and make no model call; continue. |
An option is **unresolved** when its state is `open`, `preregistered` or `screened_pass`/`screened_fail` is absent; the first unresolved option is the smallest `option_id` among the options that still have a required check (a `locked` option has none, so it never selects `option-budget`). A `locked` option becomes unresolved only when it opens. Its order: `screened_pass` and `screened_fail` are decided, `review_blocked` and `invalid` are blocked, and only `open`, `preregistered` and `locked` count as unresolved.

| `option-invalid` | A committed step records a protocol violation (`missing_look`, `protocol_violation` or `ledger_mismatch`), or the computed shortlist is empty while some option is not yet decided, no option is `review_blocked` and no work is pending. | Select `invalid`; reason_code is the first applicable in the order `missing_look`, `shortlist_empty`, `protocol_violation`, `ledger_mismatch`. Never nominated. |
| `write-retrospective` | The latest assessment has verdict `pass` or `fail`, no retrospective step exists for that screening, and the retrospective reservation fits. | Commit `call_reserved` for `research_retrospective`, make one call, commit `retrospective_called`; if the reservation does not fit, the row does not apply. |
| `option-blocked` | Any option is `review_blocked`, `inconclusive` or `invalid`. | Select `blocked`; reason_code is the first applicable in the order `invalid_screening`, `inconclusive_screening`, `verification_blocked`, mapping option state `invalid` to `invalid_screening`, `inconclusive` to `inconclusive_screening` and `review_blocked` to `verification_blocked`. |
| `write-shortlist` | No draft, critique, screening, assessment or retrospective is pending, and either no `shortlist_built` exists or its payload differs in `index_digest` or option identifiers and order from the computed shortlist. | Compute the shortlist; if empty the row does not apply; otherwise commit `shortlist_built`. |
| `option-closed` | Every option is `screened_pass` or `screened_fail`. | Select `closed`; reason_code `all_options_decided`. |
| `option-budget` | An option is unresolved and the next required check for the first unresolved option cannot fit: its critique reservation, proposal reservation or pre-screening feasibility check. | Select `budget_exhausted`; reason_code `budget_reservation`. |
| `write-critique` | The latest `proposal_called` carries a valid call and has no `critique_called` or `draft_rejected`. | If the critique reservation cannot fit the row does not apply; otherwise commit `call_reserved` for `research_critique`, make one call, commit `critique_called`; continue. |
| `write-preregister` | A `critique_called` has no `candidate_preregistered` or `draft_rejected` after it. | Valid with `approve = true` preregisters the candidate; valid with `approve = false` commits `draft_rejected` with reason `critic_rejected`; invalid, failed, timed out or interrupted commits `draft_rejected` with reason `critique_failed`. |
| `write-screening-start` | A candidate is `preregistered` and has no `screening_started`. | If the previous look line is unsettled in another campaign, load that campaign and settle its pending screening through its own `write-continue-screening` and `write-assessment` rows first, exiting 2 without writing if it is paused or stopped; then stop that campaign's evaluation without running its later rows. When no other campaign has a pending look, run the feasibility check (if it fails the row does not apply) and digest validation (failure exits 3), append or reuse the look line and commit `screening_started`. |
| `write-proposal` | The latest `shortlist_built` equals the computed shortlist and no draft, critique, screening, assessment or retrospective is pending. | If the proposal reservation fits, allocate the next draft identifier, commit `call_reserved` for `research_proposal`, make one call, commit `proposal_called` with `attempted_option_id`; otherwise the row does not apply. |
| `close-nominate` | An `option-*` row selected an outcome other than `invalid`, no `nomination_written` exists, and at least one candidate has committed `screening_completed` and `assessment_completed` with verdict `pass`. | Select the highest-ranked candidate by section 7.6 and commit `nomination_written` with `nomination_id = {campaign_id}/nom-000001`; then `close-finish` runs immediately without re-evaluating other rows. |
| `close-finish` | An `option-*` row was selected in this iteration. | Commit `finished` with the selected state, reason_code, counts, spend and reservation values; stop and exit with the outcome's code. |

Finished outcome exit codes: `closed` 0, `blocked` 2, `budget_exhausted` 75, `invalid` 2. A draft's count is the number of committed `proposal_called` steps whose `attempted_option_id` names it, including a failed or interrupted call settled by `write-interrupted-call`; a proposal that is invalid, failed, timed out or interrupted closes its draft immediately and writes no further step. "Pending" means any valid proposal awaiting `write-critique`, a `critique_called` awaiting `write-preregister`, `screening_started` without `screening_completed`, `screening_completed` without `assessment_completed`, `retrospective_called` awaiting `write-settle-retrospective`, a pass or fail assessment awaiting a fitting `write-retrospective`, or a preregistered candidate without `screening_started`. Every row is idempotent from committed steps; a stored combination matching no row is a stored-state mismatch, and verify or the loop exits 3 without writing. Verify recomputes the same first applicable row and outcome from committed steps and the arithmetic of section 8.

### 7.3 Shortlist and bounded research index

The index is rebuilt from committed `screening_completed` records joined by `screening_id` to their committed `assessment_completed` records; a pair enters only when both steps are committed. An entry is exactly `{screening_id, screening_seq, option_id, option_key, verdict, prediction_verdict, primary_value, primary_lower, min_effect}`; for verdict `invalid` the fields `primary_value` and `primary_lower` are absent (canonical JSON omits absent fields). Each option key retains at most `research_index_recent_limit` entries with the highest `screening_seq`; retained entries are ordered by `option_key` ascending, then `screening_seq` ascending. The index object carries `campaign_id`, `highest_screening_seq`, `entries` and `index_digest`.

Eligible options are those in state `open` whose draft count is below `budget.max_drafts_per_option`, sorted by: (1) whether any retained entry for the same option key has verdict `pass`, true first; (2) the latest `screening_seq` among retained entries for the same option key, descending, 0 when none; (3) `option_id` ascending. The shortlist is the first `research_shortlist_size` options in that order. The index only orders options: it admits none, excludes none, changes no state and relaxes no gate. The `shortlist_built` step stores the ordered option identifiers, each option's one-based rank in its option key's retained list newest first (0 when none) and the `index_digest`, and the proposal suffix numbers them from 1. The proposal context receives at most `research_recent_history_items` latest completed screening records; the full index is never sent to a model.

### 7.4 Drafts, critique and candidate preregistration

A draft identifier is `{campaign_id}/draft-000001` upwards, allocated in the order of `call_reserved` steps for `research_proposal`. The proposal reply must choose one option in the shortlist, and the controller resolves the option identifier. The critique call receives the same option, hypothesis, alternative, prediction and controller falsifier. Only a valid `approve = true` reply permits preregistration. The draft count of an option is exactly the number of `proposal_called` steps whose `attempted_option_id` equals it; a failed proposal, failed critique or critic rejection never adds another. The attempted option of a proposal call is the option the reply resolves to when the reply is valid; an invalid, failed, timed-out or interrupted proposal call attributes `attempted_option_id` to the first-ranked option of the current shortlist, so that option's draft count rises. A candidate record gets an identifier `{campaign_id}/cand-000001` upwards in preregistration order, and `candidate_policy.version_id` equals that identifier. The immutable record freezes the option assignments and identifier, the base version and candidate policy digest, the hypothesis and alternative, the prediction `{metric: "block_outcome", relation: ">=", predicted_effect}`, the controller falsifier, the protocol digest, a `gates_digest` over `blocks`, `sample`, `screening_metrics` and `statistics`, the proposal and critique call identifiers, `critique_approved: true`, `created_at` and `record_digest`. There is at most one preregistered candidate per option; a candidate whose campaign stops before screening stays preregistered and is not eligible for nomination. Candidate state is derived from steps and is never a mutable field.

### 7.5 Screening, assessment and retrospective

When `write-screening-start` starts a screening for a preregistered candidate, the controller checks in order: (1) the working-assumption feasibility check of section 8 for both token and monetary caps; (2) the dataset manifest, card snapshot, base policy and candidate policy digests validate, and the frozen environment matches the version documents it names by digest (a later active-pointer change does not fail this check; section 4.2), and the running binary and renderer match the stored `runtime`. If check 1 fails, no `screening_started` is written, the option stays preregistered and the row does not apply. If check 2 fails, it is a stored-state mismatch and the command exits 3 without writing. If both pass, the controller appends one validation look line or reuses the matching existing line, and commits `screening_started` with the candidate identifier, the next unused screening identifier `{campaign_id}/scr-000001` upwards, the working estimates, both arm keys, the frozen environment and the look record digest, index, alpha budget and alpha used. The step carries no whole-screening reservation. `write-continue-screening` continues with the stored fields and never appends another look or allocates another identifier.

After both arms complete and no `screening_completed` exists, the controller verifies the isolation conditions of section 5.2, computes metrics, guards, screening verdict and prediction check, and commits `screening_completed` with the full screening record and each arm's runs. A committed `screening_completed` without `assessment_completed` is completed by `write-assessment`, which computes the assessment, prediction check, prediction verdict, allowed directions and option state update and makes no arm run and no model call; a second `screening_started` for the same candidate or a second `screening_completed` for the same screening is a protocol violation. Allowed directions are the allowlist parameters that still have at least one `open` or `locked` option after this screening, in allowlist order, plus `none` at the end. When the verdict is `pass` or `fail` and no retrospective step exists, `write-retrospective` makes one retrospective call; no retrospective is made for `inconclusive` or `invalid`. If the retrospective reservation cannot fit, the row does not apply, no retrospective step is written and verify reproduces the same skip from the frozen budget and committed costs. A failed retrospective leaves screening data, option state and nomination unchanged.

### 7.6 Nomination

Row `close-nominate` selects from candidates with committed `screening_completed` and `assessment_completed` with verdict `pass`, ordered by: (1) primary `lower` bound descending; (2) primary point value descending; (3) `screening_id` ascending. With no eligible candidate the row does not apply and no nomination is written. Otherwise it commits one `nomination_written` step with a nomination record whose `nomination_id` is `{campaign_id}/nom-000001` and whose `selection_rank` is the one-based rank of the candidate in the full ordered eligible list, then materialises `nomination.json` atomically as a derived view. A campaign nominates at most one candidate; `finished.nomination_count` includes it and never changes later. A candidate enters the adoption queue only after its `nomination_written` step exists. No model call chooses or vetoes a nomination.

## 8. Budget and reservation

### 8.1 What a campaign budget covers and how spend is derived

The campaign budget covers every model call caused by the campaign: all `research_proposal`, `research_critique` and `research_retrospective` calls, and all plan and decide calls in both screening arms. Cost is computed by the one cost function from recorded usage and the endpoint rate table; no provider-reported cost is trusted. Spend is derived from committed records and arm runs, never from a mutable counter:

- `spent_usd` is the sum of exact costs of committed research call result steps, including the reservation of an interrupted call with `cost.estimated = true`, plus the model cost of completed plan and decide calls in arm segment runs. For a committed `screening_completed` that cost is its recorded arm cost; for an open screening it is read from committed call records in the arm logs, so a call counts as soon as its result commits.
- `reserved_usd` is the sum of reservations of committed `call_reserved` steps without a result, plus reservations of in-flight arm calls, computed from each request in an open screening that has no matching result; at most one research call and one screening (two parallel arm calls) are in flight.
- `spent_tokens` and `reserved_tokens` are the same sums over recorded input and output tokens and token reservations. When `screening_completed` commits, its arm totals replace the open-screening call-record sums for that screening so no call is counted twice.

### 8.2 Per-call reservation and pre-screening feasibility

Before every research call and before every plan or decide call in a screening arm, the controller computes `call_reservation_usd` and `call_reservation_tokens` from the call's own profile entry and checks both caps under one atomic lock shared by the two arms:

```
spent_usd + reserved_usd + call_reservation_usd <= budget.max_model_spend_usd
spent_tokens + reserved_tokens + call_reservation_tokens <= budget.max_model_tokens
```

If either check fails, no reservation is committed and no request is issued: a research call makes its `write-*` row not applicable, and an arm call follows the mid-screening closure below. Otherwise the controller commits the reservation (`call_reserved` for a research call; for an arm call the request itself carries the reservation, with no added field), issues the call, releases the reservation and adds the recorded actual usage to spend; the reservation also bounds the interrupted-call charge. The rates, input-token upper bound, output ceiling and attempt formula are owned by the model provider layer; on a zero-rate endpoint every rate is zero, so the monetary reservation is 0 and the token reservation is the only binding bound.

Before `screening_started`, the controller checks whether the remaining budget covers the working-assumption upper estimate for one option:

```
E_tokens_screen = 2 * N_screen * blocks.step_count * c_upper * t_upper
E_usd_screen = E_tokens_screen * max(max_input_rate, max_output_rate) / 1_000_000 * multiplier
```

Then it checks the two bounds:

```
spent_tokens + reserved_tokens + E_tokens_screen <= budget.max_model_tokens
spent_usd + reserved_usd + E_usd_screen <= budget.max_model_spend_usd
```

`max_input_rate` and `max_output_rate` are the highest input and output prices in the endpoint's rate table, expressed per
million tokens, and `multiplier` is the endpoint's cost multiplier; a zero-price endpoint yields zero.

`N_screen = floor(effective_validation_steps / blocks.step_count)` with the trailing incomplete block discarded; `c_upper = 1` because extraction and compression are disabled and at most one plan or decide request is emitted per processed step; `t_upper` is a project-set working-assumption upper bound per call. If either check fails, no `screening_started` is written, the option stays preregistered and `write-screening-start` does not apply. This is a feasibility estimate, not a reservation. The scheduled-start preflight uses the whole-campaign estimate `E_tokens_campaign = M * ((2D + 1) * t_upper + 2 * N_screen * blocks.step_count * c_upper * t_upper)` and the same monetary formula, where `M` is the option count and `D` is `budget.max_drafts_per_option`.

### 8.3 Exhaustion, breach and terminal results

- **Mid-screening refusal.** If an arm call cannot reserve, the controller sets the screening budget-stop flag: no further call is issued in either arm, calls already in flight keep their reservations and finish, and the arm results are recorded. It then commits one `screening_completed` with verdict `invalid`, `invalid_reasons` containing `budget_exhausted`, `budget_exhausted_cap` equal to `tokens`, `usd` or `both`, each arm `completed` or `failed` with reason `budget_exhausted`, the exact runs and actual usage, and gate checks `not_assessed`. The validation look is consumed and never restored; the screening is never resumed or retried in the same campaign and no partial arm data is reused.
- **Budget breach.** After every committed call result, arm call result or screening step, and when a command opens a campaign, the breach condition holds when a settled call's actual cost or token use exceeds its own reservation, or `spent` plus `reserved` exceeds either cap. `guard-breach` closes the campaign: an open screening's invalid record carries `budget_breach`, partial arm records and actual spend; `finished` has state `invalid` and reason_code `budget_breach`; exit 2; verify recomputes the same condition.
- **Budget-exhausted terminal.** When an unresolved option remains and its next required check cannot fit, `option-budget` selects `finished` state `budget_exhausted` with reason_code `budget_reservation` and exit 75. Every committed record and spend is kept. No command raises a frozen budget; a new budget requires a new campaign.

### 8.4 Separate adoption budget and the monthly cap

Campaign caps (`budget.max_model_spend_usd` and `budget.max_model_tokens`) are separate from the adoption budget. Adoption evaluations, namely historical holdout replay and the live guardrail, are bounded for charged endpoints by `adoption_monthly_assessment_spend_cap_usd`, an owner-changeable setting. When the cap is zero, a new evaluation queues with `waiting_reason = waiting_monthly_cap` instead of erroring, and the owner is notified once per endpoint configuration per zero-cap period (recorded as `cap_zero_notified` in `<research-root>/adoptions/adoption_spend.jsonl`); raising the cap resumes queued work. With a positive cap, reaching it pauses a running trial at the next block boundary and resumes the same trial on the first day of the next UTC month without appending another look, invalidating or restarting it. No daily cap applies to adoption. The non-monetary adoption bounds are the per-block `model_tokens` guard and the protocol `budget.max_model_tokens`. The daily model spend and token caps of the safety layer do not constrain research campaigns or adoption evaluations.

## 9. Records, test vectors and live triggers

### 9.1 Records and derived views

All records are canonical JSON with exact decimals as strings and a lowercase hexadecimal SHA-256 `record_digest` over the record with `record_digest` omitted. Time fields are `TimestampUtc` written at commit time; verification checks them only for presence and type, never for freshness.

| Record group | Fields owned as |
|---|---|
| Protocol and option steps | The immutable stored protocol of section 4.1; `options_enumerated` and `shortlist_built` payloads. |
| Model call steps | `call_reserved` wrapper; `proposal_called`, `critique_called` and `retrospective_called` wrappers around the `research_model_call` record of section 6.4. |
| Candidate, draft and screening | The immutable candidate record of section 7.4; a draft rejection carrying its reason `critic_rejected` or `critique_failed`; `screening_started` and `screening_completed` records with arms, runs, metrics, sample, isolation checks, environment, verdict and `invalid_reasons`. |
| Assessment, retrospective and nomination | Gate checks, prediction check, allowed directions, option state after; retrospective verdict, lesson and next direction or failed record; nomination record. |
| Ledgers and views | Validation look line, schedule ledger record, adoption queue, segment and spend lines, trigger record; the derived option table, index and nomination view, all rebuildable from steps. |

### 9.2 Test vectors

Each vector fixes a worked input and its expected bytes or digest.

| Vector | What it fixes |
|---|---|
| Canonical JSON digest | Input object `{"b":"0.61","a":["x",true,"12.5"],"nested":{"z":"-1.5","a":"0"}}`; canonical bytes `{"a":["x",true,"12.5"],"b":"0.61","nested":{"a":"0","z":"-1.5"}}`; SHA-256 `69e573a8f14fe8caa1154f9a5484d6206f9dbae7bba9b60a4014a63891900e39`. Pins key order, separators and exact decimal strings. |
| Option enumeration | Base values and an unsorted option space with one- and two-parameter declarations; expected option identifiers, option keys, initial states and constituent identifiers. |
| Shortlist order | Eligible open options and retained index entries; expected order, truncation at the shortlist size and proposal numbering. |
| Trigger record | A trigger body, the expected `trigger_id` and the expected `record_digest`. |
| Validation look indices | Lines across intervals, folds and manifest digests occupy one global sequence; a range or manifest change never resets it. |
| Step digest chain | Canonical bytes and digests of two abbreviated steps, fixing `prev_step_digest` linking. |
| Screening bounds and verdict | Uses the shared paired-block, bootstrap, guard and verdict implementation with a protocol digest and a look line; no separate fixed bounds vector is kept apart from that implementation. |
| Protocol digest | A full stored protocol without its digest, its expected `protocol_digest` and its `gates_digest`. |
| Research call digest | Structured input, initial and correction request digests, and the validated reply's canonical text and digest. |
| Adoption thresholds digest | The frozen threshold object, with `min_effect` and resolved guards sorted by name, and its digest. |

Long digests are written in full so that a test compares bytes, not prefixes. The canonical JSON digest row carries a
complete input, its canonical bytes and its digest; the other vectors are fixed in the project's own test suite
once the corresponding protocol objects are written.

### 9.3 Live evidence snapshots and trigger records

Live performance reaches research only through an offline evidence snapshot and deterministic trigger records; it never starts a campaign and never calls a model. An evidence snapshot is an operator-created read-only directory holding copies of source records and `manifest.json`: `snapshot_version` 1, `exported_at`, `files` sorted by `source_id` ascending with unique identifiers, each `{source_id, kind, path, sha256, bytes}`, and `snapshot_manifest_digest`, the SHA-256 of the canonical manifest without that field. Every path is relative, has no `..` component, is a regular file inside the snapshot directory and is not a symbolic link, with the declared byte count and digest; the directory holds no unlisted file; an unknown kind is rejected with exit 2. The accepted kinds are a calibration record, a content monitor record and an environment statistics record. Only allowlisted structured fields are copied into trigger records; no source text field, account identifier, external identifier or credential field is copied.

| Kind | Selection rule | Structured summary |
|---|---|---|
| `calibration_exceeds` | Calibration `verdict = exceeds`. | Cost model version, matched counts, relative deviations for the slippage, fee and total-cost components present. |
| `monitor_rollback_required` | `rollback_required = true`. | Proposal identifier, target, episodes observed, guard metrics with relation and result derived from the shared guard table, and `rollback_required: true`. |
| `environment_negative_slice` | A statistics row with `mean_outcome < 0` and `count >= research_trigger_min_episodes`. | Evidence class, `count`, `no_outcome_count`, `win_rate` and `mean_outcome`, with `action`, `decision_side`, `outcome_side`, `dimension` and `value` as top-level fields (`02-experience-store.md` section 7.2). |

A trigger record carries `trigger_id` (`trg-` plus the first 12 lowercase hex characters of the SHA-256 of the canonical trigger body without identifier and digest), `kind`, `source_evidence_ids`, `snapshot_manifest_digest`, `partition`, optional `action`, `side`, `dimension` and `value`, `summary`, `created_at` equal to the snapshot `exported_at`, and `record_digest`. Records are ordered by kind ascending in byte order (`calibration_exceeds`, `environment_negative_slice`, `monitor_rollback_required`), then by source identifier, partition, action, side, dimension and value, absent fields sorting as the empty string. The command writes `<research-root>/triggers/<trigger_id>.json` by atomic rename when absent; identical existing bytes are kept and counted; different bytes exit 2 without overwriting; older triggers are never deleted. A trigger never changes an option domain, threshold, budget or candidate state; it is used only as topic context in the proposal suffix.

## 10. Commands, exit codes, recovery and verification

### 10.1 Commands

| Command | Effect |
|---|---|
| `research start` | Validates configuration, the read-only active pointer and version files, protocol, card snapshot, base policy and, when trigger identifiers are present, the evidence snapshot; writes the campaign atomically and prints `campaign_id` and `protocol_digest`. |
| `research run` | Executes the control table of section 7.2 on an open campaign; outcome and exit code come from that table. |
| `research status` | Read-only shared-lock summary: state, finished outcome, options, budget, last step and nominations. |
| `research resume` | Verifies protocol, runtime, step chain and caches, then runs the control table; skips committed steps and never repeats a committed model call. |
| `research verify` | Read-only full recomputation with no model call and no external call; prints `campaign verified, 0 mismatches` or the first mismatch. |
| `research triggers` | Verifies the snapshot manifest and writes deterministic trigger records; prints count and identifiers. |
| `research scheduled-start` | Host-timer entry: enforces the interval, resolves the standing protocol, creates or resumes a scheduled campaign, appends schedule ledger records and runs the adoption pass; no control-channel exit. |
| `research adopt` | Deterministic adoption pass: freezes plans, evaluates the holdout under online control, runs or resumes guardrails and parallel adoptions, invokes the independent verifier, writes decisions and packages through injected services, and queues on the monthly cap without error. |
| `adoption apply` | Live-host timer entry: applies one package from the live inbox using only package contents; verifies digests, environment and base version, registers records, reruns the verifier with the package, records the packaged decision and activates according to target mode and guardrail requirement; never reads the research root. |
| `research schedule status` | Exclusive-lock summary of the schedule ledger (latest start, next due, latest finish, latest skip, pending adoptions); truncates a torn final line; exits 4 on a complete invalid line or digest mismatch. |
| Content proposal naming a research candidate | Creates the `prop-*` proposal from a nomination's candidate on the research host; with a live-host configuration or data root it exits 2 and writes no record. |

### 10.2 Exit codes

| Code | Meaning |
|---|---|
| 0 | Success; status or verify on any valid campaign including a paused one; scheduled start with a routine skip, a queued, awaiting-data or waiting-cap state, or an adoption pass result; campaign loop outcomes use the table of section 7.2. |
| 2 | Validation, usage or refused-state error: `runtime_mismatch`, lock busy, snapshot mismatch, invalid protocol, configuration or usage error, verifier failure in the adoption phase of scheduled start, or resume refused by the paused entry rule; campaign loop outcomes use section 7.2. |
| 3 | Protocol, step-chain, digest, arm-log, ledger or recomputation mismatch: reported by verify and status on any stored or recomputed mismatch (a current runtime mismatch is 2), and by run, resume, adopt or scheduled start on a malformed ledger line, duplicate look identifier, ledger digest mismatch or stored-state mismatch; writes nothing. |
| 4 | `research schedule status` on a complete malformed schedule ledger line or digest mismatch; the torn final line is truncated first and no committed line is repaired. |
| 5 | The independent verifier failed after a valid request for `research adopt`, or the content-apply request or control channel failed for `adoption apply`: no decision is written or the package stays unapplied. Other research-host commands do not return 5. |
| 11 | Scheduled start skipped with `provider_unavailable` or `base_policy_unavailable`; no campaign is created and the skip is recorded. |
| 75 | Campaign loop outcome `budget_exhausted`, per section 7.2. |
| 130 | Campaign loop paused outcome during run, resume or scheduled start, per section 7.2. |

### 10.3 Recovery rules

- Every campaign command first checks the frozen protocol. Run, resume and verify read the data directory inputs read-only, then check the protocol digest, `base_config_digest` and `runtime`. A protocol field or configuration failure exits 2; a stored digest mismatch exits 3; a current runtime mismatch exits 2 with `runtime_mismatch` and writes nothing.
- Resume verifies the step chain from step 1 with no gap and every step digest, the copied base policy, the copied card snapshot digest, the referenced candidate policy files and the arm run directories, then rebuilds the option table and index and compares them with the derived caches (rebuilding a missing or stale cache). Any digest, chain or recomputation failure stops before any model call and exits 3.
- Committed proposal, critique, retrospective, screening and nomination steps are replayed from records and never repeated. `write-interrupted-call` settles an interrupted call as failed `call_interrupted` with cost equal to its reservation and never repeats it. Uncommitted step files other than the next step number are ignored; uncommitted arm runs with no `screening_started` stay on disk but are not counted in spend.
- The pending-look rule applies before a new `screening_started`: an exact existing ledger line for the screening identifier is reused, and a mismatch exits 3.
- A scheduled invocation recovers its own ledger under the lock: a torn final schedule line is truncated at the last LF, a complete invalid line exits 3, and an orphan `sched-*` directory is adopted with `recovered: true` before the checks resume. `research schedule status` takes the exclusive lock, truncates a torn final line, never repairs a committed line and exits 4 on a complete invalid line or digest mismatch.
- A committed `screening_started` without `screening_completed` resumes by `write-continue-screening`; a screening whose arm segment run failed for a non-pause reason is recorded `invalid` and not retried silently. A committed `screening_completed` without `assessment_completed` is completed by `write-assessment` with no arm run and no model call.
- `STOP` is a file named `STOP` in the campaign directory. The controller checks it, the interruption signal flag and the budget-breach condition at the guard rows, at the step boundary before every action and after every committed step, and before each model call reservation and arm start. A signal handler only sets the flag and lets the current operation finish or abandon its uncommitted temporary file, never writing a partial step. A tampered step, record, ledger or protocol file is never repaired or overwritten by resume or verify.

### 10.4 What verify recomputes

`research verify` holds only the shared lock, writes nothing, and makes no model or external call. It recomputes:

1. protocol validation and digest, `base_config_digest`, `runtime` equality, option enumeration and initial option states;
2. every shortlist ordering and the index digest from paired screening and assessment steps, every draft count, option state and review-blocked boundary, at most one `screening_started` per candidate and at most one `screening_completed` per screening;
3. each candidate's policy digest, falsifier, gates digest, prediction and preregistration order;
4. each screening's `alpha_used`, metrics, guards, bootstrap bounds, gate statuses including `not_assessed`, verdict, arm segment runs, environment equality and `invalid_reasons` from the arm logs, manifests, protocol and steps;
5. each assessment, prediction verdict, allowed directions, retrospective step sequence and verdict and direction check, and nomination selection order;
6. the `finished` step against the outcome selected by the `option-*` and `close-*` rows and `guard-breach`, budget arithmetic over spent and reserved amounts and tokens, feasibility and arm-call refusals, step payload wrappers, derived views and the blocked adoption decision fields;
7. the validation look ledger: every `screening_started` has exactly one matching line with a valid digest, every line has a valid `record_digest` and unique `look_id`, `look_index` equals its global one-based line number, serial settlement holds, and `alpha_used` equals the shared online value for that index and frozen `alpha_budget`.

A stored mismatch reports the first mismatch with its step and field and exits 3. A campaign with no committed `finished` step is accepted as in progress, including a paused one, when every committed step, derived option and pending state, reference, ledger line and arithmetic validates from step 1 through the next applicable row; verify never writes the pending outcome.

## 11. Handoff to automatic adoption

A nomination enters the automatic adoption path directly, with no operator step. The adoption controller owns orchestration and writes directly only under the research root; records owned by the application or the evidence store are written through the injected owning services.

| Record | Written by | Where it lives |
|---|---|---|
| Nomination | Research controller. | `nomination_written` step and derived `nomination.json` in the campaign directory. |
| `prop-*` proposal | Injected application proposal writer, invoked by the adoption controller before any plan freeze, as the content proposal from a research candidate does. | Application proposal store; its identifier is stored in the adoption plan. |
| Adoption queue rows | Adoption controller. | `<research-root>/adoptions/queue.jsonl`, append-only; a research candidate is queued only after `nomination_written` exists and its screening and assessment are committed with verdict `pass` and all guards passed. |
| Adoption plan and study protocol | Adoption controller, before any decision-grade data is read. | `<research-root>/adoptions/<adoption_id>/plan-<attempt_index>.json` and the paired study protocol; both immutable, so a changed threshold, sample, alpha, segment or owner setting requires a new attempt plan. |
| Holdout segment ledger | Adoption controller. | `<research-root>/adoptions/segments.jsonl`; a sealed segment is never released, reused or overwritten. |
| Holdout look line | Injected study-registration interface, after the controller reserves the next evaluation identifier and appends the sealed-segment record. | `<evidence-root>/holdout_looks.jsonl`, one global serial sequence. |
| Evaluation record `eval-nnnnnn` | Evaluation command invoked by the adoption controller through the injected evidence writer. | Evidence store. |
| Guardrail record and shadow look lines | Guardrail runner, written through the injected evidence store. | Evidence root; the guardrail replays closed blocks in `simulated` semantics, advances at most one block per UTC day, checks guards only and consumes no alpha. |
| Independent verifier object | Independent verifier target, reading raw records from empty state with no model or external call. | Embedded in the decision record. |
| Governance decision and barred-candidate row | Injected application governance writer and evidence store; never the research target. | Decision store and evidence root; one `research_adoption` decision for a research nomination, `content_activation` for an operator proposal. |
| Adoption package | Adoption controller. | `<research-root>/adoptions/outbox/<adoption_id>/`; a one-way sync copies it to the live inbox, where `adoption apply` verifies it, reruns the verifier with the package, records the packaged decision without a second identifier and activates through the injected application service. |
| Activation log entry and content activation event | Injected application service during `adoption apply`, after package verification and the target mode's guardrail requirement is met. | Application activation log; the core applies the new version from the next decision request. |

Operator proposals enter the same queue (with a synthesised campaign identifier and no nomination or screening) and are processed before research rows; the queue is bounded at `adoption_queue_capacity` per partition, an entry that cannot enter keeps its adoption identifier, no queued entry is evicted, and ranking is fixed before any holdout data is read. The adoption identifier is derived from the campaign identifier and candidate digest and is immutable for its lifecycle; a queued candidate whose base version differs from the active version becomes `stale_base` without a look. The adoption controller reads owner settings from the read-only research-host copy (adoption strictness, the study alpha override for the first holdout look, and the monthly assessment cap); a missing, malformed or mismatched copy fails closed with exit 2. A verifier result of `mismatch` makes the decision `invalid` and it is never applied; a verifier process failure writes no decision and raises one owner-action warning. A failed or invalid guardrail bars the candidate and blocks real-consequence promotion, and the same candidate digest is permanently barred from automatic adoption after any rollback.

The adoption flow itself, from proposal to plan freeze, sealed holdout evaluation, online discovery control, guardrail, governance decision, activation, monitoring and rollback, is defined in `03-governed-change.md` section 8; this section states only which writer owns each record.

## Example: one research campaign from a live snapshot to a nomination

This section is an example, not a rule. It uses a single-account trading system that decides on each closed 15-minute step of `okx:BTC-USDT-SWAP` whether to open, hold or close a position with a language-model decision and an experience-card store. The card policy version `card_policy-v3` is active and sets `cards_per_side = 10`.

1. The operator exports a read-only evidence snapshot from the live host. Its manifest lists one environment statistics record whose row for `action = place_stop`, `side = buy`, `dimension = step.return_bps`, `value = positive` has `mean_outcome = -0.25` and `count = 40`. The operator runs `research triggers`, which writes `<research-root>/triggers/trg-ffe6f96ae329.json`; the structured summary carries no account, order or free-text field.
2. The scheduled start for campaign `sched-000001` instantiates the standing protocol. Base `cards_per_side = 10` with deltas `+2` and `-2` yields two one-parameter options: `opt-000001` (`cards_per_side = 8`) and `opt-000002` (`cards_per_side = 12`). The protocol names `trigger_ids: ["trg-ffe6f96ae329"]`, the validation split of the dataset manifest with an embargo of 20 steps (covering the instance's warm-up and maximum episode span), 96-step blocks aligned to the effective start, primary `block_outcome` with `min_effect = 0.1`, the four guards, sample minima of 30 blocks and 30 episodes per arm, 50,000 bootstrap resamples with seed `protocol_digest`, `max_drafts_per_option = 6`, `max_model_spend_usd = 10` and `max_model_tokens = 100000000`. Step 1 (`options_enumerated`) fixes both options as `open`.
3. Step 2 (`shortlist_built`) lists `opt-000001` then `opt-000002`. The first proposal call returns option index 1, hypothesis "fewer cards per side sharpens the prompt", alternative "keep the current quota", and `predicted_effect = 0.25`. A critique call replies `approve = true`, so `cand-000001` is preregistered with policy `policies/cand-000001.json`.
4. The feasibility check passes. `screening_started` appends the first validation look line, `look_index = 1`, which froze `alpha_budget`, and records `scr-000001` with both arm keys. The baseline arm runs `card_policy-v3`; the candidate arm runs `cand-000001`. Both replay the same validation time steps and blocks, with card extraction and compression disabled, exploration period 0 and the same frozen card snapshot and environment. All seven isolation checks pass. The primary lower bound exceeds `0.1` with `p_value <= alpha_used`, all four guards pass, so `screening_completed` records verdict `pass`; `assessment_completed` records the prediction as `supported` (lower bound at least `0.25`) and allowed directions `cards_per_side` and `none`.
5. A retrospective call echoes `supported` and names `cards_per_side`; its lesson enters the bounded history sent to the next proposal. The shortlist is rebuilt with only `opt-000002` eligible. Two proposal drafts are tried for it: the first is rejected by the critique (`draft_rejected`, `critic_rejected`), the second is approved and preregistered as `cand-000002`. Screening `scr-000002` appends `look_index = 2`, replays the same way, and records verdict `fail`; its retrospective echoes the controller verdict. Every option is now `screened_pass` or `screened_fail`, so row `option-closed` selects `closed` with reason `all_options_decided`.
6. Row `close-nominate` ranks the passing candidates by primary lower bound and writes `nom-000001` for `cand-000001`. `finished` records state `closed`, the screening count, one nomination, the spend and the reservations, and `research run` exits 0. `research verify` recomputes the whole chain from the committed steps, arm logs and ledger without calling a model and reports zero mismatches.
7. The nomination enters the adoption queue. The adoption controller creates the proposal, freezes an adoption plan with a sealed holdout segment and runs the holdout evaluation through the independent verifier. A `pass` decision with result `verified` then enters the live shadow guardrail; after the guardrail passes, the package is applied and the new card policy is activated for the allowed modes. Until then the active pointer still names `card_policy-v3`.

## Parameters to set for your own project

| Parameter | What it controls | Set by | Reference default (example) |
|---|---|---|---|
| Option domain | The finite allowlist of card-policy parameters and their declared ranges that a campaign may propose | project design and owner | The retrieval-affecting card-policy parameters of section 4.3 |
| Research root | Absolute path outside the repository and every run directory; all research state and ledger files live here | operator and deployment | No fixed default |
| Evidence snapshot path | Read-only snapshot directory for trigger records | operator | No fixed default |
| Schedule interval | `auto_research_schedule_interval_days`, the minimum interval between due scheduled starts | owner | 5 days (example) |
| Scheduled start | Whether a host timer may start campaigns unattended | operator, through deployment | On when the root and offline mode are configured (example) |
| Standing protocol | Default option space, blocks, metrics, guards, sample, statistics, budget, selection and trigger source | project and operator | Relative option space on `cards_per_side` with deltas `+2, -2` and `+1, -1`, count 2 (example) |
| Shortlist size | `research_shortlist_size`, options offered to each proposal call | owner | 12 (example) |
| Drafts per option | `research_design_max_drafts`, proposal calls permitted per option | protocol | 6 (example) |
| Recent history items | `research_recent_history_items`, screening summaries sent to a proposal call | owner | 3 (example) |
| Index recent limit | `research_index_recent_limit`, retained index entries per option key | owner | 32 (example) |
| Sample minima | `research_screen_min_blocks` and `research_screen_min_episodes_per_arm`, below which a screening is inconclusive | protocol | 30 and 30 (example) |
| Call ceilings | Deadline `research_call_timeout_seconds` and the three per-type output token ceilings | owner | 600 s; 4096, 2048 and 2048 tokens (example) |
| Reason text length | `research_reason_max_chars`, character cap on proposal, critique and retrospective text fields | owner | 600 (example) |
| Working-assumption token bound | `t_upper`, the estimated tokens per call used in feasibility estimates | project design | 4000 (example, assumption) |
| Campaign spend cap | `budget.max_model_spend_usd`, monetary cap for one campaign on charged endpoints | protocol | 10 (example) |
| Campaign token cap | `budget.max_model_tokens`, token cap for one campaign; binds on zero-rate endpoints | protocol | 100,000,000 (example) |
| Trigger minimum episodes | `research_trigger_min_episodes`, sample floor for an environment negative-slice trigger | owner | 40 (example) |
| Monthly assessment cap | `adoption_monthly_assessment_spend_cap_usd`, monthly cap for adoption evaluations on charged endpoints; zero queues | owner | 0 (example) |
| Adoption strictness | `adoption_strictness`, selects the holdout and guardrail profile of the adoption plan | owner | `standard` (example) |
| Queue capacity | `adoption_queue_capacity`, queued candidates per partition | owner | 12 per partition (example) |

## Checklist

- [ ] Every research command and the research-based content proposal refuses a non-offline run mode with exit 2.
- [ ] No research command resolves an external account credential, constructs an execution adapter or writes the active pointer.
- [ ] The protocol, its digest, the option domain, the validation range, metrics, guards, sample minima and budget are frozen before the first screening and re-verified by every later command.
- [ ] The option domain is a closed allowlist; prompts, knowledge, provider configuration, risk limits and cost parameters are outside it.
- [ ] Option enumeration, identifiers and initial states are deterministic, and a two-parameter option unlocks only after both constituents are decided.
- [ ] Every screening reads only the validation role and time steps in the effective range after the embargo; no holdout file is opened.
- [ ] Both arms share the frozen environment and card snapshot; extraction, compression and exploration are disabled; the isolation checks fail the screening as `invalid` when any condition breaks.
- [ ] Each screening appends one validation look line before any arm starts; the ledger is append-only, globally indexed and serially settled.
- [ ] A candidate's prediction and falsifier are frozen before measurement, and the prediction verdict changes no gate, state or nomination.
- [ ] Each of the three model call types has an input boundary, a schema, local validation and a bounded attempt count; no model reply sets a threshold, order or verdict.
- [ ] Every model call is reserved against the campaign token and monetary caps before its request is issued.
- [ ] The controller loop takes the first applicable row in fixed order; a campaign has only `open`, `paused` or `finished`, and every finished outcome is one of `closed`, `blocked`, `budget_exhausted` or `invalid`.
- [ ] Every committed step is digest-chained; resume skips committed steps and never repeats a committed model call.
- [ ] `research verify` recomputes every controller decision without a model call or an external call and never rewrites a record.
- [ ] Live performance reaches research only through a read-only evidence snapshot and structured trigger records; no trigger starts a campaign or calls a model.
- [ ] A nomination is written only by the controller, at most one per campaign, and enters the adoption flow, which alone writes the plan, holdout look, verifier result, governance decision and activation.

## Common ways this goes wrong

### The model chooses thresholds or metrics

What happens: a campaign cannot be reproduced, and its verdict moves when the wording of a prompt or reply changes. Why: a reply is untrusted text from a model that may return a different answer on a retry; letting it supply a threshold, metric or gate turns the model into the judge. Preventing rule: the option domain, metrics, guards, thresholds and budgets are fixed in the frozen protocol, and the controller computes every gate, state and verdict; a reply only sets bounded text fields and a numeric prediction that never enters a computation.

### The candidate set is unbounded

What happens: screening never terminates, the same split is mined without limit, and options are not comparable. Why: an open space of model-authored candidates cannot be enumerated, frozen or replayed, and there is no finite set to declare complete. Preventing rule: a finite allowlist with discrete values, deterministic enumeration, at most two parameters per option and a fixed number of drafts per option; free text, prompts, knowledge, provider configuration, risk limits and cost parameters stay outside the domain.

### Screening reads holdout data

What happens: the holdout is used up during search, and a later adoption decision has no unseen data left to rest on. Why: searching on the decision data biases every later estimate upwards. Preventing rule: the arm runner receives only validation-role files and time steps in the effective range; condition checks fail the screening with `holdout_access` if a holdout file is given or a step lies outside the range, and the validation look ledger is separate from the holdout look ledger.

### There is no step digest chain, so a restart changes choices

What happens: after a crash a resumed campaign recomputes a different shortlist or repeats a model call, and the result cannot be tied to one run. Why: without a committed journal, the state at restart depends on what happened to be on disk, and an unchained file can be altered unnoticed. Preventing rule: every step is one canonical JSON file written atomically and chained by `prev_step_digest`; only the exact next step with a valid chain digest counts as committed, any other file is ignored, and a committed model call is never repeated.

### A campaign has no terminal state, or fakes a capacity ceiling

What happens: a campaign runs forever, holds budget and blocks later campaigns, or reports a terminal state that claims no better option exists in fact. Why: a finite sampled domain cannot prove that no better option exists, and an open-ended campaign never reaches a decision. Preventing rule: exactly three states (`open`, `paused`, `finished`) and four finished outcomes (`closed`, `blocked`, `budget_exhausted`, `invalid`), selected by the first applicable row of the control table; no state is called `stop` and no outcome claims a capacity ceiling.

### A research result is written straight to the active pointer

What happens: a screening pass takes effect without a holdout evaluation, an independent recomputation or a governance decision. Why: the validation split is reused by search, so a screening pass is only a nomination and cannot carry a decision. Preventing rule: research records are `decision_grade: false`, the research target never writes the active pointer, decisions or activation records, and the only exit from research is a nomination package applied by the owning services through the adoption flow.

### A campaign has no budget

What happens: model calls continue past any intended bound, and an endpoint without a bill still consumes unbounded tokens. Why: a zero rate removes the monetary signal but not the usage. Preventing rule: a campaign carries both a monetary cap and a token cap, every call checks and commits its reservation against both before the request is issued, a pre-screening feasibility check runs before the first screening, and exhaustion ends in `budget_exhausted` or `invalid` rather than a raised budget.

### Model text is allowed to drive the next round

What happens: a retrospective's advice or a proposal's narrative steers which options are tried or which pass, and the trail of decisions cannot be recomputed. Why: model-written text is unbounded, not repeatable and not evidence. Preventing rule: the bounded research index is derived only from committed screening and assessment records, it may only order eligible options, the proposal sees at most a fixed number of recent screening records, and no model text enters a score, a ranking key, an option state or a nomination.
