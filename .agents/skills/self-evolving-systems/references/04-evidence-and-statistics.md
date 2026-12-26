# 04 Evidence and statistics

This article defines the evidence a governance decision may rest on: canonical JSON and digests, data splits, paired blocks, the primary metric and guards, online
error-rate control and the look ledger, the frozen protocol, independent verification, and what a result does not claim. It owns canonical JSON, digest, evaluation record,
frozen protocol, guard, holdout, independent verifier, look, look ledger, primary metric, screening, the three splits, alpha budget and discovery; proposals belong to
`03-governed-change.md`, research campaigns to `05-auto-research.md`, modes to `06-operating-modes-and-autonomy.md`, safety to `07-safety-and-reliability.md`. The rules here come from a frozen design that has never been implemented or run (`01-model-and-boundaries.md` section 1).

## 1. Record and digest contract

**Canonical JSON** is the single serialisation rule for every event payload, snapshot, derived record and digest. A record whose owning document fixes a key order uses that
order; otherwise object keys are in ascending UTF-8 byte order. Canonical JSON is UTF-8 without a byte-order mark and has:

- no insignificant whitespace;
- strings with minimal escaping: `\"` for quotation mark, `\\` for reverse solidus, `\b`, `\t`, `\n`, `\f` and `\r` for U+0008, U+0009, U+000A, U+000C and U+000D, the
  remaining control characters U+0000 to U+001F as lowercase `\u00xx`, and every other character as its UTF-8 bytes;
- JSON numbers as integers only: optional `-`, digits without leading zeros, `-0` written `0`; a JSON number never has a fractional part or an exponent;
- every non-integer value (an outcome value, amount, rate, ratio, indicator, feature or statistic) as a decimal string in canonical form: optional `-`, digits without
  leading zeros, an optional `.` followed by digits without trailing zeros, no exponent and no plus sign, zero written `"0"`, never `"-0"`, for example `"0"`, `"100"`,
  `"97.3333"`, `"-1.5"`;
- `true` or `false` for booleans; no `null`, an absent optional field omitted and an empty optional list written `[]`;
- enumerations as `snake_case` strings.

Computed non-integer values are rounded half to even to the precision fixed for their kind before encoding, and the canonical form carries no trailing fractional zeros (for
example `"0.61"` and `"12.5"`):

| Kind of computed value | Fractional digits |
|---|---|
| Recorded outcome values and amounts | 6 |
| Statistical means and bounds | 12 |
| Features | 6 |
| Ranking scores | 9 |
| Ratios and shares | 6 |
| `alpha_budget`, `alpha_used`, `p_value` and gate p values | 12 significant digits (not fractional digits) |

Values copied from engine records, such as an outcome label's `outcome_value` fields or execution-quality amounts, are written into derived records and digests as the exact
canonical decimal strings carried by those records and never re-rounded. A field with no value is omitted, never written as `null`.

**Digests and the freeze rule.** The **digest** of a record is the lowercase hexadecimal SHA-256 of the canonical JSON of the record with its digest field omitted. The digest
field is named for its record, such as `content_digest`, `record_digest`, `protocol_digest`, `plan_digest`, `card_snapshot_digest`, `dataset_manifest_digest`, `inputs_digest`
or `recomputed_digest`. Digests are computed at their boundaries by the component that writes the record; the pure kernel computes no record digest.

Freeze the JSON first and refer to it only by its digest: a protocol is canonicalised and hashed before any held-out material is opened, later records cite its
`protocol_digest`, and a look line copies the protocol, dataset, candidate and plan digests. Once written, a record is never edited; a correction is a new record. A bound
source that changes after a record is frozen is never patched in place:

| Source that changes after freeze | Check on the next command | Outcome |
|---|---|---|
| A protocol field: question, thresholds, guards, option domain, sample, budget or seed | The stored protocol is immutable | The study or campaign cannot be edited; a changed question, threshold or option is a new study or campaign |
| Effective configuration | `base_config_digest` is recomputed and compared | Mismatch refuses the command |
| Binary, research parameter table or a runtime value | The stored `runtime` object is compared | `runtime_mismatch`; the command refuses and writes nothing |
| Active version pointer | The stored `environment` object is compared | The stored environment and arms keep their frozen versions; the protocol still validates against them |
| Dataset manifest or a listed data file | `dataset_manifest_digest` and every file digest are rechecked | Mismatch fails registration, or marks the run `invalid` |
| Frozen card snapshot | `card_snapshot_digest` and `card_catalogue_digest` are recomputed | Mismatch refuses registration or the arm |
| Stored protocol, step or record bytes | Its digest is recomputed | Mismatch is reported; the record is never repaired or overwritten |

## 2. Data splits and isolation

A history dataset manifest carries a required `splits` object bound by `dataset_manifest_digest`: `embargo_steps` and three ordered, non-overlapping closed UTC ranges on the step
open grid named `train`, `validation` and `holdout`. Every fresh run that loads a history dataset names one split in `history.split`; none has a default, and a run with no
split or with a split absent from the manifest fails before it starts.

- The grid is the project's declared equal grid of `step_ms` (`01-model-and-boundaries.md` section 5); an event-driven system chooses the step length and assigns each event to the step containing it, so a step holds several events or none. Each boundary is an existing step open time and a multiple of `step_ms`; each range holds at least one step; `train` < `validation` < `holdout`; ranges do not
  overlap.
- `embargo_steps` is a required integer and must be at least `warmup_steps + max_steps` for every instance that uses the dataset, where `warmup_steps` is the longest look-back an instance reads before its first decision and `max_steps` the longest span one episode can run (both project parameters of the parameter table). Consecutive splits satisfy
  `next.start_open_time_ms - prev.end_open_time_ms >= (embargo_steps + 1) * step_ms`, that is at least `embargo_steps` whole time steps between them. Spacing is checked
  on the base-granularity dataset; a higher-granularity dataset reuses the same boundaries.
- Dataset construction keeps only time steps whose open time lies inside one of the three closed ranges. Time steps between splits are not stored, belong to no role and appear in no
  chunk or digest, though they are counted in the gap report. The loader slices the dataset to the selected split; there is no warm-up look-back across a boundary, so the
  first `warmup_steps - 1` time steps of a split cannot start an episode. Missing time steps are never interpolated and gaps never shift a grid.

| Split | Allowed uses | Forbidden uses |
|---|---|---|
| `train` | Produce experience cards by extraction; fit anything of this kind; an extraction-health offline replay with extraction enabled | Never read by a holdout evaluation or by screening |
| `validation` | Screen candidates in offline research; the validation look ledger | Never decision-grade evidence; never cited as evaluation or decision evidence |
| `holdout` | A decision-grade evaluation under a frozen protocol and a registered look line; approval only | Never read by screening, extraction, fitting, any earlier proposal or tuning, or any hand edit of the content; never loaded by any non-holdout run |

**Unseen holdout data.** The holdout must be data that no proposal, tuning or hand edit has read. Where existing data was read while the flow was being built or by earlier hand edits, the holdout is either data recorded after the flow is in place or a segment the project can show was never read; the project records which of the two it uses. This holds for an adopting project whose content was hand-edited before the flow existed.

**Holdout ban.** No module of a non-holdout run loads holdout time steps or opens a chunk whose role is `holdout`. A run with `split = holdout` is accepted only as a registered
holdout study arm whose `study` object has `kind = study` and whose content-call flags are false. A validation arm is accepted only with `kind = research`, content calls
disabled and `exploration_period = 0`; a guardrail arm has no split. The core rejects a holdout run without a valid study object, a research arm on any split other than
`validation`, and any holdout-role chunk load outside a valid holdout study arm. Each card carries `dataset_split`, and retrieval excludes a holdout label as a second guard.

**Screening versus approval.** Screening is evaluation on the validation split that filters candidates; a screening record carries `decision_grade: false`, is never an
evaluation record and can never serve as decision-grade evidence. A screening pass is only a nomination. Screening reads only validation-role chunks inside the protocol's
validation range shifted by the protocol's `dataset.embargo_steps`; it never opens a holdout-role chunk, never activates a version and never runs in a live mode. The holdout is
opened only by the automatic adoption controller or by a registered study that an operator opens; both append the holdout look line before reading data. Decision-grade
evidence is defined in `01-model-and-boundaries.md` section 3.

**Card snapshot as-of rule.** Let `t0` be the open time of the first step of the holdout segment and `embargo_steps` the manifest embargo. The frozen card snapshot is built at
`cutoff_ms = t0_open_time_ms - embargo_steps * step_ms` and holds `cards` (the active current revision of each positive or negative card only, in ascending `card_id`
order) and `calibrations` (the latest calibration record for each partition and cost-model version current for an enabled instance, only when its sample window ended at or
before `cutoff_ms`, sorted ascending by partition then cost-model version digest). A card is in the snapshot only when its latest revision line with `at <= cutoff_ms` is positive or negative, no retirement line for that revision has
`retired_at <= cutoff_ms`, and its source episode does not end after `t0`: cards with `labels.episode_ended_at > t0_open_time_ms` are excluded. Revisions after the cutoff and
cards absent at the cutoff are excluded. `card_catalogue_digest` is computed over the canonical JSON of the `cards` array and `card_snapshot_digest` over
`{cards, calibrations}`. Both arms load the same snapshot as their card catalogue and calibrations and recompute both digests; the evaluation's isolation block requires them
to equal the snapshot's. The harness verifies from the arm event logs that every retrieved card is in the snapshot, that no card has `dataset_split = holdout` and that no
`card_extracted` effect occurred in either arm. A live guardrail uses the snapshot frozen at plan time, before its first live step.

## 3. Paired blocks, the primary metric and guards

Blocks are pre-registered, non-overlapping consecutive fixed-length time slots on the absolute grid `holdout_start_open_time_ms + k * study_block_steps * step_ms` over the
half-open sealed holdout range `[holdout_start_open_time_ms, holdout_end_open_time_ms)`, where `step_ms` is the grid step (`01-model-and-boundaries.md` section 5) and
`N = floor((holdout_end_open_time_ms - holdout_start_open_time_ms) / (study_block_steps * step_ms))`. A trailing partial group is discarded, so blocks never span outside the
holdout. Data gaps and multiple contiguous segment runs do not shift or renumber the grid, and an empty slot contributes zero to both arms. An episode is assigned to the slot containing
the basis step open time of the decision that opened it. An episode with no outcome contributes zero to every slot only when no outcome means the outcome was zero (for example, no action was taken). Where an outcome is observable only for part of the episodes, the unlabelled time steps are registered in the protocol's `exclusions` field, chosen only from recorded input and independent of the arm (`02-experience-store.md` section 2.2); outside them every episode of both arms must carry a label, a missing label is incomplete required data (section 7), and the registered minima of section 3 apply. Both arms must be replayable on the same recorded input for an outcome to exist for either arm (`01-model-and-boundaries.md` section 6).

For an arm, `net_outcome_block(b, arm)` is the sum of `outcome_value` of the labelled episodes assigned to block `b`. The **primary metric** is the mean over the `N` blocks of the paired
difference `d_b = net_outcome_block(b, B) - net_outcome_block(b, A)`. Inference is over blocks, not over episodes: `d_b` pairs the same block across arms, and episodes inside a block are
never treated as independent samples. Blocks are fixed by the protocol and never chosen after seeing results.

| Named primary metric | Arm A | Arm B |
|---|---|---|
| `self_evolving_efficiency` | Control: retrieval disabled, no card section in the prompt | Treatment: active card policy and the frozen card catalogue snapshot, same prompt, knowledge and model on the same blocks |
| `governed_change_uplift` | Active baseline version | Candidate version of the constrained content target under test |

The evaluation record stores the primary metric as `{name, value, lower, upper, p_value, min_effect}`, where `value` is the mean paired difference, `lower` and `upper` are
bootstrap interval bounds and `min_effect` is the registered minimum effect. A single-arm result is never quoted as efficiency; the metric is always reported as a paired
difference against its control with its interval.

**Registration and sample minima.** A paired protocol carries `sample.min_blocks`, `sample.min_episodes_per_arm`, `blocks.step_count` and `base_config_digest`. Registration
requires `blocks.step_count = study_block_steps`, refuses a protocol whose block minimum is below the selected minimum (the ordinary `study_min_blocks`, or
`adoption_holdout_blocks_<strictness>` for an adoption protocol) or whose episode minimum is below the selected minimum, and refuses with no protocol, no look line and no
evaluation record when the frozen interval yields `N < sample.min_blocks`. Both block minima have lower bound 10, so every accepted paired protocol has `N >= 10` and no
small-sample branch exists. When labelled episodes per arm are below the registered minimum the verdict is `inconclusive`; thresholds are never relaxed and the holdout is
never extended after the fact.

**Guards.** A **guard** is a metric with a relation and a threshold that can fail a candidate but never pass one. The only primary test that can pass a candidate is the
registered primary metric; guard metrics are fixed thresholds and are not part of multiplicity control. Guard names, relations and aggregations are fixed by the table below. A
protocol's `metrics.guards` lists the four required upper guards and may add the two optional lower guards, without duplicates; each entry is `{name, threshold}` and takes its
relation from the table. An unknown name, a duplicate or a relation field is rejected. The evaluation record stores each guard as `{name, value, relation, threshold, result}`,
with `result` `pass` when the aggregated value satisfies the relation and `fail` otherwise; a failed guard fails the candidate, while a passing guard adds nothing.

| Guard | Relation | Per-arm value | Aggregated value | Required | Threshold domain |
|---|---|---|---|---|---|
| `max_block_drawdown` | `<=` | Largest peak-to-trough decline of the cumulative sum of `net_outcome_block` in ascending block order, running peak starting at 0 | Maximum over the arms | Yes | at least 0 |
| `uncertain_share` | `<=` | Closed episodes whose `episode_closed.uncertain` is true divided by all closed episodes of the arm (labelled and unlabelled), 0 when there are none | Maximum over the arms | Yes | 0 to 1 |
| `invalid_decision_rate` | `<=` | `decide` requests whose final outcome is `invalid`, `failed` or `timeout` divided by all `decide` requests of the arm, 0 when there are none; content calls excluded | Maximum over the arms | Yes | 0 to 1 |
| `model_tokens` | `<=` | Total recorded tokens (input plus output, including cached input) of all calls divided by `N` | Maximum over the arms | Yes | at least 0 |
| `mean_outcome_per_episode` | `>=` | Mean `outcome_value` of labelled episodes, 0 when there are none | Minimum over the arms | No | any finite value |
| `episode_count` | `>=` | Number of labelled episodes | Minimum over the arms | No | non-negative integer |

**Verdict order.** The verdict order is `invalid`, then `inconclusive`, then `fail`, then `pass`; the first applicable row below decides. A protocol whose frozen interval
gives `N < sample.min_blocks` is refused at registration, so it has no verdict, no look line and no evaluation record.

| Priority | Verdict | Condition | Effect |
|---|---|---|---|
| 1 | `invalid` | Any protocol violation: a completed run whose look line is missing, duplicated or tampered; a reused segment; an isolation or snapshot failure; a digest or arm-log mismatch; a failed arm run; incomplete arms; a budget breach; or any other protocol violation; also when the p value cannot be computed because the iteration bound is reached before the tolerance | No pass; never a discovery; the look still counts; the study ends blocked with a new protocol required, or the candidate is rejected |
| 2 | `inconclusive` | No protocol violation, and any of: labelled episodes per arm below the registered minimum; required data or calibration incomplete; two or more distinct `returned_model` values in the evaluation's deciding calls when a variable-model alias applies | No pass; never a discovery; the look still counts; no minimum is relaxed and no range is extended |
| 3 | `fail` | Not `invalid` or `inconclusive`, and any of: `p_value > alpha_k`; `lower <= min_effect`; any listed guard fails | No pass; never a discovery; the look still counts; the candidate is rejected |
| 4 | `pass` | Not `invalid` or `inconclusive`, and `p_value <= alpha_k` and `lower > min_effect` and every listed guard passes | For an adoption holdout, proceeds to independent verification and a governance decision; for a `study_holdout`, ends the study as `pass`; a screening pass is only a nomination |

**Bootstrap interval and Student t p value.** Bootstrap resampling supplies only the interval. Let `B = statistics.bootstrap_resamples`; an adoption protocol sets it to the
legal upper bound of `study_bootstrap_resamples`. Let the seed be the 32 bytes obtained by decoding the 64-character lowercase hexadecimal `protocol_digest` string (not its
ASCII characters). For resample `r` from 0 to `B - 1` and draw index `i` from 0 to `N - 1`, compute `SHA-256(seed_bytes || uint64_be(r) || uint64_be(i))`, read its first 8
bytes as an unsigned big-endian integer `z` and take block `z mod N`. A resample statistic is the exact mean of the `N` selected `d_b` values; sort the resample statistics
ascending. The lower bound at `alpha_k` is the element at zero-based index `floor(alpha_k * B)`; the upper bound is at `min(B - 1, ceil((1 - alpha_k) * B) - 1)`.

The `p_value` is the one-sided paired Student t tail and is independent of `B`. Let `dstep = (1 / N) * sum(d_b)` and `s^2 = (1 / (N - 1)) * sum((d_b - dstep)^2)`; set
`t = dstep / sqrt(s^2 / N)` with `N - 1` degrees of freedom and `p = P(T_{N - 1} >= t)`. If `s^2 = 0`, take `p = 0` when `dstep > 0`, `p = 1` when `dstep < 0` and `p = 0.5` when
`dstep = 0`. The tail is evaluated deterministically in 50 significant decimal digits by the Lentz continued fraction for the regularised incomplete beta function, with
tolerance `1e-45` and at most 1000 iterations, then rounded half to even to 12 significant digits; no seed or random variate enters `p`. With `a = (N - 1) / 2`, `b = 1 / 2` and `x = (N - 1) / ((N - 1) + t^2)`, the tail is `p = 0.5 * I_x(a, b)` for `t >= 0` and `p = 1 - 0.5 * I_x(a, b)` for `t < 0`, where `I_x(a, b)` is the regularised incomplete beta function. The continued fraction is evaluated
directly when `x <= (a + 1) / (a + b + 2)`, and when `x > (a + 1) / (a + b + 2)` the symmetry relation `I_x(a, b) = 1 - I_{1-x}(b, a)` is applied first, so the fraction runs on the side where it converges rapidly (NIST DLMF section 8.17, equation 8.17.4); precision and final rounding are unchanged. If the iteration bound is reached before the tolerance is met, `p` is undefined, the evaluation verdict is `invalid` (the `invalid` row of the verdict table of this section), and the record omits `p_value` under the rule of section 1 that a field with no value is omitted; the evaluator and the independent verifier each apply this same rule. All statistics are computed in exact
rational arithmetic over the exact decimal `outcome_value` values, recorded means and bounds are rounded half to even to 12 fractional digits and p values and alpha amounts
to 12 significant digits (section 1), and an exact recorded `p_value = 0`
occurs only when the sample standard deviation is zero and the mean difference is positive. Both the evaluator and the independent verifier compare the recorded
12-significant-digit `p_value` with the exact rational `alpha_k`, and the verifier recomputes `p` from `d_b` by this algorithm; a difference is a verifier mismatch and verdict
`invalid`.

The tail is exact when block differences are independent, identically distributed and normal, and is a reliable large-sample approximation otherwise. Heavy tails or positive
skew can make this one-sided tail too small at these thresholds (and conservative under negative skew), so the super-uniformity assumption of online false-discovery-rate
control is approximate, not guaranteed.

**Secondary metrics and descriptive slices.** Only `net_second_half` is testable, and a protocol may list it or leave `metrics.secondary` empty; screening declares it empty.
Over the second-half blocks with index `k` in `floor(N / 2) .. N - 1`, `m = N - floor(N / 2)`, its statistic is the mean of the paired differences over those `m` blocks, with
a one-sided Student t tail on `m - 1` degrees of freedom. Holm-Bonferroni applies within the secondary metrics of one evaluation at the same `alpha_k`: with sorted p values
`p_1 <= ... <= p_q`, starting at `i = 1`, secondary `i` is significant when `p_i <= alpha_k / (q - i + 1)` and every earlier secondary was significant; the first
non-significant secondary stops the sequence. A secondary metric can never turn a `fail` into a `pass`. `environment_slice`, `uncertain_slice` and the label diagnostics are
descriptive only, carry no p value and never change the verdict.

## 4. Online error-rate control and the look ledger

Candidates arrive one at a time and the number of future candidates and looks is unknown. Each look at sealed holdout data can produce a false discovery at a fixed nominal
threshold, and after many looks the expected share of false discoveries among discoveries rises above that threshold. A fixed family size or fixed look limit would either
break when exceeded or waste the error budget. The design therefore controls the false discovery rate online with the LORD++ rule at level `alpha_budget` over the
installation-wide holdout look ledger; there is no family-size parameter and no fixed look limit.

A **look** is one evaluation on the holdout; it takes the next look index and the alpha that index implies. The **look ledger** is the append-only ledger of every holdout
look: look id, index, alpha used, the bound digests and the line's record digest. The line is written before the data is read, so it carries no verdict; the verdict and the
evaluation record are found through `look_id`, which equals `evaluation_id`. The **alpha budget** is the false-discovery-rate level a look ledger is opened with, frozen at its first
line. A **discovery** is a look whose evaluation passes and whose governance decision is `pass` with a verified verifier result.

**The LORD++ threshold.** Registration requires `0 < study_fdr_w0 <= alpha_budget <= 0.10`. Let `alpha = alpha_budget`, `w0 = study_fdr_w0`, and `gamma_j` the `j`-th term of the fixed `study_fdr_gamma_sequence`. The gamma sequence is a
compile-time study constant, not a card policy parameter and not an owner setting; it is the standard `gamma_j = 1 / (j * (j + 1))` for `j >= 1`, a non-increasing sequence of
positive constants that sums to 1. At look index `k`:

```
alpha_k = gamma_k * w0
        + (alpha - w0) * gamma_{k - kappa_1}
        + alpha * sum_{j >= 2, kappa_j < k} gamma_{k - kappa_j}
```

where `kappa_j` is the index of the `j`-th discovery before `k` in this ledger. Terms with no such discovery are absent; with no discovery at all, `alpha_k = w0 * gamma_k`.
This is equation (5) of Ramdas et al. (2017), with `t = k` and `tau_j = kappa_j`, whose gamma condition is the one above; Javanmard and Montanari (2018) state the same
condition on gamma sequences.

The procedure controls `E[V / max(R, 1)] <= alpha_budget` over the infinite sequence, where `V` is the number of false discoveries and `R` the number of discoveries; it
controls the false discovery rate, not the family-wise error rate. It assumes that the p values of true nulls are mutually independent and independent of non-nulls
(conditional super-uniformity given the prior decision history), and that each candidate uses a sealed segment not used by another candidate before and is frozen before the
segment is opened. Violation of that assumption can raise the false discovery rate above `alpha_budget`. In this design the p value is the paired Student t tail, which is
exact only under independent, identically distributed normal block differences and an approximation otherwise; its super-uniformity is therefore approximate, not guaranteed. The procedure assumes that the null p values are independent; the design obtains that independence by giving every candidate a disjoint frozen segment that is opened only after its look line is written.
Other adoption conditions bound the consequence: `min_effect`, the bootstrap interval lower bound, the four guards, and after activation monitoring, automatic rollback,
permanent candidate barring and the cumulative-harm ceiling of `07-safety-and-reliability.md`.

**Alpha-death and rejected alternatives.** A long run with no discovery depletes the error budget and sends `alpha_k` towards zero. Ramdas et al. (2017) call this depletion
after a long null run alpha-death; their decaying-memory and abstention-reset remedies change the controlled error metric or reset the state. This design rejects both: the
ledger is never reset or widened, and the analytic Student t p value has no resampling floor: because the
tail is continuous and can be arbitrarily small, at any finite `k` the pass probability approaches 1 as the effect grows. A discovery restores the reward terms of the formula. The
slower-decaying Javanmard-Montanari sequence `gamma_j = C * log(max(j, 2)) / (j * exp(sqrt(log j)))` is also rejected: it gives a smaller threshold than `1 / (j * (j + 1))` for the first attempts and exceeds it only from about the twenty-fourth (at the paper's constant; about the twenty-second at the constant that makes the sequence sum to one).

**Look ledger rules and line schema.**

- Every holdout look appends one line first and receives the next global `look_index`; every look counts, including failed, invalid, inconclusive and blocked looks.
- `look_index` is a one-based integer physical line number, consecutive from 1 across the installation and never reset. No command resets or deletes an entry.
- The first line freezes `alpha_budget` equal to the effective `study_alpha` at that moment. An owner override set before the first line sets that frozen value. After the
  first line, an owner change to `study_alpha` is recorded in the owner-settings audit but does not alter this ledger's frozen `alpha_budget`, and every later `alpha_k` is
  computed from the frozen budget and the global `k`.
- `look_id` is the reserved evaluation identifier `eval-nnnnnn`, unique in this ledger and equal to `evaluation_id`; the validation ledger's `look_id` is a different
  identifier and the two are never interchangeable.
- `entry_type` is `adoption_holdout` for a content-adoption holdout evaluation or `study_holdout` for an ordinary paired study; a `plan_digest` is present only on an
  `adoption_holdout` line.
- The remaining fields are `format_version` (integer 1), `alpha_budget` and `alpha_used` (canonical decimal strings without exponent, rounded half to even to 12 significant
  decimal digits), `created_at` (integer milliseconds), `protocol_digest`, `dataset_manifest_digest`, `candidate_digest`, `plan_digest` (present only on an `adoption_holdout`
  line), `partition_subject`, `granularity`, `holdout_start_open_time_ms`, `holdout_end_open_time_ms`, and `record_digest` (lowercase hex SHA-256 of the canonical JSON of the
  line without `record_digest`).

**Serial settlement and orphan looks.** The next line may be appended only after the immediately preceding `look_index` has a committed terminal outcome: an evaluation record
with verdict `fail`, `invalid` or `inconclusive`; a `study_holdout` evaluation record with verdict `pass`; the governance decision following an `adoption_holdout` evaluation
`pass`; or a governance decision with verdict `blocked` and `reason_code = budget_exhausted`. Append and outcome commit happen under the evidence-root lock in `look_index`
order. A candidate may prepare and queue in parallel, but a later holdout look is not opened until the previous one is settled, so every `alpha_used` is computed from
discoveries already committed and cannot change when an earlier outcome arrives later.

| Outcome case | Record written | Verdict, decision and discovery | State after |
|---|---|---|---|
| `study_holdout` with no committed evaluation result: no run record, the process died during a run, or the run stopped at its token budget | Minimal orphan record written by look ledger recovery, or by evaluation when recovery has not written it | Verdict `invalid`, result `invalid`, `reason_code = orphan_look`; no governance decision; non-discovery; never evidence | Study blocked, a new protocol required; proposal status unchanged |
| `study_holdout` complete with `N >= sample.min_blocks` | Complete paired evaluation record | Verdict `invalid`, `inconclusive`, `fail` or `pass` in that order; no governance decision; a `pass` consumes its index but is not a discovery | Study ends with that verdict; proposal status unchanged |
| `adoption_holdout` resumable: plan or state exists, including process death, `evaluating`, waiting on the monthly cap, a written `pass` evaluation with no decision, or verifier process failure with no verifier object | No new record; a written complete record is kept without rewrite | No new verdict; look unsettled and not a discovery; next look line waits | Resume the same attempt; with a written `pass` evaluation, rerun verification and decision until it commits |
| `adoption_holdout` run stopped at its token budget with no evaluation record | No evaluation record | Governance decision `blocked`, `reason_code = budget_exhausted`, `failed_checks = ["budget.max_model_tokens"]`, no evidence ids, carrying `look_index` and `alpha_used`; non-discovery | Candidate rejected; study blocked, a new protocol required |
| `adoption_holdout` complete, evaluation `pass`, independent verification `verified` | Complete paired record | Governance decision `pass`; discovery | Proposal proceeds to guardrail or activation |
| `adoption_holdout` complete, evaluation `fail` or `invalid`, or evaluation `pass` whose verification returns `mismatch` | Complete paired record; the evaluation record is never rewritten | Governance decision `fail` or `invalid`; non-discovery | Candidate rejected |
| `adoption_holdout` complete, evaluation `inconclusive`, retries remaining | Complete paired record | No governance decision; non-discovery | Proposal stays `evaluated`; candidate stays `evaluating`; retry the same nomination with new data up to `adoption_inconclusive_retry_limit` |
| `adoption_holdout` complete, evaluation `inconclusive`, retries exhausted | Complete paired record | Governance decision `inconclusive`, `reason_code = retry_exhausted`; non-discovery | Candidate rejected |
| `adoption_holdout` complete, evaluation `inconclusive` with retries exhausted, verification `mismatch` | Complete paired record; the evaluation record is never rewritten | Governance decision `invalid`; non-discovery | Candidate rejected |
| Evaluation invoked before its look line exists | None; the command refuses and writes nothing | No verdict; no look consumed | Study, proposal and candidate unchanged |
| Paired protocol registered with `N < sample.min_blocks` | None; registration refuses and writes no protocol, look line or record | No verdict; no look | Study not registered; candidate keeps its state |

The verifier replays the ledger in file order: canonical JSON, exact field set, consecutive `look_index`, unique `look_id`, unchanged `alpha_budget` equal to the first line,
and every `record_digest`. It replays the LORD++ rule counting a discovery only when an `adoption_holdout` line has its matching governance decision with verdict `pass` and
`verifier.result = verified`; an evaluation `pass` alone or a decision `invalid` is not a discovery. It rejects any `alpha_used` difference, checks every digest and range
against the registered protocol, and validates a budget-blocked decision that has no evaluation record. Tampering, a duplicate `look_id`, a gap, an out-of-order outcome or a
mismatched digest is a ledger violation: the verifier returns `mismatch`, writes no file, and the caller writes an `invalid` decision where a decision applies.

**Separate ledgers.**

| Ledger | What it records | Index and threshold | Error-rate claim | Discovery |
|---|---|---|---|---|
| Holdout look ledger | Every adoption holdout look and every ordinary paired study that opens sealed holdout data | One global `look_index`; LORD++ `alpha_k` from the frozen `alpha_budget` | `E[V / max(R, 1)] <= alpha_budget` over the infinite sequence, subject to the assumptions above | An `adoption_holdout` look with governance decision `pass` and `verifier.result = verified` |
| Validation look ledger | Every screening on the validation split, appended before any arm starts | Its own global `look_index`; the same alpha formula | None: `alpha_used` is the threshold budget computed by the same formula from the frozen `alpha_budget` and the settled discovery history; no error-rate bound is claimed; screening ranges and baseline arms may be reused, so p values are correlated and no false-discovery bound is claimed | A committed screening verdict `pass`, which is only a nomination |
| Shadow look ledger | Every guardrail run, keyed by its `guardrail_record_id` | None; advances neither look index nor alpha | None | None; the guardrail only vetoes |
| Mode gate attempts | Mode promotion attempts, keyed by mode period and target mode | Its own attempt index; attempt `k` uses `alpha_budget / (k * (k + 1))` over the cumulative prefix of the first `k * N_step` closed episodes | False-pass probability at most the key's frozen `alpha_budget` per mode period, not guaranteed across periods; a mode pass is not a LORD++ discovery | None; it never enters the holdout ledger and never consumes its index or alpha |

Guardrails consume no alpha. A guardrail runs only after a pass adoption decision on a verified holdout, over a fixed number of blocks, and evaluates only the four guards and
integrity; it has no primary test, no look index and no p value, never reads the primary metric or the holdout p value, only the guard entries and thresholds of that record, and cannot select on it. It only vetoes. A queued candidate opens no look until
admitted.

Literature sources:

- Ramdas, A., Yang, F., Wainwright, M. J. and Jordan, M. I. (2017). Online control of the false discovery rate with decaying memory. *Advances in Neural Information
  Processing Systems* 30, 5650-5659. arXiv:1710.00499. https://arxiv.org/abs/1710.00499. Accessed 26 December 2026.
- Javanmard, A. and Montanari, A. (2018). Online rules for control of false discovery rate and false discovery exceedance. *The Annals of Statistics* 46(2), 526-554.
  doi:10.1214/17-AOS1559. arXiv:1603.09000. https://arxiv.org/abs/1603.09000. Accessed 26 December 2026. An earlier preprint of a different title is arXiv:1502.06197, On online control of false discovery rate.
- Student (1908). The probable error of a mean. *Biometrika* 6(1), 1-25. doi:10.1093/biomet/6.1.1. https://doi.org/10.1093/biomet/6.1.1. Accessed 26 December 2026. Source of the one-sided Student t tail of section 3.
- Efron, B. and Tibshirani, R. J. (1993). *An Introduction to the Bootstrap*. Chapman and Hall/CRC, New York. ISBN 0-412-04231-2, doi:10.1201/9780429246593. https://doi.org/10.1201/9780429246593. Accessed 26 December 2026. Source of the percentile interval of section 3 (chapter 13).
- Holm, S. (1979). A simple sequentially rejective multiple test procedure. *Scandinavian Journal of Statistics* 6(2), 65-70. https://www.jstor.org/stable/4615733. Accessed 26 December 2026. Source of the ordered secondary-metric test (Holm-Bonferroni) of section 3.
- NIST Digital Library of Mathematical Functions. https://dlmf.nist.gov/, Release 1.2.9 of 2026-12-15. F. W. J. Olver, A. B. Olde Daalhuis, D. W. Lozier, B. I. Schneider, R. F. Boisvert, C. W. Clark, B. R. Miller, B. V. Saunders, H. S. Cohl and M. A. McClain, eds. Section 8.17, equations 8.17.4, 8.17.22 and 8.17.23. Accessed 26 December 2026. Source of the symmetry relation and the convergence range used for the continued fraction of section 3.

## 5. Metric definitions and what they do not claim

`self_evolving_efficiency` and `governed_change_uplift` are the two registered primary metrics defined in section 3; each is the mean paired block difference of its two arms.
Several other values are reported with an evaluation but none of them can pass a candidate:

- `max_block_drawdown` is a guard on the worse arm's largest peak-to-trough decline of the cumulative `net_outcome_block` sum across ascending blocks; `uncertain_share` is a
  guard on the maximum over arms of the share of closed episodes flagged uncertain. Uncertain episodes stay in the primary metric and in the guards and are never silently
  pooled.
- `uncertain_slice` is descriptive only: the primary block difference and the per-arm mean `outcome_value` restricted to episodes flagged uncertain. `environment_slice` is
  descriptive only: for each environment-statistics dimension and value, the labelled episode count in the candidate arm and the paired difference restricted to that bucket,
  with an empty block contributing zero. Label diagnostics (`outcome_class_share`, `mean_outcome_class_step`, `mean_max_favourable_value`, `mean_max_adverse_value`, `mean_max_favourable_step` and `mean_hold_to_time_value`, as named in `02-experience-store.md` section 8) are computed from the candidate arm's records.
  None of these carries a p value, an adjustment or any effect on the verdict.
- `invalid_decision_rate`, `model_tokens`, `mean_outcome_per_episode` and `episode_count` are the other guards of the fixed table.

**Live results are observational only.** The descriptive metric set is the set of the descriptive values of this section (`uncertain_slice`, `environment_slice` and the label
diagnostics) plus recorded outcomes and episode counts. A `live_performance` review is registered over a window and a set of instances with a non-empty subset of that set. It has no arms, no primary metric, no guards and no sample; its verdict is `descriptive`, its result is `informational`, and it is never decision-grade evidence. Live
performance is reported as recorded outcomes, never as a controlled uplift. Live data reaches research only as an offline evidence snapshot and deterministic trigger records,
never as an evaluation split; research never activates a version, never reads the holdout and never runs in a live mode. The non-paired kinds write no holdout look line and no paired evaluation record: `simulation_calibration` compares the reference model's estimates with recorded realised outcomes
and, when its sample minima are met, issues a calibration record (`02-experience-store.md` section 5.4); `live_performance` is the observational review above; `benchmark` records one
measured benchmark as an informational evidence record.

What these metrics do not support:

| Claim | Supported | Reason |
|---|---|---|
| A candidate improves the primary metric on the registered holdout | Yes, on a `pass` with a verified verifier result and a governance decision | Evaluation record, independent verification and governance decision |
| The improvement extends to another dataset, interval, model configuration or block definition | No | Each of these is a different protocol; the result is a statement about the registered holdout and protocol only |
| The system is financially better or otherwise commercially valuable | No | No result makes a financial claim |
| A single arm shows efficiency | No | Efficiency is reported only as a paired difference against its control with its interval |
| A screening pass is approval evidence | No | A screening record is `decision_grade: false` and never evaluation or decision evidence |
| A prediction hit or miss changes a gate | No | The prediction verdict is diagnostic and independent of gates |
| A descriptive slice or diagnostic shows a significant effect | No | Descriptive only, no p value and no adjustment |
| Live performance is a controlled uplift | No | Observational; no arms, no primary metric and never decision-grade evidence |

## 6. The frozen protocol and independent verification

A registered study is identified by `study_id` and has a protocol `protocol.json` frozen and hashed before any held-out material is opened, a study manifest that references
the history dataset manifest, a frozen card snapshot for a paired holdout study, one arm run per arm, and an evaluation record; automatic adoption adds a governance decision.

A paired holdout protocol declares:

- identity: `study_id`, `kind` (`content_change` or `self_evolving_efficiency`), one-sentence `question`, `registered_at`, `registered_by`, and `subject.proposal_id` for
  `content_change`;
- frozen inputs: `base_config_digest`, `dataset` (dataset manifest digest, partition, split `holdout`, and the sealed range), `cards` (snapshot digest,
  `extraction: "disabled"`, policy digest), `environment` (prompt, knowledge, schema and render versions and the provider configuration, as frozen at registration),
  `runtime` (`{binary_sha256, parameter_table_digest}`) and `arms` with exactly `baseline` and `candidate`, each carrying its version digest, whether cards are enabled,
  `model_config_digest` (the digest of the arm's frozen model configuration: endpoint identifier and digest, requested model and reasoning control) and
  `exploration_period: 0`;
- the test: `blocks` (`step_count` equal to `study_block_steps`, `alignment: "holdout_start"`), `metrics` (`primary` with `min_effect`, `guards`, `secondary` and
  `descriptive`), `sample` (`min_blocks`, `min_episodes_per_arm`), `statistics` (`bootstrap_resamples`, `seed: "protocol_digest"`), `budget.max_model_tokens` and `exclusions` (the closed list of
  sub-ranges inside the sealed range left out of both arms, each with a reason; empty when none, and an excluded step contributes zero to both arms).

For an automatic adoption protocol, both arms set `cards_enabled: true` and the cards block names the active card policy digest frozen in the adoption plan; the plan is frozen
before the sealed segment opens. The protocol is serialised as canonical JSON and its SHA-256 is the `protocol_digest`. Once registered, baselines, target rows, tolerances,
formulas, thresholds, guards, sample minima, budget and criterion wording are immutable; a changed question or threshold is a new study. Every later command recomputes the
canonical JSON and refuses a mismatch, and never rewrites the protocol.

A research campaign protocol freezes `protocol_version`, `campaign_id`, target `card_policy`, `base_config_digest`, the base policy version and digest, the finite
`option_space`, template and schema digests, the frozen card snapshot digest, the validation split range and embargo, the block definition, the screening primary metric and
guards, sample minima, statistics (`bootstrap_resamples` and seed `protocol_digest`), the selection rule `highest_lower_bound_then_mean`, the budget (`max_model_spend_usd`,
`max_model_tokens`, `max_drafts_per_option`), `trigger_ids`, and the runtime, environment and registration fields filled at registration. The option space is a finite
allowlist of card policy parameters: at most 999999 one- or two-assignment options, each value in its declared range and different from the base, with no duplicate assignment
set; a two-parameter option requires both matching one-parameter declarations. The controller enumerates options deterministically and no model may add an option, change a
value, alter a threshold or change a verdict. An active-pointer change after registration does not alter the stored environment or either arm. A changed template, schema,
binary, runtime parameter or parameter value refuses continuation rather than resuming.

**Registration time binds every look.** Every holdout look line timestamp for a candidate must be later than that candidate's registration time: for a research nomination the `created_at` of its
preregistered candidate record (`05-auto-research.md` section 7.4), and for an operator proposal the proposal record's `created_at`. A line earlier than registration is `invalid`, and the verifier checks that order from the raw
records.

**Independent verifier.** The **independent verifier** is a separate program that receives no evaluator memory or cache, reads only original records, recomputes the decision
from empty state, and writes a single verifier object `{verifier_version, binary_digest, inputs_digest, recomputed_digest, result}`. The **decision body** is the decision record
without `decision_id`, `record_digest` and `verifier`; `inputs_digest` is the SHA-256 of the canonical JSON of the inputs object the verifier read
`{protocol_digest, plan_digest, look_index, evaluation_id, evidence_ids, look_line_record_digest}`. `result` is `verified` when every recomputed field of the decision body equals
the stored decision body, apart from `decided_at`, `decided_by`, `actor` and `operator_id` which are copied from the stored record, and `recomputed_digest` equals the SHA-256 of
the recomputed body; any difference is `mismatch`. It receives only the stored decision body and no model, operator or reviewer input; the model takes no part in any verdict.
The verifier recomputes:

- the protocol digests, `base_config_digest`, runtime equality and option enumeration;
- the look ledger chain, global `look_index`, frozen `alpha_budget`, discovery set and every `alpha_used`;
- isolation: no extraction effect, every retrieved card in the snapshot, no holdout-labelled card, dataset manifest and snapshot digests, content calls disabled, exploration
  disabled, environment equality;
- block statistics, the Student t `p_value`, bootstrap bounds, every guard, guardrail values and the verdict.

A `verified` result lets the governance decision and the activation path proceed. A `mismatch` makes the decision `invalid`, never activates and is notified; an evaluation
record `pass` whose verification returns `mismatch` stays unchanged, consumes one look index and is not a discovery. A verifier process failure is different: no verifier
object and no decision are written, a warning `adoption_verifier_failure` is raised, the proposal stays `evaluated`, the candidate stays `evaluating`, the look is unsettled
and not a discovery, the next look line waits, and each later adoption pass reruns verification from the stored evaluation record until a verifier object is obtained. A
modified, missing or inconsistent record fails closed and is never repaired or overwritten by resume or verification; a ledger or record digest mismatch is a verifier mismatch
and writes no file. Missing evidence, a missing look line, an unreadable decision input or insufficient sample is held, `invalid` or closed, never treated as a pass.

**Replay and model non-determinism.** Provider responses are not reproducible. Every model response in an arm is recorded so the arm can be replayed without provider calls;
study verification replays each arm's log and must reproduce the recorded metrics exactly, and a mismatch fails. The variance of a model arm is part of the measured
difference; no arm is repeated or re-rolled to obtain a better result, and additional attempts are preserved as separate failed attempts, not pooled. A budget ceiling is a
hard per-arm total token ceiling checked before each model call with the worst-case reservation for that call; a call that would exceed it is not made, the run stops and the
arm stays incomplete.

## 7. Failure and missing handling

Failed, aborted and invalid runs stay in the study directory with their logs and counts and are never pooled into final statistics. Additional attempts and re-rolls are
separate runs, never pooled. A superseded evaluation is moved unchanged to a superseded location, keeping its bytes and digest, and a new index line records the new path and
`superseded_by`; the old line is never edited. A correction is a new record, never a rewrite.

| Case | Class | Handling |
|---|---|---|
| Failed, aborted or invalid run; an additional attempt | Failure | Kept with logs and counts; never pooled into statistics |
| Superseded evaluation | Correction | Moved unchanged, digest kept; new index line; old line never edited |
| `study_holdout` look with no committed evaluation result | Orphan look | Minimal record with verdict `invalid`, result `invalid`, `reason_code = orphan_look`; study blocked, new protocol required; look counts, not a discovery; never evidence |
| `adoption_holdout` run stopped at its token budget with no evaluation record | Budget exhausted | Governance decision `blocked` with `reason_code = budget_exhausted` and `failed_checks = ["budget.max_model_tokens"]`; candidate rejected; study blocked; look counts, not a discovery |
| A reported model response with absent or unparsable usage (`usage_available = false`) | Missing usage | That response is booked at the reserved upper bound and its cost is marked estimated; in external-service modes it sets the `model_accounting` halt and raises an alert, and no further call is sent until the operator repairs the configuration or capability declaration, a new `provider_contract` record matches, the provider-configuration change is activated through content governance and the process restarts; in the non-live modes the run records the estimated cost and continues, and evaluation records show which costs are estimated |
| Endpoint rate table incomplete or a rate missing | Missing rate | Start-up requires a complete per-million-token rate table for every approved model; a missing rate fails start-up closed; a complete table of zero rates is valid and marks the endpoint free; a rate digest mismatch at settlement books the reserved upper bound as estimated and follows the missing-usage path |
| Required data or calibration incomplete | Incomplete data | `inconclusive`; no minimum relaxed and no range extended; retry rule below applies |
| Labelled episodes per arm below the registered minimum | Sample shortfall | `inconclusive`; no minimum relaxed and no range extended; retry rule below applies |
| More than one `returned_model` in the deciding calls under a variable-model alias | Model ambiguity | `inconclusive` |
| Protocol violation, isolation failure, digest or arm-log mismatch, missing look line | Protocol violation | `invalid`; the look counts; never a discovery; no record repaired |
| Verifier mismatch | Verification failure | Governance decision `invalid`; never activates; evaluation record unchanged; look counts, not a discovery |
| Verifier process failure | Verifier unavailable | No verifier object and no decision; warning raised; state held resumable; look unsettled and not a discovery; next look waits |

**`invalid` versus `inconclusive`.** Both are non-discoveries and both keep the look index consumed, but they mean different things and have different consequences:

| Aspect | `invalid` | `inconclusive` |
|---|---|---|
| Meaning | The protocol was violated, the p value could not be computed, or verification failed | The protocol held, but the sample or a required input is insufficient |
| Look count | Counts once, never a discovery | Counts once, never a discovery |
| Effect on state | A study ends blocked with a new protocol required; an adoption candidate is rejected | An adoption candidate may retry on new data up to `adoption_inconclusive_retry_limit`; exhausting retries issues a governance decision `inconclusive` with `reason_code = retry_exhausted` and rejects the candidate |
| Evidence | Never evidence; a record is never repaired into a pass | Never evidence; no minimum is relaxed and no range extended |
| Examples | Missing look line; reused segment; isolation or snapshot failure; digest mismatch; failed or incomplete arms; budget breach; verifier mismatch; p value not computable | Labelled episodes below minimum; required data or calibration incomplete; variable-model ambiguity |

A missing required input or a failed check holds or rejects a candidate; it is never treated as a pass. `fail` and `pass` are decided only after the `invalid` and
`inconclusive` rows of section 3 do not apply.

## Parameters to set for your own project

| Parameter | What it controls | Set by | Reference default (example only) |
|---|---|---|---|
| Split ranges and `embargo_steps` | Which data each split holds and the minimum gap between splits | Project dataset manifest builder | Ranges on the grid; embargo at least `warmup_steps + max_steps` |
| `warmup_steps`, `max_steps` | Longest look-back an instance reads before its first decision, and longest span one episode can run; together the lower bound on `embargo_steps` | Project parameter table | No fixed default |
| `study_block_steps` | Block length in time steps; every paired protocol's `blocks.step_count` | Project study constant | 96 |
| `study_min_blocks`; `adoption_holdout_blocks_<strictness>` | Minimum blocks per arm; registration refuses `N` below it | Project parameter table | 30; tiers 30, 60 and 20 |
| `study_min_episodes_per_arm`; `adoption_min_episodes_per_arm_<strictness>` | Minimum labelled episodes per arm before a verdict can be `pass` or `fail` | Project parameter table | 30; tiers 30, 60 and 20 |
| `study_min_effect` | Lower bound on the primary effect that must be exceeded for a pass | Project parameter table | 0 |
| `study_alpha` | Alpha budget frozen on the first line of each look ledger; online false-discovery-rate level. Legal range `0 < study_alpha <= 0.10`, and not below `study_fdr_w0` | Owner setting | 0.05 |
| `study_fdr_w0` | Initial wealth weight in `alpha_k` | Compile-time study constant | 0.025 |
| `study_fdr_gamma_sequence` | Fixed gamma sequence in `alpha_k` | Compile-time study constant | `1 / (j * (j + 1))` for `j >= 1` |
| `study_guard_max_block_drawdown`; `study_guard_uncertain_share`; `study_guard_invalid_decision_rate`; `study_guard_model_tokens_per_block` | Thresholds for the four required guards | Project parameter table | 6.0; 0.2; 0.1; 2000000 tokens per block |
| `study_bootstrap_resamples` | Resample count for interval bounds only; an adoption protocol uses its upper bound | Project parameter table | 5000, range 1000 to 50000 |
| `budget.max_model_tokens` (holdout protocol) | Hard per-arm total token ceiling of a holdout study | Frozen in the protocol | `N * blocks.step_count * 8000`, minimum `N * blocks.step_count * 2000` |
| `adoption_strictness` | Tier selecting holdout blocks, guardrail blocks and minimum episodes | Owner setting | `standard` (30 holdout blocks, 12 guardrail blocks, 30 minimum episodes) |
| `adoption_inconclusive_retry_limit` | New-data retries of the same candidate after `inconclusive` | Project parameter table | 2 |
| `research_screen_min_blocks`; `research_screen_min_episodes_per_arm` | Screening sample minima; below them a screening is `inconclusive` | Project parameter table | 30; 30 |
| `budget.max_model_spend_usd`; `budget.max_model_tokens` (campaign protocol) | Per-campaign spend cap on charged endpoints and per-campaign token ceiling | Frozen in the campaign protocol | 10 USD; 100000000 tokens |
| `adoption_monthly_assessment_spend_cap_usd` | Monthly cap across adoption evaluations and guardrails | Owner setting | Set by the owner; a zero cap queues a charged-endpoint assessment |
| `statistics.seed` | Seed for the bootstrap interval only | Frozen in the protocol | The string `protocol_digest` |

## Checklist

- [ ] Every record is serialised with the canonical JSON rule, with absent optional fields omitted and no `null`.
- [ ] Every digest is the lowercase hexadecimal SHA-256 of the canonical JSON of the record without its digest field, and is recomputed on read.
- [ ] The protocol was frozen and hashed before any holdout data was opened.
- [ ] A changed bound source caused a refusal or a new study, not an edited record.
- [ ] The three splits are disjoint, on the step open grid, separated by at least `embargo_steps`, and bound by the manifest digest.
- [ ] No screening, research or other non-holdout process can load a holdout-role file.
- [ ] The card snapshot excludes cards created, retired or sourced after the cutoff and both arms load the same snapshot.
- [ ] Blocks are on the fixed grid, `d_b` pairs the same block across arms, and episodes inside a block are not treated as independent samples.
- [ ] The four required guards are present with their fixed relations, and no guard can pass a candidate.
- [ ] Every holdout look appended a look line before data was read, including failed, invalid and inconclusive looks.
- [ ] `look_index` is consecutive from 1 across the installation and no command resets or deletes a line.
- [ ] `alpha_budget` equals the effective `study_alpha` frozen on the first line and every `alpha_used` replays from settled discoveries only.
- [ ] The next look line was appended only after the preceding look had a committed terminal outcome.
- [ ] Validation looks and holdout looks are in separate ledgers and guardrail observations consume no look index or alpha.
- [ ] The `p_value` is the analytic paired Student t tail with no resampling floor; bootstrap supplied only the interval.
- [ ] A decision rests on a holdout evaluation record, a verified independent verifier result and a governance decision.
- [ ] The independent verifier recomputed the verdict from raw records and empty state with no model input.
- [ ] A verifier mismatch, verifier failure or modified record failed closed and was not repaired.
- [ ] Failed, aborted, invalid and superseded runs are kept and never pooled.
- [ ] Live results are reported as observational only and are never used as a control arm.

## Common ways this goes wrong

### A look is not recorded

What happens: holdout data is opened and evaluated without appending a look line; the next look computes `alpha_k` from the wrong index and discovery set, the ledger replay no
longer matches, and the unrecorded look hides multiplicity from every later threshold. Why: `alpha_k` depends on the global `look_index` and on committed discoveries, and the
ledger is the only record of how many times holdout data was used. Rule that prevents it: append the look line first under the evidence-root lock, before any holdout read;
every look counts even when failed, invalid, inconclusive or blocked; an evaluation with no matching look line refuses and writes nothing.

### The same holdout is used again and again

What happens: the same sealed segment is re-opened, or the ledger or its alpha budget is reset for a new attempt; the p values are no longer independent or conditionally
super-uniform, and repeated looks on the same data produce correlated small p values. Why: the LORD++ guarantee assumes each candidate uses a segment not used before and is
frozen before the segment opens, and the ledger state carries all prior discoveries. Rule that prevents it: each candidate uses a sealed segment not used before and frozen
before it opens; the ledger is append-only, never reset and never widened; `alpha_budget` is frozen at the first line and later owner changes to `study_alpha` do not alter it.

### Thresholds move after the data is seen

What happens: `min_effect`, a guard threshold, `sample.min_blocks`, `study_alpha` or the block grid is changed once results are visible; the pass condition silently widens
and the size of the test is no longer the registered one. Why: the threshold and the block definition determine the test, and choosing them after seeing data turns an
evaluation into a search over thresholds. Rule that prevents it: the protocol is frozen and hashed before the holdout is opened; any change to a threshold, guard, sample or
question is a new study; a change to `study_alpha` after the first ledger line is recorded in the audit but leaves the frozen `alpha_budget` unchanged.

### A finite-resample p value is compared with the online threshold

What happens: a p value computed from a finite number of bootstrap resamples is compared with a threshold that decays as the look index grows; the resampling procedure has a
smallest attainable p value, so once `alpha_k` falls below that resolution no candidate, however strong, can pass and the sequence enters an absorbing state. Why: the online
threshold has no floor, while a finite resampling estimate does. Rule that prevents it: bootstrap resampling supplies only interval bounds; `p_value` is the analytic one-sided
paired Student t tail, independent of `B`, and the verifier recomputes it from `d_b` with the fixed algorithm.

### A prediction hit is used as a promotion gate

What happens: the model's frozen prediction about the effect is treated as a gate that can pass or veto a candidate; a model reply then decides something only the controller
may decide, and a fortunate guess is rewarded as evidence. Why: the prediction check is diagnostic; gates, verdicts and nominations are deterministic controller outputs, and
model replies never set a threshold, metric, option state or verdict. Rule that prevents it: the prediction verdict is computed independently of the gates and never changes a
gate status, option state, screening verdict or nomination; a candidate can pass the gates with a refuted prediction and fail them with a supported prediction.

### Live data is used as a control arm

What happens: live results are compared with a candidate or a baseline as if they were a paired experiment, or a live window is treated as holdout evidence; conditions, model
behaviour and operating limits differ between the arms, so the comparison measures the difference in conditions rather than the change. Why: live performance is observational; a
`live_performance` review has no arms, no primary metric and no guards, and is never decision-grade evidence. Rule that prevents it: a candidate is compared only in a
registered paired protocol on the holdout, and after activation only in a fixed-block guardrail on guards and integrity; live data reaches research only as an offline evidence
snapshot and deterministic trigger records, never as an evaluation split; live performance is reported as recorded outcomes, never as controlled uplift.

### Screening is treated as an approval test

What happens: a screening record made on the validation split is cited as evaluation or decision evidence, or a screening pass is read as permission to activate; screening
reuses validation ranges and baseline arms, so its p values are correlated and overfitting is likely. Why: screening records are `decision_grade: false`; the validation look
ledger's `alpha_used` is a threshold budget only and carries no false-discovery bound. Rule that prevents it: a screening pass is only a nomination; approval requires a
holdout evaluation under a frozen protocol, a verified independent verifier result and a governance decision.

### A guard or a descriptive slice is used to pass a candidate

What happens: a passing guard threshold or a favourable descriptive slice is quoted as evidence of improvement, or a guard is given a relation supplied by the protocol. Why:
guards can only fail a candidate and never pass one; descriptive slices carry no p value and no adjustment and never change the verdict. Rule that prevents it: only the
registered primary metric can pass a candidate; guard relations come from the fixed table and an unknown, duplicate or relation-bearing entry is rejected; diagnostics never
change the verdict.

### Failed runs are re-rolled or pooled

What happens: an arm with a poor result is run again and the best run is reported, or attempts and failed runs are averaged into the final statistic. Why: the variance of a
model arm is part of the measured difference; a re-roll or a pooled failure biases the estimate and hides the failure. Rule that prevents it: every model response is recorded
and no arm is repeated or re-rolled to obtain a better result; additional attempts are separate failed attempts; failed, aborted and invalid runs stay with their logs and are
never pooled; a superseded record is moved unchanged.

### Records are edited after the fact

What happens: a digest, threshold or result is corrected in place so that a later check passes; the digest chain breaks, the independent verifier returns `mismatch`, and the
history of what was decided is lost. Why: the design treats records as immutable and reconstructs every decision from raw records. Rule that prevents it: freeze canonical JSON
and refer to it by digest; a correction is a new record and a superseded record is kept with its bytes and digest; a verifier mismatch fails closed, is never repaired and
never activates a version.

### The paired protocol is applied where only one arm's outcome exists

What happens: a project has an outcome only for the decision that was actually made (a reply a person
graded, a repair whose effect was observed), and it still tries to compare a candidate arm against a
baseline on the same recorded history; the candidate arm has nothing to score, so the comparison is
either not computed or silently rests on one arm. Why: a paired replay needs an outcome rule that
yields a result for any decision, not only for the decision taken in history. Rule that prevents it:
`01-model-and-boundaries.md` section 6 requires one of three means - recorded input that does not vary
with the decision, a deterministic simulator fixed in the version the protocol binds, or a blind
judgement of the output of each arm under a registered rule (`02-experience-store.md` section 2.2) -
and all three still use the paired protocol of this article. A project that has none of them has no
evidence protocol here; it builds one of the three means first.
