# 06 Operating modes and autonomy

This article defines the mode ladder and its capability matrix, mode state and the mode event, the evidence and gate rules for promotion, mode governance
decisions and transitions, start-up validation and crash recovery, the mode invariants, and where a person appears. Governed change and the adoption flow
belong to `03-governed-change.md` section 8; canonical JSON, digests, the look ledger and the independent verifier belong to
`04-evidence-and-statistics.md` sections 1, 4 and 6; hard stops, latches, the cumulative-harm ceiling, limits and reconciliation belong to
`07-safety-and-reliability.md` sections 2, 3 and 7; offline research belongs to `05-auto-research.md`. The rules here come from a frozen design that has never been implemented or run (`01-model-and-boundaries.md` section 1).

## 1. The mode ladder and its capability matrix

**Vocabulary.** Backticked names keep the reference design's identifiers. The words in prose - external
service, exposure, flat, value, protective action, low-risk mode, intent, cumulative-harm ceiling - are
defined once in `01-model-and-boundaries.md` section 5; the modes take their names and their table from
this section.

**Applicability.** Each row names what the block applies to. `not_applicable_capability` marks an item
the adopting project's external service cannot support; such an item never fails a candidate and is
displayed on every promotion notice.

| Block of this article | Any system with external effects | Also holds value at an external service |
|---|---|---|
| The mode ladder, mode state, gate, transitions and start-up recovery (sections 1, 2, 4 to 7) | applies | applies |
| The cumulative-harm ceiling checks (section 3; the reference design's fields `total_loss_budget_usd`, `remaining_usd`, `exhausted`, `pending_accounting`) | applies to the cumulative-harm ceiling of `01-model-and-boundaries.md` section 5, set by the owner in the project's own unit before the first real-consequence mode; which events consume it, how much each consumes and when an amount counts as accounted are a closed rule the project declares in its parameter table, and exhaustion trips the same demotion and latch | the reference design's monetary loss budget |
| The limit block's caps (section 1 matrix, section 3) | the project declares at least one cap and owns its unit | exposure size, loss and drawdown caps |
| The three measured control checks 17 to 19 and the protection they measure (section 3, `07-safety-and-reliability.md` section 6) | applies only where the external service offers a protective counterpart; otherwise `not_applicable_capability` | applies |
| The calibration record (section 3, `02-experience-store.md` section 5.4) | only where the project has a reference model of `02-experience-store.md` section 5.4; otherwise the evidence item is omitted | applies |
| Profit factor and maximum drawdown on a value base (section 3) | this check is replaced by the project's own additional outcome checks declared in its parameter table (with the base value it declares); the test on episode outcome values holds as written, and these two fields of `mode_period_summary` do not apply | the reference design's two checks |

A **mode** fixes which implementations of four adapter ports are assembled - input feed, execution, clock and decision source - whether external-service credentials
exist in the process, which protection model applies, and which risk-limit block is active. The core contains no branch on the mode name: it reads the
active mode from the last mode event (section 2) and reads one small mode profile value. Of the profile's rows only `order_commands_allowed` is a core-read
field, and it is true in all five modes; every other row is an adapter-assembly entry outside the core.

| Mode | Ladder step | Input feed | Execution | Clock | Decision source |
|---|---|---|---|---|---|
| `offline` | none, offline | stored history files | simulator | simulated clock | scripted, replayed, or configured provider in the loop |
| `simulated` | 1 | live public feed or recorded playback | simulator | system clock | configured provider or scripted |
| `demo` | 2 | external-service demo feed through the external-service connection | external-service demo | wall clock plus monotonic timers | configured provider |
| `limited` | 3 | live input feed | live external service, reduced limits | wall clock plus monotonic timers | configured provider |
| `full` | 4 | live input feed | live external service | wall clock plus monotonic timers | configured provider |

The automatic ladder is `simulated -> demo -> limited -> full`: the five mode names, their order and the rule that no step is skipped are fixed, and no step may be removed. The top of the ladder is set by the owner setting `max_auto_mode` (the effective ceiling target), not by removing a mode. An external service with no rehearsal environment needs a stand-in environment for `demo`; a project that cannot provide one has its highest automatic mode at `simulated`. The three upper modes (`demo`, `limited`, `full`) are the external-service modes, whose actions can leave the system; `limited` and `full` are the real-consequence modes, where real value can be lost.

| Capability | `offline` | `simulated` | `demo` | `limited` | `full` |
|---|---|---|---|---|---|
| External service execution adapter constructed | no | no | yes, demo | yes, live | yes, live |
| External service credentials read | no | no | yes | yes | yes |
| Real external effects leave the process | no | no | no, demo external service only | yes | yes |
| Protection model | simulated rules | simulated rules | external-service-native orders | external-service-native orders | external-service-native orders |
| Start-up reconciliation before new exposure | simulator snapshots | simulator snapshots | external-service snapshots | external-service snapshots | external-service snapshots |
| External service reconciliation, protection repair and difference handling | no | no | yes | yes | yes |
| Timed cancel-all safeguard and dedicated account check | no | no | yes | yes | yes |
| Exposure size limit block | none | none | `demo` block | `limited` block | `full` block |
| Provider calls, model spend and token caps | yes, the `demo` limit block's caps | yes, the `demo` limit block's caps | yes | yes | yes |
| Upward entry requires a passing promotion decision | not on the ladder | no, the ladder starts here | yes | yes | yes |

The rows of this capability matrix are the reference design's; an adopting project answers each row for its own external service across the same five modes and marks an unsupported row `not_applicable_capability`. The matrix's shape and the five mode names and order are rules.

- `offline` and `simulated` never construct the external execution adapter and never resolve external-service credentials; the external-service modes never construct the simulator.
  A test asserts that an `offline` or `simulated` run cannot build a live execution adapter or resolve an external-service credential.
- `offline` is an offline one-shot run for research and evaluation: own data root, no control socket, exits after its finite dataset, never receives a
  transition, never promotes or demotes. With a configured provider it is a first-class variant: every request and result is recorded and replay reproduces
  it without calling the provider.
- `simulated` uses the simulator, the system clock and a configured feed (live public feed or recorded playback); it reads no external-service credential and no real
  order leaves the process. It is the first mode in which decisions see non-simulated input.
- A mode exists only to select the adapter set, credentials, protection model and limit block; the simulator and the live execution adapter share one
  execution port contract and one core state machine. A mode change happens only because that selection changes, always as a planned stop and restart
  (section 4); no adapter is swapped in a running process.

## 2. Mode state and the mode event

The active mode is the `new_mode` of the last `mode_changed` input event in the event log. The application is its single producer; the core, adapters,
configuration file and commands are not. Adapters, the risk layer and the decision coordinator read the mode from that event, never from configuration
after start-up or from a requesting command.

| Field of `mode_changed` | Meaning |
|---|---|
| `previous_mode`, `new_mode` | The mode left and the mode entered |
| `cause` | `startup`, `automatic_promotion` or `automatic_demotion` |
| `decision_id` | The backing governance decision; present on every automatic promotion and demotion, absent on a `startup` change |
| `evidence_ids` | Ordered evidence of a promotion; empty on every demotion |
| `reason_code` | On a demotion: `operator_request`, `ceiling_lowered` or `hard_stop_<retained first cause>` |
| Protection fields | On a real-consequence promotion the application copies the derived protection role and cancel-all-after arming boolean from the decision into the risk state of every enabled instance; the decision also records the measured entry protection latency |

**Write order at start-up.** Phase A validates and reconstructs the log without appending any session record and yields `last`. Phase B writes only after
every start-up validation step passes, so a failed start appends neither record:

1. Append `mode_changed`: cause `startup` with no decision, or cause `automatic_promotion` or `automatic_demotion` with its `decision_id`, `evidence_ids`
  (empty for a demotion) and reason code when a validated pending transition applies.
2. Append `session_started`. The mode in `session_started` must equal `new_mode` of the `mode_changed` written first. The previous mode is the `new_mode`
  of the last `mode_changed` in the recovered log, or `none` when the log is new.

The configuration supplies the initial mode only for a fresh data root; afterwards the log's last mode is authoritative and `requested_mode.json` (section
4.4) is a repairable cache of the start mode. A blocked or failed gate evaluation never emits `mode_changed`: it writes a blocked decision and a
notification (section 4).

## 3. Promotion evidence and gate rules

Every promotion is decided by the objective mode gate from recorded evidence and a governance decision of kind `mode_promotion`. Only a `mode_promotion`
decision with verdict `pass` and a `verified` verifier result promotes; a `bootstrap` content decision never satisfies a mode step. The gate reads and
recomputes from raw records before writing a decision.

| Evidence kind | What it records | Bound to |
|---|---|---|
| `replay_equality` | Replay of a source run reproduces its recorded effects; `result = pass` is required | Single-run source: run id, mode, start and end times, configuration digest, software version, build identity |
| `mode_period_summary` | Run hours, qualified closed episodes, card and label counts, provider use, usage accounting, spend within caps, unresolved decision anomalies, emergency close, daily loss trip and drawdown trip counts, total outcome, maximum drawdown and profit factor | Period source: mode, start and end times, and `runs` - every readable period run with its own run id, configuration digest, software version, build identity |
| `reconciliation_summary` | Whether reconciliation ran, whether it was external reconciliation, unresolved differences, unattributed items, repairs over bound, unresolved protection incidents | Period source |
| `test_suite` | One record per deployment or build; accepted only with `result = pass`, failed count zero, and commit and build-recipe digest equal to the current build | Build |
| `demo_acceptance` | External service acceptance checks and per-order-type records; for real-consequence steps the three control checks 17, 18 and 19 | Build, configuration, external service |
| `calibration` | One record per enabled instance partition; `cost_model_version` equal to the active simulator version and verdict `within` | Current while valid |
| `provider_contract` | Real-endpoint contract result | Build, configuration, external service |
| `live_shakedown` | Optional audit record of the first limited-mode drill; never a gate input | Single-run source |

**The mode period and included runs.** A mode period begins at the `mode_changed` entering the mode (or the first `session_started` in it) and ends only at
the next `mode_changed` whose `new_mode` differs from its `previous_mode`, or at the end of the data root's history; a same-mode restart, crash recovery or
upgrade does not end it. Its key is `mode_period_id = <entering_run_id>:<event_seq>`. A run is included when its manifest configuration digest, software
version and build identity equal the current effective configuration and running binary. Counts, hours, prefixes and performance values cover included runs
only; `source.runs` lists every readable run of the period with its own manifest identity, and a nonmatching run stays readable but contributes nothing and
is never re-signed. A summary is still written with zero counts when no run is included. The verifier checks that `source.runs` equals the actual readable
run manifests and that every included run matches the current configuration and binary. For `replay_equality` and `live_shakedown` the evidence command
refuses with an input error when the source manifest differs from the current configuration and binary: an old log cannot be re-signed for a new build. The
source mode must be the step below the target.

| Promotion | Required evidence records | Accepted checks |
|---|---|---|
| `simulated -> demo` | `replay_equality` (source `simulated`); `mode_period_summary` (source `simulated`, run hours and qualified closed episodes at or above their minima); `reconciliation_summary` (source `simulated`, reconciliation performed true, external reconciliation false) | `replay_equality.result = pass`; the common checks below; unresolved differences zero |
| `demo -> limited` | Those three records with source `demo` (external reconciliation true); external-service acceptance records for the project's declared acceptance checklist and one connection record per command type (both are closed, numbered project-owned lists in the execution-adapter contract; the reference design has nineteen checks and fourteen command types), plus the three control checks named in `07-safety-and-reliability.md` section 6 where the external service offers them | Every checklist item has a record and none is `fail`; every mandatory item and every control check passes; every command-type record is `accepted`; where the service has protective counterparts, emergency closes, daily loss trips and drawdown trips zero; unresolved differences, repairs over bound and unresolved protection incidents zero; the `limited` limit block is in the effective configuration digest |
| `limited -> full` | Those three records with source `limited`; control checks 17, 18 and 19 where the external service offers them; where the project has a reference model of section 1's applicability list, one current `calibration` record per enabled instance partition, its `calibration_id` in `evidence_ids` | All zero counts above plus unattributed items zero; every partition has a current record with `verdict = within`; the `full` limit block is in the effective configuration digest |

The control checks 17, 18 and 19 are the measured control checks of `07-safety-and-reliability.md` section 6; their pass rules, evaluation order
(`check_18`, `check_17`, `check_19`) and the protection fields a passing real-consequence decision carries belong there.

**Common checks every step must pass.**

- **Accounting and quality:** `unresolved_decision_anomalies = 0`; when a provider was used, `usage_accounting_complete = true` and `spend_within_caps =
  true`.
- **Governance:** every active version of prompt, knowledge and card policy, and of provider configuration when a provider is used, is backed by its
  governance decision and activation record (`03-governed-change.md` section 3); for `simulated -> demo` the schema version in the active build identity equals the delivered content's schema
  version. For a target of `limited` or `full`, every active content version activated in `offline`, `simulated` or `demo` has passed the
  simulated-semantics guardrail of its adoption plan (a `passed` record for the same candidate and plan); the gate blocks with `content_guardrail_required`
  while none exists (apart from an automation freeze or the monthly cap, the wait is for blocks, at most one per UTC day, as `03-governed-change.md` section 4 states), and with `content_guardrail_failed` plus `owner_action_required` on a failed or invalid record only.
- **Assessment spend:** assessment on a charged endpoint is bounded by the monthly assessment cap; zero queues it with at most one `owner_action_required`
  notification per charged endpoint, while a zero-cost endpoint runs under its token guards.
- **Calibration links:** the calibration gate, the `calibration_required` block, the `uncalibrated_parameters` field carried only by a `demo -> limited`
  decision and the calibration rules belong to `03-governed-change.md` section 7.

**Freshness, cooldown and the cumulative-harm ceiling.** Every run-summary or replay evidence record, and `live_shakedown` when cited, must have `created_at` and
summarised source `ended_at` strictly later than the most recent demotion event (or the entering `mode_changed` of the current mode period when none
occurred). Build- or external-service-bound records (`test_suite`, `demo_acceptance`, `provider_contract`) stay valid for the same build, configuration and external service
across a demotion, and a current `calibration` record stays valid while current. After a demotion, `auto_repromotion_cooldown_hours` must have elapsed
since it; a first promotion has no cooldown. For a target of `limited` or `full`, the cumulative-harm ceiling of section 1 must be set and its state, computed by
the project's declared accounting rule, must have `remaining_usd > 0`, `exhausted = false` and `pending_accounting = false`
(the field names are the reference design's); an unset ceiling blocks with `loss_budget_unset`, exhaustion with `loss_budget_exhausted`, a pending accounting with `loss_budget_accounting_pending`.

**The cumulative-prefix statistical gate.** For each `(mode_period_id, target_mode)` key an append-only ledger `mode_gate_attempts.jsonl` is kept and never
reset or pruned; its first line freezes `alpha_budget = study_alpha`, a later change to `study_alpha` does not affect the key, and a key with no line uses
the current value. Let `N_step` be the target's minimum qualified closed episode count and `k` one plus the prior lines for the key. A qualified closed
episode is a closed episode carrying an `outcome_value`, and whose outcome class is not the project's declared void class (the reference design's `skip_limit`); where the target has a run-hours
parameter, run hours must reach its minimum. The period must hold at least `k * N_step` qualified closed episodes; attempt `k >= 1` takes the cumulative
prefix of the first `k * N_step` (ordered by run id and event sequence), with `N_k = k * N_step`:

- `alpha_k = alpha_budget / (k * (k + 1))`;
- `t = (mean(x) - T / N_k) / (s / sqrt(N_k))`, where `x` is the episode outcome value, `mean(x)` its sample mean, `s` the sample standard deviation with
  `N_k - 1` degrees of freedom, and `T` the gate minimum total outcome;
- one-sided `p = P(T_{N_k-1} >= t)`; the attempt passes only when `p <= alpha_k` (equivalent to a one-sided lower confidence bound for the total `sum(x)`
  not below `T`, strictly above when `p < alpha_k`), together with `sum(x) > T`, a profit factor at or above its minimum, and a maximum drawdown at most
  that of the source mode's limit block (the `demo` block applies to a `simulated` source);
- when `s = 0`, `p = 0` if `mean(x) > T / N_k`, `p = 1` if `<`, and `p = 0.5` if equal; the strict total condition still applies independently; `N_k < 2`
  fails the performance check;
- profit factor is the sum of positive episode values divided by the absolute value of the sum of negative episode values (100 when there is no negative value and a positive one, 0 when
  both are zero); maximum drawdown is the largest fall from a running peak of the cumulative `outcome_value` sum over the period (the running peak is the maximum of zero and each prefix sum), divided by the period's base value and multiplied by 100; the base value is one the project declares in its parameter table (the reference design uses the total value of the earliest complete balances snapshot of the period in the external-service modes and a fixed simulated base value in `simulated` and `offline`), and where the project declares no base value this check is replaced by its own additional outcome checks;
- the verdict uses unrounded values; recorded `alpha_used` and `gate_p_value` are canonical decimal strings rounded half-even to 12 significant digits.

For each key the false-pass probability is at most `sum_k alpha_k = alpha_budget` (Bonferroni union bound; independence between attempts is not required).
The test is exact when episode values are independent, identically distributed and normal, and is a reliable large-sample approximation otherwise as in `04-evidence-and-statistics.md` section 3. Its nominal level assumes the episode values are independent and identically distributed;
positive correlation between episodes over time, drift or cross-instance heterogeneity can raise the
true false-pass rate above the nominal level, and this guide gives no correction for it (assumption). Across mode periods no bound is claimed: cooldown and the cumulative-harm ceiling are the backstop. This is a safety gate, not a discovery: it
never enters the look ledger, changes no content-adoption `alpha_k` and adds no discovery. A statistical attempt records `mode_period_id`,
`gate_attempt_index = k`, `alpha_used`, `gate_p_value`, `gate_sample_size = N_k` and the first and last qualified closed episode. A precondition failure
before the prefix is read consumes no attempt index, appends no ledger line and omits the statistical fields.

## 4. Governance decisions, the mode gate and transitions

### 4.1 Mode decision kinds and scope

| Decision kind | Written by | Verdicts | Statistical fields | `evidence_ids` | Verifier |
|---|---|---|---|---|---|
| `mode_promotion` | The mode gate; the application writes one only as a blocked rejection of a pending promotion transition at start-up | `pass`, `blocked`, `invalid` | Present on a statistical attempt and matching its ledger line; omitted on a precondition-blocked decision | Ordered, no duplicates, non-empty on a pass | Recomputes cited logs, digests and statistics; `pass` needs `verified`; a mismatch makes the verdict `invalid` |
| `mode_demotion` | The application, as single writer | `pass`; `invalid` on a verifier mismatch, which changes no state | Never | Empty `[]` | Recomputes the current state only; not checked against the acceptance checks |

- `decided_by` is `auto_rule` on both kinds; neither carries an operator identity field, which lives on the operator command record. A decision is
  immutable and retained; a later decision for the same gate never rewrites an earlier one.
- `subject` is `{"from_mode": "<mode>", "to_mode": "<mode>"}`. `scope_digest` is the SHA-256 of the canonical JSON of `{"config_digest", "evidence_ids",
  "instance_set", "target_mode"}`, all four keys always present; `instance_set` is the sorted enabled instances, each with exactly its instance identifier, partition subject and granularity (project-defined identity
  fields fixed in the instance configuration). The decision also carries its gate version, policy, thresholds, protocol and inputs digests and ordered source
  run identifiers.
- A passing decision to `limited` or `full` carries the three protection fields derived from the control checks; a blocked or invalid decision omits them.
  `uncalibrated_parameters` appears only on a `demo -> limited` decision.
- Writing a decision sends one `governance_decision` notification (info for `pass`, warning for `blocked` or `invalid`) and, for `blocked` or `invalid`,
  one warning `mode_change_blocked` alert with detail `<from_mode>-><to_mode>:<reason_code>`. There is no operator override for any block.

### 4.2 When the gate runs

The mode gate is a command that runs outside the event loop and only while a resident process (`simulated`, `demo`, `limited` or `full`) listens on the
local control socket. From the socket it obtains its inputs: start-up completed, current mode, clean reconciliation, no kill switch, not paused, the
cumulative-harm ceiling state and the last demotion. The flat-state, order, pending-timer and halt-flag conditions are those owned by `07-safety-and-reliability.md`
section 3, and a promotion gets no halt-flag exemption. It evaluates recorded evidence only; `offline` never reaches it. If no process is running or the
channel is unavailable, the gate writes nothing and exits 5.

The effective ceiling target is the higher of `max_auto_mode` and `simulated`, and is `simulated` when any instance's external service is declared simulation-only in its instance configuration. When it is `simulated` the gate evaluates no target above it: no decision, no attempt index, no ledger line, no alert. While
`transition_state_inconsistent` is in the start-up blockers the gate does not evaluate, writes no decision and exits 0; that blocker clears only by a
`mode_changed` from an external-service mode (`demo`, `limited` or `full`; `07-safety-and-reliability.md` section 2) to `simulated`, or, when `last = simulated`, the operator removes the transition file and restarts.

The gate allows a promotion only when all of the following hold:

1. The current mode is exactly one step below the target; no step is skipped; the target is at or below the effective ceiling target; the automation freeze
  is false; the inconsistent-transition blocker is absent.
2. All evidence and acceptance checks of section 3 pass, the independent verifier returns `verified`, every summary or replay record is fresh under section
  3, the cooldown has elapsed and the evidence source mode is the step below.
3. For a target of `limited` or `full`, the cumulative-harm ceiling is set, not exhausted and not pending accounting.
4. The gate's clean-reconciliation precondition holds, the state conditions of `07-safety-and-reliability.md` section 3 hold, and any pending transition
  file is valid.

### 4.3 Complete evaluations, blocked decisions and silence

A complete evaluation is due when the target evidence is present, `mode_gate_eval_interval_minutes` has passed since the previous decision, the run-hours
minimum is reached when the target has one, and the period's qualified closed episodes reach `k * N_step` for `k = previous_attempts + 1`. When no previous
`mode_promotion` decision exists for the comparison key in the current mode period, the interval condition holds at the first governance-timer tick after
the other due conditions hold; the effective minimum interval is the parameter rounded up to whole governance-timer ticks of `governance_timer_interval` (the timer interval parameter in the tables at the end of this article).

| Situation | Decision and record | Side effects |
|---|---|---|
| No resident process, or its control channel is unavailable | Writes nothing; exits 5 | None |
| `transition_state_inconsistent` present in the start-up blockers | Writes nothing; exits 0 | None |
| Effective ceiling target is `simulated` | Writes nothing; no alert | No attempt index, no ledger line |
| Before the first attempt is due: fewer qualified closed episodes than needed, no qualified closed episode after the most recent demotion (or after the entering `mode_changed` when none occurred), or no fresh evidence | Writes nothing; exits 0 | None |
| Precondition failure before the prefix is read (ceiling, freeze, cooldown, cumulative-harm ceiling, control checks, non-flat state), with no earlier `mode_promotion` decision for the comparison key in this period or a different (`reason_code`, `failed_checks`) pair from the most recent one | One `blocked` decision; `mode_change_blocked` alert; `governance_decision` notification | Consumes no attempt index, appends no ledger line, changes no threshold, omits the statistical fields |
| The same precondition failure with a pair (`reason_code`, `failed_checks`) identical to the most recent decision for the comparison key in this period | Writes nothing; sends no alert | None |
| Missing or incomplete evidence for a target that has reached its first statistical attempt | One `blocked` decision with `evidence_missing` | No attempt index, no ledger line |
| Complete evaluation due | One ledger line and one `mode_promotion` decision: `pass`, or `blocked` with the first failing reason and ordered `failed_checks`, or `invalid` on a verifier mismatch | A statistical attempt records the statistical fields; `blocked` or `invalid` sends alerts and changes no state; `pass` proceeds to section 4.4 |
| `pass` written, but the control request is refused or the state changed | The gate removes the transition file and writes a superseding `blocked` decision (`state_not_flat` or `transition_invalid`) | Notification; no mode change |

The comparison key is the current mode period plus the decision subject; its baseline is the most recent `mode_promotion` decision for that subject whose
`decided_at` is at or after the current period's start, read from the decision records and the event log. A precondition-blocked decision omits
`mode_period_id`, so its baseline is found by `decided_at`; a new period or target is always a first occurrence.

### 4.4 A pass: the transition and the requested-mode cache

Every promotion and every demotion is a planned stop and restart through one transition file `mode-transition.json` under the data root's mode records
directory. It carries `decision_id`, `decision_kind`, `from_mode`, `to_mode`, `direction` (`promotion` or `demotion`), the open run's `run_id`, ordered `evidence_ids`, `created_at`,
`expires_at` (required for a promotion: `created_at` plus `mode_transition_expiry_seconds`; absent for a demotion, which never expires) and a record digest. The submission order
is fixed:

1. The gate (a promotion) or the application (any demotion) writes the `gd-*` decision with its verifier and fsyncs the record and the governance index.
2. It writes `mode-transition.json` atomically and fsyncs the file and its directory; for a demotion that clears an automatic stop record it then writes the `halt_clear` decision of `07-safety-and-reliability.md` section 3.
3. The running application receives `begin_mode_transition`, re-validates the decision, target and expiry, and applies the state conditions of
  `07-safety-and-reliability.md` section 3 in their stated order (a promotion gets no halt-flag exemption; a demotion follows that section and runs no
  promotion acceptance check). It stops accepting new inputs, leaves the run open without a closed marker, performs the planned stop (fsync the log,
  snapshot, rebuild derived records, rewrite the manifest without a closed marker, release locks) and exits with code 10; the service manager restarts it.
4. At start-up, Phase A validates the transition; after every validation step of section 6 passes, Phase B writes `mode_changed` (cause `automatic_promotion` or
  `automatic_demotion`, the `decision_id`, `evidence_ids`, the reason code and, for a real-consequence promotion, the protection fields) and then
  `session_started` in the target mode. It never writes a second identical automatic `mode_changed`.
5. After `session_started` and the manifest rewrite are durable, the application updates the requested-mode file to the target mode, deletes the transition
  file, and runs the target mode's start-up reconciliation. New exposure is allowed only after that reconciliation is clean.

If the control channel is unavailable after the transition file is written, the gate removes it and exits 5 without changing mode.

**`requested_mode.json` is a repairable cache, never the authority.** It is canonical JSON carrying `format_version`, `mode`, `source` (`startup_default`,
`gate_promotion` or `automatic_demotion`), an optional `decision_id`, `updated_at` and a record digest. An unreadable, non-canonical file or a digest
mismatch fails start-up closed with status 3 and writes nothing. A missing pointer, or a pointer lower than `last`, is rebuilt from `last` with the
corresponding source; a decision-backed rebuild copies `decision_id` from the session-opening automatic `mode_changed`, and a `startup_default` rebuild has
none. A pointer higher than `last` with no valid pending transition exits status 3 with `pointer_ahead_of_log`, except the durable-demotion stale-cache
case of section 6. On the first start of a fresh data root the pointer is written from the configured run mode with source `startup_default`; later changes
to the run mode are ignored and cause neither promotion nor demotion.

### 4.5 Operator demotion, automatic demotion and the freeze

- **Operator demotion.** A move to a lower resident mode (never `offline`) is an operator intervention and never needs a gate decision. On acceptance the
  command is recorded, the freeze is set true, new exposure is blocked, `demotion_pending` is added to the start-up blockers, and working entry orders are
  cancelled while protection is kept; protection, reduction, closing, repair, reconciliation and settlement remain allowed, and only exposure-increasing
  intents are refused. `demotion_pending` survives crash recovery and clears when the target `mode_changed` is applied. Once the state is flat, has no
  non-terminal item and is reconciled clean, the application writes a `mode_demotion` decision (`reason_code = operator_request`), the transition file and
  a `begin_mode_transition` request, and performs the planned stop with exit code 10. The next start writes `mode_changed(automatic_demotion, decision_id,
  [], operator_request)` and `session_started` in the lower mode.
- **Automatic demotion: hard stop.** The four automatic causes belong to `07-safety-and-reliability.md` section 3: daily loss limit, drawdown limit,
  an exhausted cumulative-harm ceiling and unrepaired protection. Only the first cause written to the single automatic stop record sets its halt flag. When that section
  allows demotion, the application writes `mode_demotion` with `reason_code = hard_stop_<retained first cause>`, the transition file to `simulated`, and
  the applicable `halt_clear` after the transition file and before the transition re-validation. A hard stop always lands in `simulated`.
- **Automatic demotion: ceiling lowered.** When the owner lowers `max_auto_mode` below the active external-service mode, the new revision arrives as an owner-settings
  input event; the application sets the freeze true, blocks new exposure, cancels working entry orders, adds `demotion_pending`, sends one warning
  `owner_action_required` with detail `ceiling_lowered_demotion_pending`, and waits under the same wait rules as an operator demotion. It then writes
  `mode_demotion` with `reason_code = ceiling_lowered` and a transition to the effective ceiling target, which may span several steps down and never rises.
  A hard stop to `simulated` is not followed by a second demotion; lowering the ceiling while already in `simulated` sets no freeze. The freeze remains
  until the operator's unfreeze command clears it.
- **One pending demotion.** At most one demotion is pending. Priority is hard stop, then `operator_request`, then `ceiling_lowered`; the surviving target
  is the lower of the competing targets. A superseded demotion writes no `mode_demotion` decision, and any unexecuted transition file of it is void and
  removed.
- **Return upwards.** After any demotion, returning upwards starts from the resulting mode and climbs one step at a time under `max_auto_mode`, the cumulative-harm
  ceiling, the cooldown and fresh evidence (section 3): a hard-stop demotion lands in `simulated`, and an operator or ceiling demotion lands at its target
  mode and resumes there. Evidence records and model outputs produced before the demotion cannot be reused: run-summary and replay records remain invalid,
  while the build- and external-service-bound records and a current calibration keep the exceptions of section 3.
- **The automation freeze.** `auto_promotion_frozen` blocks automatic promotion, including re-promotion, and automatic content adoption and activation. It
  never blocks automatic demotion, hard-stop flattening, protection repair, emergency close or automatic content rollback. An accepted operator demotion, a
  `ceiling_lowered` or `operator_request` demotion, a manual content rollback and a ceiling lowering set it true; only the operator's unfreeze command
  clears it. Start-up copies the persisted freeze file into `session_started` so replay rebuilds the scalar.

### 4.6 Decision lifecycle

| Event | Effect on the decision |
|---|---|
| Written | Immutable and retained in the decisions directory and governance index; history kept for governance verification |
| Verdict `pass` | Effective from `decided_at`; backs exactly one transition; never reusable |
| Transition completed | The transition file is deleted only after the new `session_started` and manifest rewrite are durable |
| A scope item changes: target mode, enabled instance set, effective configuration digest, ordered evidence set or build identity | Invalidated |
| A newer decision for the same target, or a demotion | Earlier decision invalidated |
| A promotion transition expires at its `expires_at` (`mode_transition_expiry_seconds` after `created_at`) | Invalidated; start-up rejects it as CR-7 (section 6) |
| Verifier mismatch | Verdict `invalid`; no state changes |
| `max_auto_mode` or `total_loss_budget_usd` (the reference design's field name for the cumulative-harm ceiling) changes before the transition | Re-read at transition time; the transition fails as `decision_invalid` or the matching `loss_budget_*` reason |
| A build change while a holding or a non-terminal item exists in an external-service mode | Start-up exits with `upgrade_requires_flat`; a safe flat state is reached before a new build or mode can run |
| Invalidation or a new build | The gate re-evaluates automatically from fresh evidence on the new build or configuration |

## 5. Promotion evidence generation and the automatic sequence

The evidence producer is the governance evaluate command, which runs on the governance timer. It uses one readable-run rule:

- A closed run (its manifest carries a closed marker) is read in full. Every other open run, including an `offline` run or a non-current open run, is
  refused: a direct evidence command exits 2, writes no record and reads no log; during the evaluate command the refresh writes nothing and exits 5.
- The current active open run of `simulated` or an external-service mode, confirmed through the control socket during the evaluate command, is read only through the
  prefix bounded by its latest complete snapshot, ignoring later or torn frames; its end time and mode-period end come from the last record of that prefix.
  An open run with no complete snapshot is not summarised and the refresh exits 5.
- Before any refresh work the evaluator checks run availability: with a running process it asks the control socket for the current active run identifier;
  with no process the most recent manifest must carry a closed marker and its lock must be acquirable. If the channel is unavailable while a process runs,
  or no readable current run exists, it writes no evidence record and exits 5.

When the run is readable and the cheap preconditions pass (a promotion gate is required for the target, the effective ceiling target is above the active mode and this mode period's attempt ledger has capacity; the state is flat and clean, with no halt flag, no operator stop and no freeze), the evaluator produces for the current mode period: `mode_period_summary` and `reconciliation_summary` from a closed run or the current active
run, and `replay_equality` from the current run. The refresh is append-only: a current-period record is valid only when its `source.runs` equals the actual
readable run manifests and its values equal a recomputation over included runs. When no valid record exists one new record is written; an existing record
is never edited; a failed record stays in the index and is never edited into a pass; an obsoleted record is superseded in the index by a new record. Other
evidence has its own producers: `test_suite` once per deployment or build by the repository verification command, `demo_acceptance` from the operator-run
opt-in harness, `provider_contract` from the operator's endpoint run, and `calibration` from the governance timer's calibration branch. A
precondition-failed evaluation reads no statistical block.

1. The current mode runs with the candidate software version and configuration and writes its log and derived records; the evaluator produces the period
  evidence of section 3 when its preconditions pass.
2. The governance timer runs the evaluate command, which runs the mode gate and the other governance branches, and runs the gate again after an evidence
  run completes. The gate reads the control-socket state and raw records, runs the independent verifier, applies sections 3 and 4, and writes one decision:
  `blocked` or `invalid` stops there and notifies; `pass` also writes the transition file and requests `begin_mode_transition`.
3. The application validates the transition once more, performs the planned stop and exits 10; the service manager restarts it; start-up Phase A validates
  the transition, Phase B appends `mode_changed(automatic_promotion, decision_id, evidence_ids)` and `session_started` in the target mode, updates the
  requested-mode pointer, removes the transition file, and runs the target mode's start-up reconciliation before new exposure.
4. A blocked gate requires no operator action unless the reason is an owner-only item (section 8), which sends an `owner_action_required` notification; the
  gate retries automatically when new evidence, budget, ceiling or flat-state conditions change. A hard stop lands in `simulated`; an operator or ceiling
  demotion lands at its target mode, and the ladder resumes there.

## 6. Start-up validation and mode selection

Start-up validation is one ordered sequence; its mode rules apply inside it and do not define a second order. Phase A reconstructs the log without
appending any session record and yields `last`: the `new_mode` of the last `mode_changed`, or the mode of `session_started` when no `mode_changed` follows
it, or `none` when the log is new. Phase B writes only after every validation step passes.

1. Reconstruct `last`. If a valid pending transition exists whose governance decision and state checks pass (an automatic promotion or any demotion), apply
  it as the target mode.
2. Otherwise start in `last`. If the requested-mode pointer is missing or lower than `last`, rebuild it from `last` with the corresponding source. If it is
  higher than `last` with no valid pending transition, exit status 3 with `pointer_ahead_of_log`, except when the log's last mode change is a durable
  demotion `mode_changed` whose `new_mode` equals `last`: then the higher pointer is a stale cache and is rebuilt from `last` without an event. Rewrites
  use a temporary file, file fsync, atomic rename and directory fsync.
3. If `last = none` (fresh data root), a resident-service start accepts only a configured run mode of `simulated`, with cause `startup`; a fresh start in an
  external-service mode exits status 3. A one-shot `offline` run uses its own offline data root and never joins the resident ladder.

**A start in a recorded mode never exits status 3 because of recoverable state.** The closed blocker set is `max_auto_mode_below_mode`,
`loss_budget_unset`, `loss_budget_exhausted`, `pending_accounting`, `role_missing`, `role_contradiction`, `transition_state_inconsistent` and
`demotion_pending`. The application starts in `last`, records `session_started.startup_blockers` (sorted ascending) for those that apply in the current
mode (`loss_budget_exhausted` only in `limited` or `full`, never in `simulated`), and blocks all new exposure while reduction, protection, repair, closing,
reconciliation and settlement continue. A recovery session re-emits the start-up reconciliation request, pending settlement requests and in-flight holds,
completes pending demotions and settlements, and clears blockers automatically when their conditions disappear. Only a failed configuration, credential,
TLS or external-service prerequisite, a corrupt log, `upgrade_requires_flat`, `pointer_ahead_of_log`, or an external state check that returns an inconsistent view across instances (`cross_account_state`) exits status 3.

**Demotion trigger (closed set).** A demotion trigger holds when the active mode is an external-service mode and any of: a single automatic stop record is present or
the cumulative-harm ceiling is exhausted; `max_auto_mode` puts the active mode above the effective ceiling target; an accepted operator demotion request targets a
lower mode and no later `mode_changed` has applied it; or the log holds a passing `mode_demotion` decision from `last` to a lower mode that is not
superseded and has no later matching `mode_changed`. A start in an external-service mode with a demotion trigger never allows new exposure: a valid pending demotion
transition is applied; without a transition, a flat and reconciled state follows CR-1; otherwise the start remains in `last` with new exposure blocked, writes `session_started` with `source = recovery`, `to_mode = last`, the matching `startup_blockers` and no `mode_changed` (row `CR-9`).

**Closed crash-recovery table.** `CR-1` a decision is written and the transition file is not; `CR-2` the transition file is written and the `halt_clear`,
planned stop or `begin_mode_transition` is not completed; `CR-3` `mode_changed` is written and `session_started` is not; `CR-4` the target
`session_started` is written and the manifest, pointer or deletion is not completed; `CR-5` the pointer is updated and the transition file is not deleted;
`CR-6` the transition file is deleted and target start-up reconciliation is not completed; `CR-9` a start in an external-service mode with a demotion trigger has no transition file and the state is not flat and reconciled: `session_started` is written in `last` with the demotion-trigger blocker and new exposure blocked; `CR-7` a pending promotion transition is invalid, expired or
mismatched, or its decision is not `pass`, while `last = from`; `CR-8` `last = to` with an automatic `mode_changed` that does not match the transition
decision, cause or target.

| Case | Start rule | Decision and transition | `mode_changed` at start | Pointer and cleanup |
|---|---|---|---|---|
| `last = none`, no transition, no pointer, run mode `simulated` | Fresh resident start in `simulated` | None | `startup`, previous `none`, new `simulated`, empty evidence; then `session_started` | Pointer written from the configured run mode, source `startup_default` |
| `last = none`, one-shot run mode `offline` | Offline one-shot start, no control socket | None | `startup`, previous `none`, new `offline`; exits 0 after its finite dataset | Not on the ladder; no pointer rule |
| `last` recorded, no transition, no demotion trigger | Same-mode new or recovery session in `last` | None | `startup`, previous `last`, new `last`, empty decision and evidence; then `session_started` | Missing or lower pointer rebuilt from `last`; startup blockers recorded |
| Pointer higher than `last`, no valid transition, last mode change not a durable demotion | Refused | None | None | Exit status 3 with `pointer_ahead_of_log` |
| Pointer higher than `last`, last mode change is a durable demotion with `new_mode = last` | Start in `last`; the higher pointer is stale and never applied | None | Same-mode start in `last` | Pointer rebuilt from `last` without an event |
| Valid pending transition, `last = from`, target `to` | Apply as a planned restart in `to`; a promotion needs `pass`, `verified` and an unexpired transition, a demotion needs `pass` and a current-state verifier and never expires; run id matches the open run; state flat and reconciled | The pending decision and transition; for a `hard_stop_<cause>` demotion a missing `halt_clear` is appended first when the stop rules require one (CR-2) | Cause `automatic_promotion` or `automatic_demotion`, previous `from`, new `to`, decision id, evidence ids (empty for demotion); then `session_started(source = recovery, to)` | Pointer updated to `to`, transition deleted after `session_started` is durable; start-up reconciliation follows |
| `last = from`, no transition file, a demotion trigger holds, state flat and reconciled (CR-1) | Start in `last` with new exposure blocked; write a fresh passing `mode_demotion`, transition file and applicable `halt_clear`, then planned stop exit 10 | One fresh `mode_demotion` and transition; an orphaned passing `mode_promotion` without a transition is not applied | None before the planned stop | After restart the valid-pending-transition row applies |
| `last = to`, session-opening automatic `mode_changed` matches the transition, no later `session_started` (CR-3) | Partially applied transition in `to` | Keep the decision | Keep the existing `mode_changed`; append `session_started(source = recovery, to)` and recovery effects | Pointer = `to`, delete transition; the automatic `mode_changed` is not duplicated |
| `last = to`, target `session_started` already exists (CR-4, CR-5) | Applied transition; same-mode recovery in `to` | None | Same-mode `mode_changed(startup, to, to)` and `session_started(recovery, to)`; no second automatic `mode_changed` | Repair or confirm pointer = `to`, delete any residual transition; start-up reconciliation follows |
| `last = to`, no transition, target `session_started` exists, target start-up reconciliation not complete (CR-6) | Recovery in `to`; new exposure waits for a clean reconciliation | None | Same-mode recovery `mode_changed(startup, to, to)` and `session_started(recovery, to)` | Re-emit the start-up reconciliation request; no transition |
| Pending promotion transition invalid, expired, mismatched or not `pass`, or state not flat while `last = from` (CR-7) | Promotion stays blocked; after removing the promotion transition the post-removal row applies | One blocked `mode_promotion` (`transition_invalid`, `transition_expired`, `state_not_flat` or `decision_invalid`); warnings; promotion transition removed | None before a planned stop when CR-1 applies; otherwise the same-mode `mode_changed` of the no-transition row | Flat and reconciled with a trigger still holding leads to CR-1; otherwise start in `last` with new exposure blocked while the trigger remains. A pending demotion transition is never rejected, expired or removed |
| `last = to` but the automatic `mode_changed` does not match the transition decision, cause or target (CR-8) | Fail-safe start in `to` with `transition_state_inconsistent` in the startup blockers; the transition is not applied; protection, reduction, closing, repair, reconciliation and settlement continue; new exposure blocked | None; critical `owner_action_required`; the gate does not evaluate while the blocker is present | Same-mode `mode_changed(startup, to, to)` with empty decision and evidence; then `session_started`; no automatic mode change | Pointer rebuilt from `last`; the blocker persists across restarts until a `mode_changed` from an external-service mode to `simulated`; when `last = simulated` the operator deletes the transition file and restarts; from an external-service mode the only repair is an operator lower-mode command to `simulated`, which overwrites the transition atomically after flat and reconciled state |

**Fail closed.** An unreadable, non-canonical pointer or a digest mismatch fails start-up with status 3 and writes nothing. A transition whose decision
cannot be validated is never applied. A failed start appends neither `mode_changed` nor `session_started`. An invalid decision changes no state.

| Mode | Start rule | Start-up checks and effects |
|---|---|---|
| `offline` | One-shot run with its own data root | No gate, no control socket; exits after its finite dataset; never on the ladder |
| `simulated` | From the pointer or a valid transition; a same-mode restart and a demotion into `simulated` need no gate decision | Requires the active content pointer for its targets, reading the first-install bootstrap path when missing; uses the simulator, the selected decision source and the chosen feed; no external execution checks, dedicated account check or timed cancel-all safeguard; start-up reconciliation is against simulator snapshots |
| `demo` | No separate mode-entry gate; a same-mode restart starts from the pointer; entry from `simulated` happens only through a validated `mode_promotion` transition | Full external-service start-up checks, including the content governance validity check; derives each enabled instance's protection role from its effective passing control check 18 record: entries carry the same role when roles agree, all omit it when no instance has a role, and differing values or a mix of present and omitted entries fail start-up closed before `session_started`; with no role the risk gate refuses new exposure; the operator runs the opt-in acceptance harness on first entry and after a change to the external-service mapping, build or external-service behaviour |
| `limited` | From the pointer or a valid transition | Starts with the `limited` limit block, the external account consistency check (a failure is a status-3 exit as in the closed list above, not a blocker) and the cumulative-harm ceiling checks; when a condition fails it still starts in the recorded mode with the matching startup blocker, blocks all new exposure and continues protection, repair, reduction and reconciliation until the blocker clears |
| `full` | From the pointer or a valid transition | Starts with the `full` limit block and the same startup-blocker rule; a pending transition's scope digest must match the current limit block, enabled instance set and effective configuration |

## 7. Mode invariants

| Invariant | Checkable form |
|---|---|
| Mode comes from the event log | The active mode is the `new_mode` of the last `mode_changed` event; no component derives it from configuration after start-up or from a command. The requested start mode is the pointer once a data root has a log; the configured run mode is read only for a fresh data root |
| Adapter separation | `offline` and `simulated` runs cannot construct the live execution adapter or read external-service credentials; external-service modes cannot construct the simulator |
| Decisions, not commands | Promotion and demotion are decided by the objective gate or the application rule and recorded as governance decisions; mode changes use only governance decisions and transitions. A demotion never needs a gate; a promotion needs a passing `mode_promotion` decision and a validated transition; a fresh `simulated` start and an `offline` one-shot run need none |
| Planned-stop restart | A mode change that changes the adapter set, every automatic promotion and every demotion is a planned-stop restart with exit code 10; no adapter is swapped in a running process |
| Legal path only | Order commands proceed from the core legalisation rules, and each effective mode change proceeds from a validated governance decision; a CR-8 same-mode start applies no transition and is not a mode change |
| Clean start before exposure | No exposure-increasing order is accepted before the start-up reconciliation is clean |
| Evidence binding | Evidence and the decision citing it are bound to the software version, build identity (`commit`, `binary_sha256`, `build_recipe_digest`, `compiler`), effective configuration digest (which excludes the run mode, owner settings and loss settings), instance set and ordered evidence set; a change to any of them or a verifier mismatch invalidates the decision. A single-run record carries that run's mode, start and end times and build fields; a period summary lists every period run with its own identity in `source.runs`, while only included runs contribute. A promotion refuses evidence whose source ended before the most recent demotion (or before the current period's entering `mode_changed` when none occurred) or whose source mode is not the step below the target |
| Real-money eligibility | A real-consequence promotion or recovery satisfies the cumulative-harm ceiling, `max_auto_mode`, the cooldown and fresh evidence; the return upwards starts from the resulting demotion mode and is step by step, with a hard stop landing in `simulated` and an operator or ceiling demotion landing at its target mode |

## 8. Where a person appears

Decisions on use, promotion, activation and recovery are made by pre-registered objective gates and recorded as governance decisions. Human involvement is
limited to three classes and the owner-only list below.

1. **One-time policy settings.** The owner settings file has five settings: `max_auto_mode`, `total_loss_budget_usd`, `adoption_strictness`, `study_alpha`
  and `adoption_monthly_assessment_spend_cap_usd`. Only `max_auto_mode` and `total_loss_budget_usd` must be set by the owner for the real-consequence
  modes (a project without monetary value sets its own cumulative-harm ceiling in that setting, section 1);
  an unset or non-positive ceiling forbids them, and the other defaults are usable out of the box. The owner writes them through one command
  that records an audit entry and a notification. Risk limits are configuration values; a risk-limit change changes the effective configuration digest and
  invalidates earlier gate decisions and evidence; every other threshold, guard, window, interval and budget is a project parameter.
2. **Optional interventions.** The operator may at any time use the kill switch, pause, a lower mode, content rollback, freeze and unfreeze automation,
  optional research start, stop or emergency stop, the manual decision command, and diagnostic reconciliation. A stop pressed by a person (pause, kill
  switch with operator cause, lower mode, a freeze or a manual rollback) is cleared only by the person; lower mode and manual rollback set the automation
  freeze until the operator's unfreeze command clears it; automation never clears a human stop.
3. **Only humans can provide.** Credentials, funds, accounts and sub-accounts, hosts, networks and deployment, demo credentials and measured demo records,
  real-endpoint provider contract records, the clean-room authoring and comparison process, and external account or hardware disaster recovery. After the
  human supplies the missing input, start-up validation and recovery checks run automatically and their result is recorded in the governance record.

| Stop, freeze or demotion | Triggered by | Cleared or released by |
|---|---|---|
| Pause | Operator command | Operator `resume`; an instance-scoped resume clears that instance's pause and no latch; a system-wide resume without the clear argument clears the pause only |
| Operator kill switch (latch, scope all) | Operator command | Operator `resume` with the clear argument, once a clean reconciliation completed after the trigger, protection is present for every open holding, no `anomaly`, a fresh state snapshot of the scope (balances too where the system holds value) and a valid mode; writes a `halt_recovery` decision; automation never clears it |
| Unattributed account item (latch) | Automatic detection | The owner removes or closes the item in the external-service interface; a fresh snapshot must show none, then the operator `resume` with the clear argument under the same preconditions; writes a `halt_recovery` decision |
| Automatic hard stop (daily loss, drawdown, protection unrepaired) | Automatic objective check | Automatic: zero is confirmed and the AUTO-CLEAR conditions of `07-safety-and-reliability.md` section 3 hold on an input event that can change them; then the automatic demotion to `simulated` and its `halt_clear`; re-entry only through the gate ladder (section 3) |
| Cumulative-harm ceiling exhausted | Automatic when spent reaches the ceiling | Only the owner raising `total_loss_budget_usd` (the reference design's field name) so spent is below the ceiling and no accounting is pending; the record and flag are omitted on entering `simulated` while the exhausted state persists; re-entry through the gate ladder from `simulated` |
| Operator demotion | Operator command; never needs a gate | The demotion is applied automatically once flat and reconciled; the freeze it sets remains until the operator unfreezes automation |
| Ceiling-lowered demotion | Owner lowering `max_auto_mode` below the active external-service mode | The demotion to the effective ceiling target is applied automatically under the wait rules; the freeze remains until the operator unfreezes automation |
| `freeze_automation` | Operator command; also set by an operator demotion, a ceiling-lowered demotion and a manual content rollback | Only the operator's unfreeze command |
| Manual content rollback | Operator, with qualifying monitor evidence | One-time; sets the automation freeze until the operator unfreezes |

**Owner-only items: handed back, never settled automatically.**

- An unattributed order or holding in the dedicated account: the system never touches it; the owner removes or closes it in the external-service interface and clears
  the latch after a fresh clean snapshot.
- A partially attributable order (ownership cannot be proven from data), and a flatten unconfirmed (zero cannot be certified while the external service does not
  confirm flat).
- Cumulative-harm ceiling exhausted: the tolerance for further harm belongs to the owner.
- Accounting still pending across a UTC day boundary with no external statement: one warning `owner_action_required` per UTC day, ending when accounting
  completes.
- A supplier that reports no usage data (the owner changes configuration or supplier), and a new threshold, data domain or governed object (a policy
  setting).
- Out-of-band log or host corruption: backup and restore are human operations.

## Example: a promotion from simulated mode to demo mode and a return down

This section is an example, not a rule. Setting: a single-account trading system on one venue. Its
five modes are `offline`, `simulated`, `demo`, `limited` and `full`; the reference design's own names
for the same steps are `backtest`, `paper`, `exchange_demo`, `small_live` and `live`, and in this
section the generic names are used throughout. The project keeps the reference defaults:
`promotion_to_demo_min_run_hours = 24`, `promotion_to_demo_min_closed_episodes = 10`,
`study_alpha = 0.05`, `auto_repromotion_cooldown_hours = 24`, `mode_gate_min_net_pnl_usd = 0` and
`mode_gate_min_profit_factor = 1.0`.

1. The session runs in `simulated` on the system clock. Its mode period opened at the `mode_changed`
   entering `simulated` (run `r-0412`, event 1), so `mode_period_id = r-0412:1`; a crash restart that
   night writes a same-mode `mode_changed(startup, simulated, simulated)` and does not end the period.
2. Once the 24-hour run minimum is reached and at least 10 qualified closed episodes exist, with
   configuration and binary unchanged, the evaluator writes `mode_period_summary`,
   `reconciliation_summary` and `replay_equality`, bound to the current build and configuration.
3. The timer runs the gate. The key `(r-0412:1, demo)` has no ledger line, so the first line freezes
   `alpha_budget = 0.05`. Attempt `k = 1` takes the first `N_1 = 10` qualified closed episodes with
   `alpha_1 = 0.05 / (1 * 2)`. Suppose `p` exceeds `alpha_1`: ledger line 1 and a `blocked`
   `mode_promotion` decision with the statistical fields follow, with `mode_change_blocked`.
4. Ten more qualified closed episodes arrive in the same period. Attempt `k = 2` takes the cumulative
   prefix of the first `N_2 = 20` episodes with `alpha_2 = 0.05 / (2 * 3)`. Suppose the lower bound is
   still below `T`: ledger line 2 and another `blocked` decision follow.
5. Ten more arrive, and attempt `k = 3` takes the first `N_3 = 30` episodes with
   `alpha_3 = 0.05 / (3 * 4)`, recorded as the canonical decimal string `"0.00416666666667"`. Suppose
   `p <= alpha_3`, the total exceeds `T = 0`, the profit factor is at least 1.0 and the drawdown is
   within the `demo` limit block. The gate writes a passing `mode_promotion` decision citing the fresh
   records and `mode-transition.json` with `expires_at = created_at + 1 hour`.
6. The running `simulated` process receives `begin_mode_transition`, re-validates the decision and the
   flat state, performs the planned stop and exits 10. The service manager restarts it; Phase A
   validates the transition, Phase B appends `mode_changed(automatic_promotion, decision_id,
   evidence_ids)` with `simulated -> demo` and then `session_started`. The application updates
   `requested_mode.json` to `demo`, deletes the transition file, and runs the `demo` start-up
   reconciliation before any new exposure.
7. The operator later runs the lower-mode command to `simulated`: the freeze is set, new exposure is
   blocked, working entry orders are cancelled, protection is kept and `demotion_pending` is recorded.
   Once flat with a clean reconciliation, the application writes `mode_demotion(operator_request)`,
   the transition file and the planned stop; the next start appends
   `mode_changed(automatic_demotion, decision_id, [], operator_request)` and `session_started` in
   `simulated`.
8. To climb back to `demo`, the owner first clears the freeze. The `simulated` runs now form a new
   mode period with its own ledger key, the 24-hour cooldown must elapse, and the gate needs fresh
   evidence whose `created_at` and summarised `ended_at` are strictly later than the demotion event;
   the earlier records cannot be reused.

## Parameters to set for your own project

| Parameter | What it controls | Set by | Reference default (example only) |
|---|---|---|---|
| `governance_timer_interval` | Tick interval of the governance timer that schedules gate evaluation and rounds the minimum gate interval | Owner | 900 s (example) |
| `mode_transition_expiry_seconds` | Lifetime of a mode transition file and its decision's `expires_at` for a promotion | Owner | 3600 (example) |
| Mode ladder | Which environment each of the five modes uses and the limits of each mode's block | Project design (the five names and their order are fixed by section 1) | Five modes: one offline one-shot mode outside the ladder and four ladder steps from `simulated` to `full` |
| Default `max_auto_mode` | Highest mode the automatic gate may promote to before the owner changes it | Owner setting | `demo` |
| Risk-limit block per mode | Exposure size, loss and drawdown caps applied in each mode | Configuration | One block per external-service mode; none in `offline` and `simulated` |
| Promotion run-hours minima | Minimum run hours per target mode (`promotion_to_*_min_run_hours`) | Project parameter table | 24, 72 and 168 hours for `demo`, `limited` and `full` |
| Promotion episode minima | Minimum qualified closed episodes per target; also the prefix step `N_step` | Project parameter table | 10, 20 and 30 episodes for `demo`, `limited` and `full` |
| Gate minimum total outcome | `mode_gate_min_net_pnl_usd`, the threshold `T` the lower bound must be above | Project parameter table | 0 |
| Gate minimum profit factor | `mode_gate_min_profit_factor` | Project parameter table | 1.0 |
| Alpha budget | `study_alpha`, frozen on the first ledger line of each mode period and target key | Owner setting or project default | 0.05 |
| Cooldown | `auto_repromotion_cooldown_hours`, time after a demotion before automatic re-promotion | Project parameter table | 24 hours |
| Cumulative-harm ceiling (`total_loss_budget_usd` in the reference design) | Cumulative allowance in the project's unit, consumed under the accounting rule of `07-safety-and-reliability.md` section 1; unset forbids the real-consequence modes | Owner setting, no default | No default; set explicitly |
| Gate evaluation interval | `mode_gate_eval_interval_minutes`, minimum time between gate decisions | Project parameter table | No reference default |
| Primary metric and accepted checks | The outcome metric, profit factor and drawdown the gate computes, and the acceptance conditions for each mode | Project design | The performance fields and acceptance records of section 3 |

## Checklist

- [ ] Promotion happens only through the objective gate against thresholds fixed before the evidence exists; no command, setting or flag promotes a run by
  hand.
- [ ] No per-attempt approval exists and no switch delays an automatic promotion until a person confirms it.
- [ ] The active mode is read from the last `mode_changed` event; configuration supplies a mode only for a fresh data root.
- [ ] The application is the only writer of `mode_changed`; a blocked or failed gate writes no `mode_changed`.
- [ ] `offline` is outside the ladder, never receives a transition and never promotes or demotes; promotion moves one step at a time and no step is
  skipped.
- [ ] Every mode change is a planned stop and restart through a validated transition; no adapter is swapped in a running process.
- [ ] Every promotion decision cites evidence bound to the software version, build identity, effective configuration digest, instance set and ordered
  evidence set.
- [ ] A promotion refuses evidence whose source ended before the most recent demotion or whose source mode is not the step below the target.
- [ ] Every summary or replay record is fresh, produced by a closed run or the confirmed prefix of the current active run, and every included run matches
  the current build and configuration.
- [ ] The gate uses the one-sided lower confidence bound with the cumulative-prefix attempt rule and the per-attempt threshold `alpha_k`; a favourable
  point estimate alone never passes.
- [ ] The attempt ledger is append-only, a key's `alpha_budget` is frozen on its first line, a precondition-blocked decision consumes no attempt index, and
  gate attempts never enter the look ledger or change a content-adoption alpha.
- [ ] A blocked gate writes one blocked decision with its reason and retries automatically without an operator action; no operator override exists for any
  block.
- [ ] The requested-mode file is treated as a repairable cache; the event log is authoritative, a promotion transition expires and a demotion transition
  never expires or is removed.
- [ ] At most one demotion is pending (priority hard stop, operator demotion, ceiling lowering; lower target survives); a hard stop lands in `simulated`
  and an operator or ceiling demotion lands at its target mode.
- [ ] Re-promotion after a demotion needs fresh evidence, the cooldown, the cumulative-harm ceiling conditions and a full gate evaluation, one step at a time.
- [ ] Start-up recovers a valid data root in its recorded mode with new exposure blocked instead of refusing it for a recoverable blocker; crash recovery never
  moves to a higher mode.
- [ ] A human-pressed stop is cleared only by a person; a freeze blocks automatic promotion and content adoption but never automatic demotion, hard stops,
  protection or rollback.
- [ ] Every owner-only item is handed back to the owner and is not settled by a rule.

## Common ways this goes wrong

### Promotion is made a manual approval command

What happens: the system waits for a person to run a promote command, or a command overrides the gate, so the ladder is climbed on judgement instead of
recorded evidence. Why: once a manual path exists it is used whenever the gate is inconvenient, and the record no longer states why the move was safe. Rule
that prevents it: promotion is a `mode_promotion` decision written only by the gate with a `verified` verifier result; there is no operator override and no
confirmation switch.

### A step is skipped

What happens: a system goes from `simulated` straight to `limited`, or a ceiling change jumps two steps, so evidence from one adapter set is used for a
mode whose adapters and limits it never exercised. Why: each step tests a different adapter set and limit block, and a period summary names one source
mode. Rule that prevents it: the gate requires the current mode to be exactly one step below the target and the evidence source to be that step; a ceiling
above the current mode allows no jump.

### The same evidence is reused after a demotion

What happens: a passing summary computed before a demotion is cited again to climb back, returning to a mode whose failure was just recorded. Why: the
demotion shows the measured conditions no longer hold, and the build or configuration may also have changed. Rule that prevents it: summary and replay
records must have `created_at` and summarised `ended_at` strictly later than the most recent demotion; the verifier rechecks this and the cooldown must
elapse.

### The gate looks only at the point estimate and not at the lower bound

What happens: a period with a good average but a wide spread passes, and a later period gives back more than the threshold. Why: a sample mean above the
threshold does not show the total is above it with any confidence. Rule that prevents it: a passing attempt needs the one-sided lower confidence bound at
`alpha_k`, the strict total above `T`, the profit factor minimum and the drawdown limit; `N_k < 2` fails.

### There is no rule for a system already above a ceiling it does not meet

What happens: an operator lowers the ceiling, or a budget is unset, while the system is already in a higher mode; start-up either refuses to run or keeps
operating as before. Why: the state is valid but no longer permitted, and nothing says what must happen on start-up. Rule that prevents it: a recorded
external-service mode always starts with the matching blocker (`max_auto_mode_below_mode`, `loss_budget_unset`, `loss_budget_exhausted`, `pending_accounting`) in
`startup_blockers` that blocks new exposure while protection, reduction, closing and reconciliation continue; the event or start-up triggers the
`ceiling_lowered` demotion, and the blocker clears when the active mode is no longer above the ceiling.

### The person who clears a human-pressed stop is not named

What happens: an operator stops the system, the hold is never lifted because no rule says who may lift it, or an automatic recovery clears it and the
system resumes while the person believes it is stopped. Why: a stop shared between automatic recovery and a human command has no defined owner of the
release. Rule that prevents it: a stop pressed by a person (pause, operator kill switch, lower mode, freeze, manual rollback) is cleared only by a person
through the named command; automatic recovery clears only the automatic stop record and transient halt flags; the table in section 8 names the trigger and
the clearer.

### A gate demands value measures from a system that holds no value

What happens: an adopting project whose external service holds no balance or position tries to fill the cumulative-harm ceiling,
limit-block, control-check or calibration evidence of section 3, and either invents figures with no meaning or leaves
the gate blocked for ever. Why: those rules were worked out by the reference design only for a system that holds value
at an external service, and the gate reads state fields whose unit such a project does not have. Rule that prevents
it: section 1's applicability paragraph names each such block and what replaces it; the project sets the cumulative
ceiling in its own unit, declares its own limits and additional outcome checks in its parameter table, and records the
choice in its design.
