# 02 Experience store: cards, retrieval and a bounded store
This article defines the experience store: cards and revisions, provenance and outcome labels, execution quality,
extraction, retrieval guards and ranking, the bounded store with retirement and compression, outcome signals,
environment statistics and the efficiency metric names.
The record skeleton belongs to `01-model-and-boundaries.md` section 5; canonical JSON, digests, data splits and statistics to `04-evidence-and-statistics.md` sections 1, 2, 3 and 5; the card policy and model scope to `03-governed-change.md` sections 1 and 6. The rules here come from a frozen design that has never been implemented or run (`01-model-and-boundaries.md` section 1).

## 1. Card identity, revisions and immutable fields
An episode is one bounded unit of activity with a recorded outcome that can be labelled. An experience card is the
stored record of one episode, created only from a closed episode that has an engine label record and a source decision
record.

| Rule | Value |
|---|---|
| `card_id` | `{source_episode_id}/card-{nn}`; `nn` a decimal sequence number with at least two digits, zero-padded (`card-01` ... `card-99`, `card-100`), assigned in the order of the episode's eligible steps when the extraction request is emitted, stable across revisions |
| `card_revision` | 1 at extraction; increases by one with each accepted compression (section 6.3) |
| Revision history | every revision is kept; a superseded revision is never deleted or overwritten |
| Key and source | keyed by `(card_id, card_revision)`; every card has a mandatory `source.run_id` (no seed card, no exception), kept unchanged by a compressed revision |

**What may change across revisions.** Only the narrative fields (`situation`, `outcome_note`, `lesson`, and the optional
`condensed` text) and derived fields (`card_revision`, `content_digest`, the compression call reference in
`source.compression_request_ids`) may change. Every provenance and outcome field in section 2 is immutable; no model
output can change a label, a side, an evidence weight or a score. A revision above 1 replaces the narrative object
`{situation, outcome_note, lesson}` with `{condensed}` and changes nothing else.

**Content digest.** The digest is the lowercase hexadecimal SHA-256 of the canonical JSON of the card record with its
`content_digest` field omitted; canonical JSON and the digest rule are defined once in `04-evidence-and-statistics.md`
section 1. Values copied from engine records enter the card as the exact canonical decimal strings carried by those
records and are never re-rounded; a field with no value is omitted, never written as `null`.

**Narrative fields.** The narrative is the only model-written part of a card: `situation`, `outcome_note` and `lesson`,
or `condensed` in a compressed revision, each one paragraph without line breaks, bounded by
`card_situation_max_chars`, `card_outcome_note_max_chars`, `card_lesson_max_chars` and `card_condensed_max_chars`.
Narrative fields have no program effect: labels, gates, rules and scores never read them, and rendered values come from
structured fields through the renderer of section 5.7. The remaining top-level fields are `source`, `labels`, `outcome`,
`decision` (applied values, never the raw model reply), `context_features` (section 5.5), `after_actions` (section 4),
`attribution` (section 2.3) and `narrative` (the object `{situation, outcome_note, lesson}`, or `{condensed}` from a
compressed revision). The only subfield of `source` that may change after extraction is
`source.compression_request_ids`.

## 2. Provenance labels and outcome labels
### 2.1 Provenance labels
Every card carries the labels below, copied from records, never from model output.

| Field | Value | Copied from |
|---|---|---|
| `source.episode_id`, `source.decision_record_id`, `source.step_index`, `source.step_id`, `source.run_id` | identifiers of the source episode, decision record, step, basis interval and run; `run_id` is retained so the run is referenced as permanent evidence | episode and decision records; session start record |
| `labels.source_mode` | one of `offline`, `simulated`, `demo`, `limited`, `full` | mode in force at the source decision |
| `labels.execution_source` | `simulated`, `demo` or `live` | execution source of the episode's recorded completions |
| `labels.instance_id`, `labels.partition_subject`, `labels.granularity` | instance, partition subject and base data granularity of the source decision | session start record; instance configuration |
| `labels.provider_kind`, `labels.endpoint_config_id`, `labels.requested_model`, `labels.returned_model` | provider kind, endpoint configuration identifier, requested model identifier and returned model identifier | source decision record |
| `labels.prompt_version`, `labels.schema_version`, `labels.knowledge_version` | version identifiers of the prompt, schema and knowledge content used | source decision record |
| `labels.card_policy_version`, `labels.card_policy_digest` | version identifier and document digest of the card policy in force at commit | core state from session start and content activation |
| `labels.decided_at`, `labels.episode_started_at`, `labels.episode_ended_at` | decision interval close time, episode start and episode end | step record; episode close record |
| `labels.dataset_split` | `train`, `validation` or `holdout` for a registered history dataset; absent outside the dataset modes | dataset manifest |
| `labels.uncertain` | the label block's own boolean (not a monitor flag) | label record |
| `labels.attribution_confidence` | `valid`, `limited` or `absent` (section 2.3) | derived from the source counterfactual review |
| `labels.execution_quality` | the execution quality block with `complete` (section 3); absent when the project has no execution layer | execution reports or simulator leg records |
| `labels.evidence_class` | the derived class of section 5.3 | derived at commit |
| `labels.model_identity` | the tuple `(provider_kind, endpoint_config_id, returned_model)`, the model-scope key (section 5.2) | derived from the fields above |

The `card_extracted` event carries the complete card record under `card` with `card_revision`, `content_digest` and
`slot_index`, so the kernel applies the guards and ranking of section 5 from the event alone. A provider response whose
returned model is missing, empty or not in the approved list for a live mode puts the decision on the hold path (`07-safety-and-reliability.md` section 8) and
produces no card: a card requires a complete model identity.
### 2.2 Outcome labels and side classification
Outcome labels are recorded facts of what happened after the decision, or judgements a person records under a rule
registered beforehand; the project's label rule fixes how they are obtained, and a model never writes them. A
judgement of a person serves a paired comparison only when the person judges the output of both arms under the
registered rule and does not know which arm produced which; a judgement of one historical output alone is not an
outcome the paired protocol can use (`01-model-and-boundaries.md` section 6). Where a label exists for only part of
the episodes (a sampled review, for example), the project registers the time steps it will not label as excluded
sub-ranges, each with a reason, in the protocol's `exclusions` field (`04-evidence-and-statistics.md` section 6);
which sub-ranges are excluded may depend only on recorded input, never on anything an arm produced. A
label rule that samples episodes rather than whole time steps cannot be registered this way. Outside
the excluded sub-ranges every episode of both arms must carry a label; a missing label falls
under the incomplete-required-data row of `04-evidence-and-statistics.md` section 7 and makes the verdict
`inconclusive`. The registered minimum blocks and minimum labelled episodes per arm apply as usual. A label record
belongs to one episode; its field set is owned by the engine's label rule.

| Item | Rule |
|---|---|
| `outcome.outcome_label` | the outcome class of the label record: one of the project's declared closed set of outcome classes, which contains `none` (the reference design has its own class names); distinct from the engine's multi-valued episode outcome token |
| `outcome.side` | `positive` when `outcome_value > 0`, `negative` when `outcome_value < 0`, `neutral` when `outcome_value` is 0 |
| Outcome block | `outcome_value` is the primary outcome measure and equals `gross_value - cost_value`; the block also carries the project's declared outcome fields (the reference design has an outcome class, its time step, favourable and adverse excursion values and their steps, a hold-to-exit value, an entry reference and a risk denominator). The project's label rule owns how they are computed; this guide owns only how they are used |
| Missing outcome | a label record with no `outcome_value` (including `outcome = none`) yields no extraction slot and no card |
### 2.3 Attribution confidence
Each card carries one confidence level derived from the source counterfactual record.

| Level | Condition |
|---|---|
| `valid` | counterfactual fields present and finite, episode outcome certain (`uncertain` false), and the step is the last applied decision of the episode |
| `limited` | counterfactual fields present and finite but `valid` not met: a later applied decision exists or the episode outcome is uncertain |
| `absent` | no counterfactual record exists for the step, or its fields are missing or non-finite |

The counterfactual fields are `hold_value`, `action_value`, `delta_value` and `steps` (a count of time steps), with `delta_value = action_value - hold_value`; `delta_value`
is a step-level signal and never the episode `outcome_value`.

| Use of `attribution.delta_value` | Rule |
|---|---|
| Side classification, ranking, quota selection, compression, retirement, outcome rate statistics | excluded |
| Evaluation record | reported only under the attribution diagnostic, grouped by confidence level; never pooled with `outcome_value` statistics |
| Card block rendering | rendered as `attribution.delta_value` with the fixed literals `attribution.delta_value_scope=step_counterfactual_not_episode_result` and `attribution.delta_value_additive=false`, and confidence from `labels.attribution_confidence` |
### Example: a trading experience card in a `simulated` session
This section is an example, not a rule. In a `simulated` session a trading system records that the model placed a stop entry
at 100 with a protective stop at 95 and a first target at 105; the episode closes at the first target on the third step
after the fill. The engine labels it `outcome_label` `tp`, `side` `positive` and `outcome_value` `1.2`, with `source_mode: simulated`, `execution_source: simulated`, `dataset_split: train` and `evidence_class: simulated_run`. A later decision modified the plan, so `attribution_confidence` is `limited`: the counterfactual
`delta_value` is rendered with its qualifier literals and never enters ranking or side classification. The narrative fields
hold the model's prose and no rule reads them.

## 3. Execution quality
**Applicability.** The shape of this block (a closed set of execution fields plus a `complete` rule) is a rule; the
rows below are the reference design's. The block exists for a project that carries out its decisions through an
execution layer: an external service or a simulator of one that records execution reports. A project without an
execution layer omits the block: `labels.execution_quality` is absent from its cards and no field replaces it. A
project with an execution layer declares its own closed field set, its risk denominator and its cost components
as part of its software version (the outcome block of section 2.2 and the cost model of section 5.4); a project
with no value at the external service declares its cost components as none or its own.

The execution quality block records what carrying out the episode's decisions cost relative to the values the decisions
named, in units of the project's declared risk denominator (the reference design uses the episode's initial risk, defined in its own risk rule) unless stated otherwise.

| Field | Meaning |
|---|---|
| `execution_source` | `simulated`, `demo` or `live` |
| `slippage_value` | signed sum over executed legs of the adverse deviation between the achieved value and the reference value the decision named for that leg, weighted by the leg quantity and divided by the episode's quantity times initial risk; positive when worse than the reference; for an exit with no named value the reference is the decision interval close |
| `fee_value` | total charges paid on the episode's executions divided by the same risk denominator |
| `carry_value` | signed sum of carry charges on the episode's open holding in the settlement currency divided by the same denominator; simulated never records a value; live and demo sum the episode window's bills in the matching end-of-episode snapshot |
| `carry_absent_reason` | present exactly when `carry_value` is absent: `not_modelled` for simulated; for live and demo one of `snapshot_missing`, `incomplete`, `currency_unconverted`, `no_matching_bills` |
| `completion_latency_ms` | submit time to first completion report for live and demo; 0 for simulated |
| `partial_completion_count` | execution reports that completed a positive quantity while leaving the action working; 0 for simulated |
| `unknown_outcome_count` | action intents that entered unknown outcome and were later resolved; 0 for simulated |
| `reconciliation_repair_count` | reconciliation repair entries applied to the episode's actions or holdings; 0 for simulated |
| `cost_model_version` | simulated only: the object `{version_id, digest}` of the cost model; absent for demo and live |
| `complete` | whether the block satisfies the completeness rule below |

**Presence and scale.** Every field is present except `carry_value` with `carry_absent_reason` (both omitted in the
pending settlement placeholder) and `cost_model_version` (simulated only). `slippage_value`, `fee_value` and `carry_value` are
canonical decimal strings computed in exact decimal rational arithmetic, rounded half to even to 6 fractional digits
with trailing zeros omitted, and copied unchanged into every record; latency and the counts are non-negative JSON
integers.

**Absence is recorded, never guessed.** No estimate, fabricated zero or carried-forward value is recorded: `carry_value`
stays absent with its reason. In live and demo, when the end-of-episode carry-charge snapshot has not arrived, the close
omits both carry-charge fields, stores a pending settlement entry and requests the snapshot; no extraction request is
emitted until finalisation, the pending entry is never dropped, and recovery re-requests its window. Simulated closes
are always complete with `not_modelled`.

**Simulated and realised blocks.** Simulated cards come from simulator leg records; live and demo cards from execution
reports, completions and the end-of-episode snapshot. A leg with no execution report is named in the reconciliation
record. Live-cost stress state is derived store state, not a card field (section 5.4).

**Completeness.** A live or demo block is complete when `slippage_value`, `fee_value` and `completion_latency_ms` are present, every
executed leg has an execution report or a reconciliation repair entry, and no unknown-outcome item is unresolved;
`carry_value` may be absent with its reason. Simulated blocks are always complete. An incomplete block keeps its fields,
carries `complete: false`, and takes the `realised_incomplete` evidence class.
### Example: execution quality in a trading system
This section is an example, not a rule. An episode enters 2 contracts of a contract-valued instrument whose contract
value is 10 base units, with initial risk 2.5 price units per contract. With `Q_filled_at_close = 2`, venue charges of
`1.60` and `1.696` give `fee_value = 3.296 / (2 * 10 * 2.5) = 0.06592`. For a leg of quantity `q_i` filled at `p_i` against
the reference `ref`, `leg_slippage_value = (1 / (Q_filled_at_close * initial_risk)) * s * sum_i(q_i * (p_i - ref))` with `s
= +1` for a buy and `-1` for a sell, and `slippage_value` sums the legs. A simulated card carries `cost_model_version` and
`carry_absent_reason: not_modelled`; a live card can carry `complete: false` when a leg lacks a report or an
unknown-outcome item remains.

## 4. Card extraction
### 4.1 Eligibility and slots
Extraction runs after an episode closes with a label record. The core determines eligible steps from the episode's step
records; each eligible step is one card slot in ascending step index order, numbered `card-01`, `card-02`, ... There is
no model choice over which steps become cards: every eligible step yields a slot.

| Case | Outcome |
|---|---|
| Episode closed with a label record carrying `outcome_value`, decision source `provider`, and a step whose applied action is one of the acting kinds of the decision schema | one slot for each such step |
| Episode without a label record, or without `outcome_value` | no slots, no card |
| Passive decision (the `hold` action) or an engine-generated step event | no slot |
| Instance with `decision_source` `scripted` or `recorded` | no slot, no card; such decisions carry no provider identity |
| Session carrying a study descriptor (`03-governed-change.md` section 2) | extraction and compression follow the descriptor's `card_extraction_enabled` and `card_compression_enabled` flags |
| Data of a `holdout` split, or a held-out evaluation arm | extraction disabled in the arm and refused over holdout data |
| Episode with a pending end-of-episode settlement | no slot before the settlement finalisation |

**Step records are the sole source of slot inputs.** At each applied decision the core captures one step record:
decision record identifier, step index, applied decision values, zone, bounded reason, flow effect, context features, a
bounded interval snapshot, the bounded action list after the decision, decision time and attribution. A slot carries
`card_id`, `card_revision` 1, `slot_index`, `step_index`, `step_id`, `decision_record_id`, `decision`, `zone`, `reason`
(bounded by `card_extraction_reason_max_chars`), `flow_effect`, `context_features`, `time steps` (at most `card_raw_steps`
intervals), `after_actions` (at most `card_after_max_items` items; when longer, the first and last halves plus a gap
item with the omitted count), `decided_at`, `attribution_confidence` and `attribution`. Step records are archived with
the run for later study statistics.
### 4.2 Call contract, validation and failure paths
- When an episode has at least one slot, the core emits `decision_requested` with `call_type` `card_extraction`,
  `subject_id` the episode identifier, the slot list and an input object `{episode, slots}` covering every non-narrative field of the card record
  (the narrative fields are the call's output); `input_digest` is a record-boundary derived field over its canonical JSON.
- The coordinator routes the call on the content channel (one worker, bounded queue independent of the acting path),
  builds the request, calls the configured provider, validates the reply against the project's extraction schema,
  computes each card's `content_digest`, assembles each revision-1 record from the request content plus the validated
  narrative fields, and returns them in one `decision_result` whose validated cards hold the complete records.
  Validation also checks that the `card_id` set equals the slot set with each card once and that each narrative field is
  within its cap.
- On a valid result the core checks the commit guards (event chain and digest consistency, partition membership,
  model-scope admission, holdout rejection), not the selection guards or ranking, and copies each record into one
  `card_extracted` effect per slot; the kernel reconstructs no card field. Positive and negative cards join the active
  catalogue with their stress state; neutral cards join the neutral catalogue (section 6.1).
- The content channel never occupies an acting worker and failures never enter the hold path; card calls never block the
  event loop. No data after the episode end, provider credentials, account balances or external action identifiers enter
  the input.

| Event or result | Effect |
|---|---|
| Valid `decision_result` | one `card_extracted` effect per slot; immutable afterwards except narrative revisions |
| `invalid` after `card_op_attempt_cap` attempts, `failed` or `timeout` | no card created; outcome and reason recorded on the result event and the content model call record; the episode record remains available for offline re-extraction |
| Repeated call with the same `(subject_id, call_type, input_digest)` | recorded as a duplicate and never applied twice |
| Unanswered request after a restart | re-issued with the same `decision_request_id`; a recorded result is never re-applied |

A `offline` run with the provider in the loop uses the same events and calls; bulk extraction may be scheduled after the
run, and a run does not finish before its pending card calls settle or are recorded as failed.

## 5. Retrieval and ranking
### 5.1 Function, inputs and purity
Card selection is a pure function of four inputs:

```
select_cards(state, card_policy, catalogue, reference_time) -> ordered card list
```

It reads only core state, the active card-policy version, the card catalogue and the reference time; no clock, file,
network or random source. The catalogue is the core's view of the store: the session-start snapshot with its digest,
plus additions, compression revisions and retirements received during the session, so selection stays a pure function
of the event stream and replay reproduces it. The output is an ordered list of `(card_id, card_revision,
content_digest)` entries, the exploration flag and `cards_omitted_budget`, recorded in the decision request and the
decision record. The reference time is the open time of the basis interval; only cards whose episode ended at or
before it are usable, and a missing reference time yields an empty selection with a recorded reason, never an unguarded
scan.
### 5.2 Mandatory guards
These guards are part of the function; they cannot be disabled by configuration or by a card policy, are applied in
order 1 to 5, and are followed by the embargo check. A card failing any guard or the embargo is excluded.

| Order | Guard | What it excludes | When it applies |
|---|---|---|---|
| 1 | Partition isolation | cards whose partition key and data granularity differ from the requesting instance's; another subject or granularity never enters the pool | always |
| 2 | Active status | retired and archived cards, and revisions not in the active catalogue | always |
| 3 | Time guard | cards whose episode ended after the reference time, and every card when the reference time is missing | always |
| 4 | Model scope | cards whose `model_identity` is not in the active model scope; excluded, not down-weighted | always |
| 5 | Holdout guard | any card whose `labels.dataset_split` is `holdout` | always |
| Embargo | positive embargo | cards whose episode ended after `reference_time - card_embargo_hours * 3600000` | when the active card policy sets a positive `card_embargo_hours`; never relaxes the time guard |

The active model scope is the `model_scope` of the active provider-configuration version: the approved model list
plus any previous model identities that version declares (`03-governed-change.md` section 6). The holdout guard reads the label only; evaluation arms enforce it on a frozen
snapshot with extraction disabled (`04-evidence-and-statistics.md` section 2).
### 5.3 Evidence classes, weights and the dual loop
Two loops feed one store: the `offline` loop (a batch run with the provider in the loop over past data, or the study
runner) produces simulated cards with the simulator `cost_model_version`, many episodes per run; the resident loop (`simulated`,
`demo`, `limited` and `full` sessions) produces simulated cards for `simulated` and realised cards for `demo`,
`limited` and `full`, one episode at a time. They merge by evidence class, a calibration factor and a cost stress test, all computed from records.

These five classes, the calibration factor and the cost stress test are the reference design's, worked out for a
project with an execution layer and a reference model. A project without either declares its own closed evidence-class
list, the recorded fields that derive each class and one weight parameter per class, in its parameter table; a project
with an execution layer but no reference model uses the classes without the calibration factor and the cost stress test.

| Evidence class | Condition | Weight parameter |
|---|---|---|
| `full_realised` | source mode in {`limited`, `full`}, execution source `live`, `complete` true | `evidence_weight_full` |
| `demo_realised` | source mode `demo`, execution source `demo`, `complete` true | `evidence_weight_demo` |
| `realised_incomplete` | execution source in {`demo`, `live`}, `complete` false | `evidence_weight_realised_incomplete` |
| `simulated_run` | source mode `simulated`, execution source `simulated` | `evidence_weight_simulated_run` |
| `offline_simulated` | source mode `offline`, execution source `simulated` | `evidence_weight_offline_simulated` |
### 5.4 Calibration factor and cost stress
Applicable where the project has a reference model that estimates a cost or outcome from recorded real outcomes (the
reference design's simulator cost model). A project without such a model produces no calibration record, gives
every simulated card the fixed multiplier `uncalibrated_weight_factor`, and runs no cost stress retirement.
For a simulated card the class weight is multiplied by the **calibration factor**: 1 when the card's partition has a
current passing calibration record whose `cost_model_version` equals the card's, and `uncalibrated_weight_factor`
otherwise. A simulated card whose derived stress state has `stress_verdict` `invalidated` is not retrievable and is
retired (section 6.2).

**Calibration record.** Written by a registered calibration study (`cal-nnnnnn`), it records the partition, the
`cost_model_version` object `{version_id, digest}`, the matched window and counts, the component means and relative
deviations for `slippage_value`, `fee_value` and `total_cost_value`, the parameters, the verdict (`within` or `exceeds`) and its
digest. It is issued only when `matched_event_count >= calibration_min_matched` and
`matched_episode_count >= calibration_min_samples`; otherwise the study records an inconclusive verdict and no record
exists. `relative_deviation = (realised_mean - simulated_mean) / simulated_mean`; `total_cost_value` sums the recorded cost components; `matched_event_count` counts matched executed units and `matched_episode_count` matched episodes. A component passes when `simulated_mean > 0` and `abs(relative_deviation) <= calibration_tolerance_ratio`, or both means are 0; a zero simulated mean with a non-zero realised mean fails. The verdict is `within` when all three
components pass and `exceeds` otherwise.

**Current record.** A record is current for a partition when its `cost_model_version` equals the active cost version of
an enabled instance, and it applies only to simulated cards whose own `cost_model_version` equals the record's. It
reaches the core as a `calibration_recorded` input event; the kernel keeps the latest record per partition and version
(largest `created_at`). A current passing record gives the factor 1; a current `exceeds` record retires matching
simulated cards with reason `calibration`, and the partition restarts from newly extracted cards at the uncalibrated
factor until a new passing record is current.

**Cost stress.** Derived store state: each active simulated card keeps `{stress_cost_value, stress_outcome_value, stress_verdict,
calibration_id}` in catalogue metadata, not in the card record or `content_digest`. With a matching current record,
`stress_cost_value` is its `components.total_cost_value.realised_mean` and `calibration_id` its identifier; otherwise
`stress_cost_value = stress_cost_multiplier * (slippage_value + fee_value)` with `calibration_id` absent. `stress_outcome_value = gross_value
- stress_cost_value`. The verdict is `not_applicable` when `outcome_value` is zero, `invalidated` when `outcome_value` is non-zero and
`stress_outcome_value` is zero or has the opposite sign, and `survives` otherwise. It is computed at commit, initialised at
session start, recomputed on each `calibration_recorded` event; `invalidated` removes the card from the active
catalogue at once and emits `card_retired(cost_stress)`, and where both reasons apply, the reason is `calibration`.
### 5.5 Features and similarity
`features(context)` is pure and deterministic and returns a fixed flat map of canonical decimal strings rounded half
to even to 6 fractional digits without trailing zeros; an absent block or field contributes no keys, a non-finite value
is dropped, and there are no string, boolean or event entries. It is the single definition used by card rendering,
similarity and environment statistics.

`similarity(query, candidate)` compares each key of the query: a missing key scores 0 and two numeric values score
`max(0, 1 - |query - candidate| / scale)`, with a `similarity_scale_*` parameter per key. A section is the prefix before
a key's first dot; a section score is the mean over the query's keys in it; the overall similarity is the mean over
sections where the query has a key; an empty query scores 0. Arithmetic is exact decimal rational, rounded half to even
only where stated. The structure of the feature-key table is part of the adopting project's software version: a closed list of keys,
each with a section prefix (the text before its first dot) and one bucket scheme for the environment statistics of
section 7.2. The value of each `similarity_scale_<key>` is a `card_policy` parameter (the parameter table and
`05-auto-research.md` section 4.3). No feature key exists outside that table. The reference design's keys
name its own domain features and are not reproduced here.
### 5.6 Ranking, quotas and exploration
```
score = similarity(query, card.context_features)
      * evidence_weight(card)
      * recency_weight(card, reference_time)
      * model_weight(card)
```

`evidence_weight(card)` is the class weight times the calibration factor for simulated cards. `recency_weight =
2^(-age_hours / recency_half_life_hours)` with `age_hours = (reference_time - episode_ended_at) / 3600000` (all times are
integer milliseconds), computed by the implementation's fixed documented decimal exponential to at least 12
significant digits and rounded half to even to 9 decimals, so two conforming implementations agree. `model_weight` is
`model_match_weight_cross_model` for a card whose `model_identity` is in the active model scope but not in the active
approved model list, else 1. Scores are rounded to 9 decimal places before comparison.

Candidates are ordered by: `score` descending; evidence tier descending (`full_realised`, `demo_realised`,
`realised_incomplete`, `simulated_run`, `offline_simulated`); `|outcome_value|` descending; `labels.episode_ended_at`
descending; `card_id` ascending; revision descending. The positive side takes the first `cards_per_side` candidates of
side `positive`, the negative side the first `cards_per_side` of side `negative`; neutral cards are never selected.
Output order is the positive list then the negative list; `attribution.delta_value` is not a ranking key.

| Quota or bound | Structure | What it bounds |
|---|---|---|
| `cards_per_side` | per side per request | cards selected from each side |
| `card_section_budget_tokens` | per request | cumulative estimated tokens of the rendered card blocks |
| `cards_omitted_budget` | reported count, not a parameter | cards omitted for the token budget |
| `exploration_period` | every Nth eligible request; 0 disables | how often exploration replaces one selected card |
| `partition_narrative_budget_chars` | per partition | narrative characters above which compression is requested (section 6.3) |

**Exploration.** The effective period is the active `exploration_period`, except that a study descriptor overrides it.
A request uses the variant when the period is greater than 0 and `decision_request_seq mod exploration_period = 0`
(after the counter increment). `decision_request_seq` is per instance, one-based, counting every decision request
emitted for the instance in the session; an eligible request is one that carries a card section (a plan or decide call,
never a content call). The variant takes the side with more selected cards (tie: `positive`); if that side has
no selected card or no unselected eligible candidate, the request is unmodified and `exploration` is false; otherwise
it removes the lowest-ranked selected card of that side, appends the highest-ranked unselected eligible candidate at the
end of that side's list, keeps at most `cards_per_side`, and sets `exploration` true. The request records
`selected_cards`, `exploration`, and, when true, `exploration_removed` and `exploration_added` (`{card_id,
card_revision, content_digest}`). The swap is the only difference from the baseline with exploration off; evaluation
protocols set the period to 0 in both arms.
### 5.7 Card rendering contract and length cap
`render_card(card, stress_state, render_version)` is a pure function returning the body lines of a card block;
`render_card_block(card, stress_state, render_version, index)` returns the two header lines and the body, `index` being
the 1-based rank in selected order. Prompt builder and selector call the same functions and measure output with the
same token estimator. Template, line keys, value formats and test vectors are fixed in one place; `render_version`
increments when they change. Provider and model identifiers, version identifiers and earlier prompt text are not
rendered; the narrative appears as text lines only. Cards are appended in output order while the cumulative estimate
stays within `card_section_budget_tokens`; the first card that would exceed it and all later candidates are omitted and
counted in `cards_omitted_budget`. The decision record lists every card sent, the `exploration` flag,
`cards_omitted_budget` and the `card_policy_version`.
### Example: calibrating a simulated cost model against realised fills
This section is an example, not a rule. A trading system compares realised fills from demo, small-live and live runs
with a replay of the same episodes through the current simulator. In a worked fixture with 10 matched episodes and 30
matched fill pairs and fixture values `calibration_tolerance_ratio = 0.2`, `calibration_min_matched = 30` and
`calibration_min_samples = 10` (examples, not defaults), the mean per-episode components in R are `realised_mean = 0.0240
/ 0.06592 / 0.08992` and `simulated_mean = 0.0200 / 0.06592 / 0.08592` for `slippage_value / fee_value / total_cost_value`; the
relative deviations `0.200000`, `0.000000` and `0.046555` are all at most `0.20`, so the verdict is `within`. A realised
slippage mean of `0.0250` would give `0.250000` and verdict `exceeds`. Funding is never compared (the simulated side is
always absent with `not_modelled`) and never treated as zero.

## 6. Bounded store, retirement and compression
### 6.1 Store structure and bounds
The store is partitioned by `(partition_subject, granularity)`. Each partition holds its active cards, the neutral list, the
revision history and the archive of retired cards; the core's catalogue holds the selection metadata, including the
derived stress state. One directory per partition under the data root holds five files:

| File | Write mode | Content |
|---|---|---|
| `active.jsonl` | rewritten atomically | the latest revision of every active positive and negative card, sorted by `card_id` ascending |
| `neutral.jsonl` | rewritten atomically | every neutral card (latest revision), sorted by `card_id` ascending |
| `revisions.jsonl` | append-only | one line per committed revision, in commit order: `{card_id, card_revision, content_digest, card, event_seq, at}` |
| `retired.jsonl` | append-only | one line per retirement: `{card_id, card_revision, reason, retired_at, retired_seq}` |
| `store_meta.json` | rewritten atomically | `{format_version: 1, snapshot_seq, active_digest, neutral_digest}` |

Rewritten files use a temporary file, flush, fsync and rename. The event loop is the only writer; the store is derived
from the event stream and rebuildable from the event log. A duplicate commit of `(card_id, card_revision)` with the same
digest is a no-op; the same key with a different digest is an integrity error, refused at start-up. At start-up the
application gives the active latest revisions (positive and negative only; neutral, older revisions and the retired
archive excluded) as the session-start catalogue with its digest; an absent store yields an empty catalogue and a
digest-mismatched store fails start-up. The core validates records and digests and never reads a store file. If loaded
records do not match the replayed log, the store is rebuilt from the log; a record missing after a crash is rebuilt and
fsynced. One session holds the data root's lock; study arms use their own data roots.

**Neutral cards** are written to `neutral.jsonl`, never `active.jsonl`. They are not in the active catalogue, are never
retrieved or selected, are excluded from `active_side_cap`, from the narrative total `T` of section 6.3 and from
compression, carry no stress metadata, and are bounded by `neutral_cap`. The core keeps a neutral catalogue entry
`{partition, card_id, card_revision, content_digest, episode_ended_at}` per neutral card, sorted by partition and
`card_id`; on overflow the oldest entries by `episode_ended_at`, then `card_id`, are retired with reason `cap_eviction`.

**Snapshot for evaluations.** The snapshot tool selects from the revision and retirement history the cards active at a
cutoff: a card is included only when its latest revision at or before the cutoff is positive or negative (neutral
excluded), no retirement at or before the cutoff names that revision, and the source episode did not end after the
holdout start; a calibration record is included only when its sample window ends at or before the cutoff. The snapshot
holds `{cards, calibrations}` with two digests, `card_catalogue_digest` over the cards array and `card_snapshot_digest`
over `{cards, calibrations}`. Evaluation arms load the same snapshot as their starting catalogue and calibration state;
the isolation record recomputes both digests from each arm and requires equality; the harness verifies that every
retrieved card is in the snapshot and no `card_extracted` effect occurred. Data splits and holdout isolation are owned
by `04-evidence-and-statistics.md` section 2.

Bounds per partition: `active_side_cap` (hard maximum of active cards on one side; an exceeding commit retires cards by
section 6.2), `neutral_cap` (maximum of neutral cards; oldest by `episode_ended_at`, then `card_id`, retired first),
`partition_narrative_budget_chars` (narrative characters of active cards above which compression is requested) and
`cards_per_side` (query quota per side, section 5.6). Selection cost grows only with the bounded active pool; the store
never scans the archive.
### 6.2 Retirement
Retirement removes a card from the active catalogue. The card and all its revisions remain in the partition archive
(`revisions.jsonl` and `retired.jsonl`); retirement is never decided by a model. The core emits one `card_retired` effect
per retirement with `card_id`, `card_revision` and the reason.

| Reason | Rule |
|---|---|
| `cap_eviction` | on a commit exceeding `active_side_cap`, cards on that side are retired in ascending retention key; a neutral list exceeding `neutral_cap` retires its oldest (ascending `episode_ended_at`, then `card_id`). Retention key: class weight * calibration factor * `recency_weight` at commit time, then `abs(outcome_value)`, then `episode_ended_at`, then `card_id`; the class weight is the evidence weight without the calibration factor, which the full evidence weight already includes |
| `cost_stress` | a simulated card marked `invalidated` by cost stress is retired at once, including on a calibration recomputation |
| `calibration` | a calibration record with verdict `exceeds` retires the simulated cards of the partition whose `cost_model_version` equals the record's; where both `cost_stress` and `calibration` apply, the reason is `calibration` |
### 6.3 Compression
Compression is a per-card content call that rewrites a card's narrative into a shorter form. It never selects which
cards survive: model-chosen retention would let the decision model curate its own experience. Survival is decided only
by deterministic retirement.

For a card's current revision, `narrative_chars(card)` is the sum of the Unicode code point lengths of `situation`,
`outcome_note` and `lesson`, or the length of `condensed` when present; the partition total `T` sums `narrative_chars`
over the active cards. `schedule_compression` runs after any card commit or retirement in the partition and whenever a
compression request resolves.

| Step | Rule |
|---|---|
| Owner instance | compression is partition-scoped and owned by the configured instance with the lowest `instance_id` in UTF-8 byte order; only that instance opens and runs a cycle |
| Pending request | while the owner's content request is pending, scheduling does nothing and runs again when it resolves; at most one content call is in flight, and the queue is FIFO by the producing event's `event_seq`, then `instance_id`, then type with extraction before compression |
| Below budget | if `T <= partition_narrative_budget_chars`, the cycle closes and no request is emitted |
| Open cycle | otherwise candidates are the active cards not condensed at their current revision and not requested in this cycle, sorted by `narrative_chars` descending then `card_id` ascending; reduction `r(c) = narrative_chars(c) - card_condensed_max_chars`; candidates with `r(c) <= 0` are ignored |
| No candidate | if no candidate has `r(c) > 0`, the cycle closes with `T` above the budget and no request |
| Request | otherwise one `decision_requested` effect with `call_type` `card_compression` for the first card of the sorted list, one card per call, `subject_id` `{card_id}@{source_card_revision}`; the next candidate waits for this result |
| Cycle close | a cycle closes when `T <= partition_narrative_budget_chars`, no candidate has a positive reduction, or every such candidate has been requested once; it reopens only at the next new-card commit or retirement. A compressed revision updates the card and `T` in place and does not reopen the cycle or reset the requested set, so a card is compressed at most once per cycle |
| Failed result | a failed or stale result leaves the card unchanged and ends that request; the next scheduling call takes the next candidate |

**Call contract and commit.** The request content carries the card's immutable structured summary (`card_id`,
`card_revision`, `content_digest`, `side`, `evidence_class`, `outcome_value`, `outcome_class`, `outcome_class_step`, `max_favourable_value`, `max_adverse_value`,
`max_favourable_step`, `hold_to_time_value`, `uncertain`, `attribution_confidence`, `decision`, the complete `execution_quality` block)
and its current `narrative`. The coordinator reads the card store by `(card_id, card_revision, content_digest)`,
verifies the digest, and composes the new revision with the validated `condensed` text. Output: `{"condensed": string,
"reason": string}`; `condensed` is one paragraph within `card_condensed_max_chars`, and `reason` within
`card_compression_reason_max_chars` states what was kept and dropped. Validation is the schema, the length caps and the
source revision check.

A valid result carries `{source_card_revision, condensed, reason, content_digest}`. The core verifies the source
revision and digest, records revision `source + 1` with narrative `{condensed}` and every structured field identical,
appends the request identifier to `source.compression_request_ids` and recomputes `content_digest`. A result for a card
since retired or revised is recorded stale. On `invalid` after the attempt cap, `failed` or `timeout`, the card keeps
its revision and the failure is recorded on the content model call record; `T` stays above the budget and the
decision-time budget of section 5.7 still bounds the prompt.

A compression revision replaces `narrative` with `{condensed}` (removing `situation`, `outcome_note` and `lesson`), sets
`card_revision` to `source_card_revision + 1`, recomputes `content_digest` over the new complete record, and appends the
request identifier to `source.compression_request_ids`. Every provenance field, outcome field, decision, context
features, after actions and attribution stays unchanged and immutable.

**Records.** Each call writes a content model call record under its request identifier with call type
`card_compression`, the source `card_revision`, the raw output digest, the validated output and the reason; the new
revision lists the compression request identifiers. Compression inputs, outputs and reasons are recorded in full and
replayable.

## 7. Outcome signals and environment statistics
### 7.1 Consumers of each label
| Field | Consumers |
|---|---|
| `outcome_value`, `gross_value`, `cost_value`, `outcome` | side classification, ranking tie-break, evaluation primary and guard metrics, environment statistics, card rendering |
| `outcome_class`, `outcome_class_step` | label diagnostics `outcome_class_share` and `mean_outcome_class_step`, card rendering |
| `max_favourable_value`, `max_adverse_value`, `max_favourable_step` | label diagnostics `mean_max_favourable_value`, `mean_max_adverse_value` and `mean_max_favourable_step`, extraction input, card rendering |
| `hold_to_time_value` | label diagnostic `mean_hold_to_time_value` as the hold reference, extraction input |
| `entry`, `risk` | outcome measure computation and traceability, extraction input |
| `uncertain` | card flag and rendering, attribution confidence, separation in evaluation (section 7.3) |
| `attribution.delta_value` and related fields | card rendering with qualifier and confidence, attribution diagnostic only (section 2.3, section 7.3) |
| `flow_effect` | extraction input copied from the decision record into the slot and rendered in the extraction suffix; audit only, never stored on the card record and never scored |
### 7.2 Environment statistics
Environment statistics come from episode records, not from compressed cards. Four rules are fixed: dimensions come from
the same feature function used by similarity; the data-granularity identifier has one canonical spelling; a missing
value forms its own `missing` bucket instead of being dropped; and records are deduplicated by `episode_id`, which is
mandatory.

A closed episode with a label record and `outcome_value` present is a labelled episode; any closed episode without `outcome_value`
is counted in `no_outcome_count` and excluded from `count`, `win_rate` and `mean_outcome`. The context is the entry decision
step's `context_features`; the grouping column `action` is that step's decision action (`no_entry` when there is none);
the grouping column `decision_side` is the decision's declared direction (`none` when there is none; the project's
decision schema fixes its values); the dimension `outcome_side` groups by the outcome side derived from `outcome_value`. A closed episode with no entry decision is grouped under its partition with
`action` `no_entry`, `decision_side` `none`, `uncertain` from the close record and `evidence_class` bucket `missing`; every
feature dimension uses bucket `missing`; it increments `no_outcome_count` only. A labelled episode whose entry decision
record is missing is a record-integrity error: the command exits 2 and writes no record.

| Dimension group | Bucket scheme |
|---|---|
| signed feature | `negative` when `value < -stats_sign_flat_epsilon`, `flat` when `abs(value) <= stats_sign_flat_epsilon`, `positive` otherwise |
| bounded ratio feature | `low` when `value < stats_magnitude_low_edge`, `mid` when `stats_magnitude_low_edge <= value < stats_magnitude_high_edge`, `high` otherwise |
| magnitude feature | `low`, `mid`, `high` with the same half-open intervals |
| `outcome_side` | outcome side derived from `outcome_value`: `positive`, `negative` or `neutral` |
| `uncertain` (`true`, `false`), `evidence_class` | the recorded value (`evidence_class` is `missing` for a no-entry episode) |
| absent feature key | `missing` |

**Data source and output.** The statistics read the run's episode records, decision records, step records and
session-start record; the partition comes from the instance configuration, the source mode and execution source from the
episode record, the evidence class from section 5.3, and `uncertain` from the label record. Rows are grouped by
partition, evidence class, `action`, `decision_side`, `outcome_side`, dimension and value, with `count` (labelled episodes in the group),
`no_outcome_count`, `win_rate` (labelled episodes with `outcome_value > 0` divided by `count`, 0 when `count` is 0) and
`mean_outcome` (mean `outcome_value` over labelled episodes, 0 when `count` is 0); the unit (episodes) is always stated. The
statistics are written as an evidence record of kind `environment_statistics` with body `{format_version: 1, rows:
[...]}`, sorted in UTF-8 byte order by partition, evidence class, action, decision_side, outcome_side, dimension and value. The record is
informational: not decision evidence, never cited in `evidence_ids`, consumed only by descriptive reporting; the
`environment_slice` diagnostic uses the same grouping.
### 7.3 Separation of uncertain outcomes and attribution
Uncertain episodes stay in the primary metric and all guards; the evaluation record additionally reports
`diagnostics.uncertain_slice`, and `uncertain_share` is one of the four required guards. The attribution diagnostic
reports `delta_value` by confidence level only, separate from every `outcome_value` metric; an uncertain outcome is never treated
as certain and attribution is never pooled with outcome statistics.

## 8. Efficiency measurement
The names and meanings below are defined here; the primary metric, its statistics, guards and the look ledger are owned
by `04-evidence-and-statistics.md` sections 3 and 5.

- `primary metric`: for a paired protocol `P`, the mean over its `N` blocks of the paired block difference between arm B and arm A; a block value is the sum of `outcome_value` of the labelled episodes assigned to the block.
- `self_evolving_efficiency(P)`: the primary metric with arm A the control (retrieval disabled: no card section in the prompt) and arm B the treatment (active card policy and frozen card catalogue snapshot), same prompt, knowledge and model on the same holdout blocks.
- `governed_change_uplift(P)`: the primary metric with arm A the active baseline version and arm B the candidate version of a governed change (`04-evidence-and-statistics.md` section 3).

Self-evolving efficiency is always reported as a paired difference against its control with its interval; a single-arm result is never quoted as efficiency. A result concerns only the registered holdout and protocol; live performance is observational, never a controlled uplift or a claim about future results.

**Card extraction report and diagnostics.** Card-level diagnostics are not computed in a holdout evaluation record,
because both arms run with extraction and compression disabled. A separate extraction-health `offline` run on the `train`
split with extraction enabled records a `card_extraction_report` evidence record holding `cards_extracted`,
`eligible_slots`, `extraction_yield`, mean `narrative_chars` and compression counts; the evaluation record's
`diagnostics.card_extraction_report_id` cites it.

The evaluation record's `diagnostics` holds descriptive values that never change the verdict: `labels` (`outcome_class_share`
by `outcome_class`, `mean_outcome_class_step`, `mean_max_favourable_value`, `mean_max_adverse_value`, `mean_max_favourable_step`, `mean_hold_to_time_value`), `uncertain_slice`
(primary difference and per-arm mean `outcome_value` for uncertain episodes), `attribution` (delta outcome value grouped by confidence
level, never pooled), `environment_slice` (candidate-arm count and paired difference per environment bucket, descriptive
only) and `card_extraction_report_id`. In these diagnostics a share is a count divided by the number of labelled episodes, a mean is
the arithmetic mean of its field over the labelled episodes, and `extraction_yield` is `cards_extracted` divided by
`eligible_slots` (0 when there are none).

The metrics read closed episode records with labels (block sums of `outcome_value`, episode counts, the uncertain flag),
decision records (the cards sent, the exploration flag, the card policy version), session start and content activation
records (versions, digests, parameters, provider), the card extraction report and the evaluation record; their formats
and recomputation rules are owned by `04-evidence-and-statistics.md`.

## Parameters to set for your own project
All parameters below belong to the `card_policy` document: the project owner sets them at first install, and afterwards
each change follows the governed change flow of `03-governed-change.md` section 4. The reference defaults are examples,
not rules or measured optima.

| Parameter | What it controls | Set by | Reference default (example) |
|---|---|---|---|
| `card_raw_steps` | maximum closed time steps in the extraction input | owner, then `card_policy` | 8 |
| `card_after_max_items` | maximum action items after the decision in extraction input and card record | owner, then `card_policy` | 10 |
| `card_extraction_reason_max_chars` | character cap on the reason text in extraction input | owner, then `card_policy` | 600 |
| `card_op_attempt_cap` | total content-call replies per call, including one correction reply (a failed reply may be re-sent once with a correction block) | owner, then `card_policy` | 2 |
| `card_situation_max_chars`, `card_outcome_note_max_chars`, `card_lesson_max_chars` | character caps on the three narrative fields | owner, then `card_policy` | 400, 300, 320 |
| `card_condensed_max_chars` | character cap on a condensed narrative | owner, then `card_policy` | 320 |
| `card_compression_reason_max_chars` | character cap on the compression reason | owner, then `card_policy` | 160 |
| `cards_per_side` | query quota of cards selected from each side | owner, then `card_policy` | 10 |
| `card_section_budget_tokens` | token budget of the rendered card section | owner, then `card_policy` | 6000 |
| `exploration_period` | every Nth eligible request uses exploration; 0 disables | owner, then `card_policy` | 20 |
| `card_embargo_hours` | positive embargo that tightens the time guard | owner, then `card_policy` | 0 |
| `recency_half_life_hours` | time-decay half-life of the recency weight | owner, then `card_policy` | 720 |
| `model_match_weight_cross_model` | weight of a card whose model is in the active model scope but not in the approved model list | owner, then `card_policy` | 0.5 |
| `evidence_weight_full`, `evidence_weight_demo`, `evidence_weight_realised_incomplete`, `evidence_weight_simulated_run`, `evidence_weight_offline_simulated` | class weights of the five evidence classes, in that order | owner, then `card_policy` | 1.0, 0.8, 0.9, 0.6, 0.4 |
| `uncalibrated_weight_factor` | multiplier of simulated cards without a current passing calibration record | owner, then `card_policy` | 0.5 |
| `stress_cost_multiplier` | multiplier of simulated cost in the cost stress without a matching record | owner, then `card_policy` | 2.0 |
| `calibration_tolerance_ratio` | pass threshold of the realised-to-simulated relative deviation | owner, then `card_policy` | 0.20 |
| `calibration_min_matched`, `calibration_min_samples` | minimum matched executed units and matched episodes before a calibration record is issued | owner, then `card_policy` | 200, 30 |
| `active_side_cap` | hard maximum of active cards on one side per partition | owner, then `card_policy` | 60 |
| `neutral_cap` | maximum of neutral cards per partition | owner, then `card_policy` | 20 |
| `partition_narrative_budget_chars` | narrative characters above which compression is requested | owner, then `card_policy` | 60000 |
| Similarity scales (`similarity_scale_<key>` per key, values only; the feature-key table structure belongs to the software version) | per-key scales of the similarity formula, one per feature key of the project's table | owner, then `card_policy` | One per key, chosen by the project |
| `stats_sign_flat_epsilon`, `stats_magnitude_low_edge`, `stats_magnitude_high_edge` | flat band of the sign scheme and lower and upper edges of the low/mid/high bucket schemes | owner, then `card_policy` | 0, 0.5, 2.0 |

## Checklist
- Each card has a `card_id` in the fixed form, a `card_revision` starting at 1, and every revision is retained.
- No model output changes a provenance field, an outcome field, a side, an evidence weight or a score; only narrative fields, the revision, digest and compression reference change.
- `content_digest` covers the canonical record without its digest field, and copied engine values are never re-rounded.
- Each provenance label is copied from a record or event, and `model_identity` is complete before a card is created.
- Outcome labels and side classification are computed by the engine, never written by a model.
- Attribution confidence is `valid`, `limited` or `absent`, and `attribution.delta_value` appears in no ranking, quota, compression, retirement or outcome statistic.
- The execution quality block records absence with a reason instead of zero and sets `complete` by the completeness rule.
- Extraction and compression are asynchronous content calls that never block the decision path, and their failures never enter the hold path.
- The five mandatory guards and the embargo are applied in order and cannot be disabled by configuration or card policy.
- A missing reference time yields an empty selection with a recorded reason, never a scan.
- Holdout cards are never candidates, extraction over holdout data is refused, and evaluation arms run on a frozen snapshot with extraction disabled.
- The store is bounded per partition and side, retirement is deterministic and never model-chosen, and retired cards stay in the archive.
- Compression rewrites only the narrative into `{condensed}`, records input, output and reason, and leaves every structured field immutable.
- Environment statistics use the fixed dimensions, a `missing` bucket and deduplication by `episode_id`, and are informational only.
- `self_evolving_efficiency` is reported only as a paired difference against its retrieval-disabled control, citing the card extraction report.

## Common ways this goes wrong
**Unbounded store.** The store grows with every episode and retrieval scans an ever larger pool, so selection and replay cost grow without limit. Per-side and per-partition caps plus deterministic retirement keep the active pool bounded; the store never scans the archive.

**Editing an active card in place.** A changed stored card destroys the link between a decision and the evidence it was shown with, and breaks digest checks. Every revision is kept, only narrative text may change, and `content_digest` covers every field.

**A missing or optional time guard.** A decision can retrieve a card whose episode had not ended yet, which is look-ahead. The time guard is mandatory and in fixed order; a missing reference time rejects retrieval instead of scanning.

**Letting narrative into computation.** Model prose enters a feature, ranking key, quota or verdict, and the model curates its own experience. Narrative is excluded from computed inputs and reaches a prompt only as rendered text lines.

**Treating an uncertain outcome as certain, or pooling attribution.** An uncertain label raises confidence in a result that does not support it, and attribution `delta_value` contaminates outcome statistics. Uncertain episodes stay in the primary metric with their own slice and guard; attribution is grouped by confidence level only.

**Writing zero or an estimate for an absent amount.** An absent `carry_value` recorded as zero hides a missing snapshot. Absent values stay absent with `carry_absent_reason`; an incomplete block carries `complete: false` and the `realised_incomplete` class.

**Extraction or compression on the decision path.** A slow or failing call blocks a decision or puts it on the hold path. Content calls use a separate channel with one worker and a bounded queue, and failures are recorded without entering the hold path.

**Compression deciding survival.** Asking a model which cards to keep lets the decision model curate its own experience. Survival is decided only by deterministic retirement; compression rewrites narrative only.
