# 01 Model and boundaries

This article defines the four evolution layers, the roles of model, controller and owner, the two
evidence grades, the invariants, the record skeleton and the cases in which a project should not adopt
these mechanisms. It leaves the experience store and the efficiency metric to
02-experience-store.md, governed targets and records to 03-governed-change.md, canonical JSON and
statistics to 04-evidence-and-statistics.md, research to 05-auto-research.md, operating modes to
06-operating-modes-and-autonomy.md and safety to 07-safety-and-reliability.md.

## 1. Four evolution layers

**Where these rules come from.** The rules in these articles generalise the frozen design of a
self-evolving trading system, called the reference design. That design was frozen after independent review but has
never been implemented or run; every rule here was written to be
implementable and checkable, and none has been tested in production. Read the guide as a design to
adopt and verify, not as a record of measured results. Where the reference design gave a default, it
appears as an example or an assumption; where it answered only for a system that holds value at an
external service, the article says so and leaves the rest to the adopting project.

Self-evolution acts on what the system retrieves and on governed content. It never changes model
weights. The reference design declares three layers; each names what changes, its feedback signal, its gate,
its measure and its reversal path, and a fourth candidate, model weights, is declared not to be a
layer.

| Layer | What changes | Feedback signal | Gate | Measure | Reversal |
|---|---|---|---|---|---|
| Retrieval | Which stored cards are selected for a decision request | Engine outcome labels and execution quality of the source episodes | Pure selection function with mandatory retrieval filters | `self_evolving_efficiency` | Card-policy rollback; retirement of individual cards |
| Card content | New cards from closed episodes; condensed text from compression | Episode records and outcome labels | Extraction and compression schemas and validation | `card_extraction_report` evidence record cited by the evaluation record's `diagnostics.card_extraction_report_id` | Retained card revisions; retirement |
| Governed content | Card policy, prompt text, knowledge text, provider configuration | Held-out replay evaluation against the active baseline | Proposal, evaluation, governance decision, activation, monitoring | `governed_change_uplift` | Rollback to the previous active version |
| Model weights | Nothing: declared not to be a layer | None | None | None | None |

Rules:

- A layer is declared only when all five fields are named: what changes, feedback signal, gate,
  measure and reversal path. A change with no gate or no reversal path is not a layer and does not
  enter the system.
- A layer's gate is a deterministic check or validation rule computed from recorded state or record
  content. It never reads model-written text.
- Model-written text is an audited output field only: a decision's reason and effect description, and
  a card's narrative. It is excluded from every computation and verdict, including outcome labels,
  outcome metric values, side classification, ranking keys, quotas, retirement and evaluation
  metrics. Text reaches a prompt only as the rendered text line of its block.
- Changing model weights is outside the model. A change of provider, model or reasoning effort is
  governed content, carried by the provider configuration target and evaluated like any other
  governed change.

## Example: the four layers in a trading system

This section is an example. It describes a single-account system that decides on each closed step
whether to open, hold or close a position on one exchange, with a language-model decision and a store
of experience cards.

| Layer | What changes in this system | Feedback signal | Gate | Measure | Reversal |
|---|---|---|---|---|---|
| Retrieval | Which stored experience cards are shown in the prompt for a decision request | The engine's outcome label in R for the source episode and its execution quality | The deterministic selection function with market isolation and time guards | `self_evolving_efficiency`: paired holdout comparison with cards on and cards off | Card-policy rollback; retirement of individual cards |
| Card content | A new card extracted when a position closes; a condensed narrative after compression | The closed episode record and its label | Extraction and compression schemas, slot rules and validation | `card_extraction_report` cited by the evaluation record | Earlier card revisions are kept; retirement rule |
| Governed content | Card policy (quotas, weights), prompt text, knowledge text, provider configuration (endpoint, model, reasoning effort) | Paired replay on a sealed historical holdout, candidate against the active baseline | Proposal, frozen adoption plan, holdout evaluation, independent verifier, governance decision, activation, monitoring | `governed_change_uplift` | Rollback to the previous active version; automatic rollback when a monitoring guard fails |
| Model weights | Nothing | None | Not a layer | None | None |

The model writes a reason in each decision and a narrative in each card. The outcome label in R, the
card's side classification, its ranking position, quotas, retirement and every evaluation metric are
computed from records without reading that text. Changing the model or endpoint is a governed change
of the provider configuration; the model itself is never trained.

## 2. Who decides: model, controller and owner

Three roles divide every decision. A fourth term, the operator, names the agent or person who runs
commands and may intervene within the roles defined in 06-operating-modes-and-autonomy.md section 8.

| Role | Does | Never does |
|---|---|---|
| Model | Proposes a draft, critiques a draft, writes a retrospective or narrative text; its reply is untrusted until validated | Sets a threshold, metric, option state, gate, verdict, ranking key or state; approves or blocks a change; writes a label or an outcome |
| Deterministic controller | Validates replies against schema; computes labels, thresholds, comparisons, metrics, states, verdicts, nominations and gate outcomes; its outputs are recorded through the application services that write records | Asks a model to decide anything; lets model text enter a computation |
| Owner, a person | Sets the one-time policy values; may use the optional interventions; supplies what only a person can provide; resolves the owner-only items | Approves or rejects an individual candidate, activation, promotion, rollback or recovery |

Whether a step needs a person is decided by one question: is this a per-case approval? The system has
no per-case human approval and no switch that makes a change take effect only after a person
confirms it. A step is either computed by the controller from pre-registered objective thresholds and
recorded evidence, or its condition is one that objective data cannot decide and is listed below as
owner-only. A person may press a stop and is then the one who clears it, but no automatic action
waits for a person to take effect.

### Where a person appears

People appear in exactly three places.

| Place | What it covers | When it applies | Effect on automation |
|---|---|---|---|
| One-time policy settings | Values evaluation data cannot derive: the cumulative-harm ceiling, the highest mode automatic promotion may reach, adoption strictness, study alpha and a monthly cap on assessment spend | Set once; changed only by a recorded owner setting change | Sets the bounds automation works within. Lowering the highest automatic mode blocks new promotions, freezes automation and triggers demotion to the lowered mode |
| Optional interventions | Always available and never required: an operator stop, pause, lower mode, content rollback, freeze or unfreeze automation, start or stop a research campaign, a manual decision, a reconciliation request | At any time, by a person or the operator | A person-pressed stop is cleared only by a person. A freeze blocks automatic promotion and automatic content adoption, and never blocks a hard stop, automatic demotion, automatic rollback, a protective action or an emergency shutdown |
| What only a person can supply | Credentials, funds, accounts, hosts, networks, deployment, measurements obtainable only from a real environment, an independent authoring and comparison process, external disaster recovery | Only when the input is missing | After the supply, start-up validation and recovery checks run automatically and record their result in the governance record |

A change to a policy setting is written with the old value, the new value, a revision and an identity,
and is notified. A risk-limit change is held as configuration, alters the effective configuration
digest and invalidates earlier gate decisions and evidence. For modes that carry real consequences,
the owner must set the highest automatic mode above its default and a positive cumulative-harm ceiling
(in the reference design the monetary loss budget); an unset or non-positive ceiling forbids those modes. The other settings ship with usable defaults.

### The owner-only items

Some conditions cannot be settled from objective data. The system stays in its safe state and hands
them back to the owner instead of inventing a rule.

| Situation | Why objective data cannot decide | What the owner does |
|---|---|---|
| An external item that cannot be attributed to the system | Ownership cannot be proven from data | The system never touches it; the owner removes or closes it outside the system, and after a fresh snapshot shows none an operator resume with the clear argument clears the latch (`06-operating-modes-and-autonomy.md` section 8; `07-safety-and-reliability.md` section 7) |
| A partially attributable item | Ownership cannot be proven from data | The owner decides through the single resolving command (`acknowledge_partial` or `adopt_external_terminal`; `07-safety-and-reliability.md` section 7) |
| A state that cannot be confirmed to be at rest | An empty state cannot be certified while the external state does not confirm it | The owner restores and confirms the state |
| An exhausted cumulative-harm ceiling | The tolerance for further harm belongs to the owner | The owner raises the ceiling or leaves the system halted |
| Accounting still pending across a day boundary with no external statement | No internal record can settle it | The owner obtains the statement or leaves the item blocked |
| A supplier that reports no usage data | Calls cannot be accounted or costed | The owner changes the configuration or the supplier |
| Defining a new threshold, data domain or governed object | A policy choice, not a measurement | The owner sets it once |
| Out-of-band log or host corruption | Backup and restore are human operations | The owner restores from backup |

### Automatic and person-required actions

| Action | Decided by | Person's part |
|---|---|---|
| Validate a model reply and apply it within its schema | Automatic: controller validates and applies or rejects | None |
| Screen a candidate on the validation split | Automatic: research controller | None |
| Freeze the adoption plan and evaluate a candidate on the holdout | Automatic: adoption controller under the frozen protocol | None |
| Verify a governance decision | Automatic: independent verifier recomputes from raw records | None |
| Adopt, activate or roll back governed content | Automatic: controller on objective evidence; a monitoring guard failure rolls back | None, except an optional manual rollback |
| Promote or demote an operating mode | Automatic: mode gate, never above the owner's ceiling | None |
| Halt on a hard stop, latch or block | Automatic: controller | None |
| Clear a stop a person pressed | Person: the operator | Required: only the person clears it |
| Set a policy value that data cannot derive | Person: the owner | Required once |
| Supply a credential, funds, a host or a deployment | Person: the owner | Required when missing |
| Resolve an owner-only item | Person: the owner | Required, only where objective data cannot decide |

Rules:

- In every automatic row the step runs and takes effect without a person. No row asks a person to
  accept or reject one case.
- A human-pressed stop is latching: automation never clears it, and a freeze never blocks a hard
  stop, automatic demotion, automatic rollback, protection or an emergency close.
- An owner-only item is not an approval of an automatic decision. It is a condition objective data
  cannot settle, and the system does not proceed past it until the owner settles it.

## Example: the owner's three places in a trading system

This section is an example. It describes the same single-account trading system once it may hold real
money on an exchange, after its demo checks have passed.

One-time policy settings. The owner writes a small settings file once and changes it only through an
audited command: the highest mode automatic promotion may reach (default: the demo mode), the total
cumulative-harm ceiling (in the reference design a loss budget in USD, no default; unset or zero refuses promotion to the two real-consequence modes), the
adoption strictness (default `standard`), the study alpha and a monthly cap on adoption assessment
spend (default zero, so charged assessment calls pause until the owner raises it; a free endpoint is
unaffected). Lowering the highest mode below the current mode blocks new promotions, freezes
automation and triggers demotion to the lowered ceiling.

Optional interventions. The operator may at any time press the kill switch, pause, lower the mode,
roll back content, freeze or unfreeze automation, start or stop a research campaign, issue a manual
decision or request reconciliation. A stop a person pressed is cleared only by a person. A freeze
blocks automatic promotion and automatic content adoption, and never blocks a hard stop, automatic
demotion, automatic rollback, protection or an emergency close.

What only a person can provide. Exchange credentials, funds, a dedicated sub-account, hosts and
deployment, demo acceptance records measured by an opt-in harness, real-endpoint provider contract
records, the independent authoring and comparison of prompt and knowledge text, and external disaster
recovery.

Owner-only items in this system. An order or position in the dedicated sub-account that cannot be
attributed to the system (the system never touches it; the owner closes it in the exchange interface
and clears the latch after a clean snapshot); a partially attributable order; a flat state that cannot
be confirmed; an exhausted cumulative-harm ceiling; accounting still pending across a UTC day boundary with no
exchange statement; a supplier that reports no usage data; a new threshold, data domain or governed
object; and log or host corruption recovered from backup.

What does not exist in this system. No per-order confirmation, no manual promotion command, no accept
review of a candidate, and no switch that delays activation until a person confirms it.

## 3. Two evidence grades

Evidence has two grades, and the difference is enforced by record fields and resolvers, not by
convention.

| Grade | Data it reads | Record and proof | Consumed resource | May support |
|---|---|---|---|---|
| Screening | Validation split only | Screening record `{campaign_id}/scr-nnnnnn` marked `decision_grade: false`; validation look ledger | Validation look index and its `alpha_used` budget; no false-discovery-rate bound is claimed | Ordering the shortlist and at most one nomination per campaign |
| Decision-grade | Holdout, under a frozen protocol | Holdout evaluation record `eval-nnnnnn`; independent verifier result `verified`; governance decision `gd-<16 hex>` | One global look index and the alpha that index implies, on the shared look ledger | Adoption and activation of governed content. A promotion uses its own mode-gate ledger, a rollback cites a monitor record, and a demotion needs no gate (`04-evidence-and-statistics.md` section 4; `06-operating-modes-and-autonomy.md` section 3; `03-governed-change.md` section 5) |

Rules:

- A screening record is never evaluation or decision evidence. Screening reads the validation split
  that search itself reuses, so its result filters candidates and cannot carry a decision. Its
  `decision_grade: false` marker is machine-checked: a governance decision that cites a screening
  identifier is `invalid`, because a screening identifier never resolves as an evidence identifier.
- Decision-grade evidence is the conjunction of three things: a holdout evaluation record written
  under a frozen protocol, an independent verifier result of `verified`, and a governance decision. A
  verifier result of `mismatch` makes the decision `invalid` and changes no active version, active
  pointer, mode or state.
- The protocol is frozen before the first run and bound by its digest; the adoption plan is frozen
  before any decision-grade data is read; the look line is appended to the shared append-only look
  ledger before the holdout is opened. Every look takes the next index and the alpha that index
  implies under online false-discovery-rate control, defined in 04-evidence-and-statistics.md
  section 4.
- Every terminal outcome of the adoption flow writes a governance decision with verdict `pass`,
  `fail`, `inconclusive`, `invalid` or `blocked`; a registered study without adoption writes an
  evaluation record only. A governance decision is an objective program result (`decided_by:
  auto_rule`); the only person-decided governance decision is an optional manual rollback.
- Prediction and promotion are scored separately. A candidate freezes a falsifiable numeric
  prediction before measurement; the controller computes the prediction verdict independently of the
  gates; the prediction verdict is diagnostic and never changes a gate status, option state,
  screening verdict or nomination. A candidate can pass the gates with a refuted prediction and fail
  them with a supported prediction.
- Live performance is observational: it is reported as recorded outcomes, never as a controlled
  uplift, and it never becomes an evaluation split. It reaches research only through an offline
  evidence snapshot and deterministic trigger records (`05-auto-research.md` section 9.3).
- A result speaks about its registered holdout and protocol only. A different data range,
  configuration or block definition is a different protocol, and no result is a claim of improvement
  beyond it.

## 4. Boundaries and invariants

Each statement below is an invariant, written so that a test, an architecture guard or a record check
can decide whether it holds. An adopting project may add constraints and chooses its targets and
parameters (listed at the end of each article), but these invariants are not options: a design that
breaks one of them is not an instance of this model. Where a later article applies the same rule in
more detail, that article owns the detail.

1. Offline research runs only under the `offline` configuration and only through its own commands. No
   research command starts in another mode, and no session process starts research.
2. Research never reads the holdout. Only the adoption controller under its frozen protocol, or a
   registered study opened by an operator, opens holdout data, and only after appending its line to
   the look ledger.
3. Research constructs no external-effect adapter and resolves no credential for, and calls no method
   of, an external-effect or account service; the language-model endpoint is not such a service
   (`05-auto-research.md` sections 1 and 6).
4. Research never writes the active pointer, governance decisions, evaluation records, activation
   records or mode records. It hands at most one nomination per campaign to the adoption flow; the
   owning application services, the single writers of those records, write them (`05-auto-research.md`
   section 11).
5. Model output never enters a verdict, threshold, metric, state, ranking key or nomination. A reply
   is untrusted until validated against its schema; an invalid deciding reply is rejected and takes
   the hold path, and an invalid content reply is rejected without holding the decision path
   (`02-experience-store.md` section 4.2; `07-safety-and-reliability.md` section 8).
6. Every automated step is replayable and recomputable offline. The research controller's
   verification command recomputes every controller decision with no model call and no external
   call; the independent verifier recomputes digests, statistics, thresholds and traceability from
   raw records and an empty state, without calling a model.
7. Every committed research step is one canonical JSON file, written atomically and digest-chained
   to the previous step. A resume skips committed steps and never repeats a committed model call; a
   reserved call with no committed result is settled once as failed (`call_interrupted`) at its
   reservation cost and never reissued (`05-auto-research.md` section 7.2).
8. The event log is the source of truth. Input events are recorded before they are applied and
   effects before they are dispatched; replay reproduces the same state, and snapshots are
   rebuildable.
9. The kernel is deterministic and pure: no clock, threads, input or output, randomness or model
   dependency. Simulation and real operation are assembled from the same kernel by substituting four
   adapters (data, execution, clock, decision source) and differ nowhere else.
10. Every activation has a previous version to roll back to and a governance decision that names it,
    except a target's first install, which is recorded by its bootstrap decision
    (`03-governed-change.md` section 1.4).
    A candidate is frozen by its digest before evaluation and never edited afterwards.
11. The look ledger is append-only, permanent and shared across the installation; it is never reset,
    deleted or widened. Every look takes the next index and the alpha that index implies.
12. Live performance never becomes an evaluation split. It reaches research only as an offline
    evidence snapshot and deterministic trigger records built from allowlisted structured fields and
    record identifiers.
13. Recovery keeps the same run identifier, directory and counters; it never resets state and never
    repeats an external effect already committed.
14. Every governed value reaches the kernel as an input event, is stored in state, frozen in
    snapshots and rebuilt by replay. The kernel never reads a file to learn a governed value.

## 5. Records and statement classes

Records are immutable objects referenced by identifier or digest (the reference design stores each as
a file). Each proposal, evaluation, decision and evidence item is written first and referenced
afterwards by its identifier or digest; a later record points to an earlier one instead of editing it.
The one exception is a proposal's lifecycle fields `status`, `evaluation_id` and `decision_id`
(`03-governed-change.md` section 3.1).

| Record | Identifier form | Written by | Purpose |
|---|---|---|---|
| Event log | contiguous run-wide `event_seq` | event-log writer | Ordered, checksummed append-only input and effect events; source of truth for state |
| Proposal | `prop-nnnnnn` | research host or operator proposal command | A recorded request to change one governed target; status `draft`, `evaluating`, `evaluated`, `activated`, `rejected` or `rolled_back` |
| Candidate | its digest (`candidate_digest`); in research `{campaign_id}/cand-nnnnnn` | research controller or proposal store | A frozen proposed change, evaluated as a unit |
| Screening record | `{campaign_id}/scr-nnnnnn` | research controller | One validation screening; always marked `decision_grade: false` |
| Evaluation record | `eval-nnnnnn` | evaluation command | One evaluation of a frozen protocol: metrics, guards, verdict, digests and look index |
| Independent verifier result | object embedded in the governance decision | separate verifier executable | Recomputation from raw records and empty state; result `verified` or `mismatch` |
| Governance decision | `gd-<16 hex>` | application | Immutable record of an adoption, activation, rollback, promotion, demotion, block, recovery or bootstrap |
| Activation log | append-only log; entries `act-nnnnnn` | application | Every activation and rollback: target, version, previous version, cause and decision identifier |
| Look ledger | append-only log; one line per look, index `1, 2, ...` | study registration and adoption controller | Every holdout look: look id, index, alpha used, the bound digests and record digest (the verdict is found through the look id) |
| Research step | digest-chained canonical JSON file | research controller | One committed step of a campaign; its digest chains to the previous step |

Identifier and digest rules:

- An identifier that replay must reproduce is deterministic: event-derived identifiers come from
  per-stream monotonic counters and never wrap, reuse or truncate a value; exhaustion rejects the
  action with a recorded reason.
- An identifier created outside replay is store-assigned (`prop-nnnnnn`, `eval-nnnnnn`,
  `act-nnnnnn`), allocated per campaign from the committed step chain (`{campaign_id}/scr-nnnnnn`,
  `{campaign_id}/cand-nnnnnn`; `05-auto-research.md` sections 7.4 and 7.5) or derived from the
  record itself (`gd-<16 hex>`). A governance decision identifier
  is `gd-` followed by the first 16 hexadecimal characters of the SHA-256 of the canonical JSON of
  the record body without `decision_id` and `record_digest`; `record_digest` then covers the complete
  record including `decision_id`.
- Every governance record is listed in one append-only governance index. Superseding a record moves
  it unchanged and keeps it resolvable under its identifier.
- Canonical JSON and the digest rule are defined once in 04-evidence-and-statistics.md section 1.
  The consequence used here: a digest names the exact bytes of a record with its digest field
  omitted; a record is frozen before its digest is cited; if a bound source changes, the evaluation
  runs again, and an existing record is never edited to match.

Statement classes:

A design record written on these mechanisms uses four classes. Each sentence states which class it
belongs to, so a reader can tell what it rests on.

| Class | What it says | How it is written |
|---|---|---|
| Fact | Something that exists or happened and can be checked | With its source: record identifier, document and section, fixed revision with path and line, or public citation and access date. A number without a source is not a fact |
| Design decision | A rule the project chooses to implement | With the choice, the reason for it, and the rejected alternative |
| Assumption | Taken as likely but not verified | Marked `(assumption)` at the end of the sentence, or listed under `Assumptions` in the section that relies on it. A parameter value with no measurement is an assumption |
| Unverified | Claimed but not checked | Written as unverified. No gate, threshold or governance decision rests on it; it is verified or removed before the decision that would use it |

Rules:

- A fact without a source is written as unverified, not as a fact. A fact copied from another
  document carries that document and section.
- A design decision without a rejected alternative has not been compared with anything and is not a
  decision record.
- No gate, threshold or governance decision rests on an unverified statement.

**Terms and statement classes used across the articles.** Every statement is a rule, an example or
an assumption. Rules are plain text; an example sits in a section whose heading starts with
`Example:` and is not normative; an assumption is marked `(assumption)`. The words below are defined
here once; the other articles and `06-operating-modes-and-autonomy.md` section 1 use them, and the
five operating modes take their names and their table from that section.

- The **outcome value** is the measured result of one episode in the project's own unit.
- A **time step** is one cell of the project's declared equal grid: an interval of its `step_ms`. A
  system driven by events chooses the step length and assigns each event to the step that contains
  its time; a step may hold several events or none.
- The **partition subject** is the object whose data must not mix with another's, and the
  **granularity** is its smallest unit.
- An **external service** is the service the system acts on outside its own boundary (the reference
  design's venue). An **input feed** is the data the system reads from it, and a **command** is an
action sent to it.
- An **external effect** is any command that leaves the system and changes something outside it.
- A **holding** is what the system holds at the external service (the reference design's positions);
  a system that holds no value there has no holding.
- A **non-terminal item** is an external effect the system has sent whose final state the external
  service has not yet confirmed, including an item the service reports as working and a command whose
  outcome is unknown.
- **Exposure** is the set of holdings and non-terminal items together; exposure is empty when there is
  no holding and no non-terminal item. Where a quantity is compared against a limit, the project
  declares how it measures it; only a system that holds value has an **exposure size**, and a project
  that holds none names its own limits with its own names and units.
- **Flat** means no holding, confirmed by the external service (for a system that never holds value, a
  state snapshot of the external service showing none); a working item does not affect flat.
- The **value** is the measure of what the system holds at the external service (balances, holdings,
  accounts). It is not the outcome value; a project that holds nothing there has no value.
- An **intent** is a proposed action with an external effect, before it passes the check chain of
  `07-safety-and-reliability.md`. By purpose an intent is one of three classes: an **increasing
  intent** creates or enlarges exposure; a **reducing intent** cancels or reverses an external
  effect; a **protective intent** stops or limits harm already present or imminent. A **protective action** is the
action a protective intent commands. `07-safety-and-reliability.md` section 1 classifies each intent from its
action, purpose, target item and modified values, and a stop lets only reducing and protective intents through.
- The **low-risk mode** is `simulated`.
- The **cumulative-harm ceiling** is the owner-set upper bound on cumulative irreversible harm that
  an automatic system may cause before it must stop (in the reference design the loss budget); harm is
  measured in the project's own unit, and
  which events consume the ceiling and how each is counted is a closed rule the project declares in
  its parameter table (`07-safety-and-reliability.md` section 1).

Each term is defined here once; the other articles use it. A number is a rule only when a rule names
it as a required bound; a value that depends on the project is a parameter in the article's parameter
table, and a reference default is an example or an assumption, never a rule.

## 6. When not to adopt

Adopt these mechanisms only when the project can satisfy all of the following:

- name a primary metric and guards that the controller can compute from recorded outcomes without
  calling a model;
- split data into training, validation and holdout, and keep the holdout unopened except for a
  decision-grade look;
- run a deterministic controller and an independent verifier that recomputes a verdict from raw
  records and an empty state;
- record every input before applying it and every effect before dispatching it;
- keep a previous version and a rollback path for every governed change;
- replay both arms of a paired comparison on the same recorded input: an outcome rule must yield a
  result for any decision, not only for the one made in history. Any one of three means satisfies
  this: (1) an outcome rule that depends only on the decision itself and on recorded input that does
  not vary with the decision - the reference design computes an episode outcome from the decision's
  action and the input recorded after it (an assumption: the system's own actions do not change those
  recorded inputs); (2) a deterministic simulator that yields an outcome for any decision, its identity
  and parameters fixed in the version that the registered protocol binds (an assumption: it matches
  the real environment; the mode ladder's gates test the real consequences); (3) a judgement of a
  person, under a registered rule, of the output of each arm, made without knowing which arm produced
  which (`02-experience-store.md` section 2.2). All three still use the paired protocol of
  `04-evidence-and-statistics.md`.

If any condition is missing, fix that condition first. A project whose outcome exists only for the
decision actually taken and that has none of the three means has no evidence protocol here: the guide
gives no other one, and decision-grade evidence is only what the definition of section 3 names.
Model-driven change without an objective gate is not self-evolution under this model.

Do not introduce the following, even when a source design, a paper or a model suggests it:

| Mechanism not to introduce | Why not |
|---|---|
| A model as judge | The verdict would rest on untrusted, non-reproducible text. A model may propose, critique and retrospect; every gate, metric, state and verdict is computed by the controller from records |
| Live data used as an evaluation split | Live data has no baseline arm, is not repeatable and cannot be reversed; it is observational. It may seed research topics through an offline snapshot and deterministic triggers, never serve as evidence |
| A screening record cited as decision-grade evidence | Screening reads the validation split, which search reuses and consumes. A record marked `decision_grade: false` never supports adoption, and a decision citing one is invalid |
| Research running inside the live process | That puts model-driven search on the path that carries consequences. Research is a separate offline subsystem, runs only in the `offline` configuration and writes directly only under its own root |
| Automatic activation without a reversal path | An error would have no bounded undo. Every activation needs a previous version, a governance decision and automatic rollback when a monitoring guard fails |
| An unbounded candidate space | Options that cannot be enumerated cannot be compared fairly, replayed or budgeted. The option domain is finite and frozen before the first screening; free-form prompt, knowledge or model text and safety or cost parameters stay outside automatic search |
| "No improvement found" written as "the ceiling is reached" | Finding no better option in a finite domain says nothing about the domain's limit. Terminal states distinguish `closed` (every option has a decisive outcome), `blocked` (missing, inconclusive or invalid evidence), `budget_exhausted` and `invalid`; a capacity certificate is used only where the domain has a provable bound |
| A free-text or unbounded memory of past attempts | It cannot be rebuilt from records and would enter decisions as unreviewed text. A bounded index derived from committed records may only order the next shortlist |
| New kernel event types for research, or a second process with its own storage | Research changes no kernel state and needs no new event. Keeping it off the kernel path keeps replay and the operating boundary intact |

## Parameters to set for your own project

| Parameter | What it controls | Set by | Reference default (example) |
|---|---|---|---|
| Governed change targets | The closed list of targets a governed change may modify | project design | `card_policy`, `prompt`, `knowledge`, `provider_config` |
| Places where a person appears | The complete list of one-time settings, optional interventions and human-only supplies | owner and project | Highest automatic mode, the cumulative-harm ceiling (the reference design's loss budget), adoption strictness, study alpha, monthly assessment cap; kill switch, pause, lower mode, rollback, freeze, research start and stop; credentials, funds, hosts |
| Risk limits | Limits checked before an external effect is allowed | owner, held as configuration | No reference default |
| Highest mode automatic promotion may reach | The ceiling the mode gate may promote to; lowering it freezes promotion and triggers demotion | owner | The `demo` mode |
| Cumulative-harm ceiling | Upper bound on cumulative irreversible harm, in the project's own unit, consumed before the system stops; unset forbids the modes with real consequences | owner | No default; must be set explicitly |
| Adoption strictness | Which pre-registered evidence and guardrail profile an adoption uses | owner | `standard` |
| Study alpha | The level from which the false-discovery-rate budget is frozen on the first ledger line | owner | A value fixed by the project (assumption) |
| Monthly assessment spend cap | Upper bound on adoption assessment spend on charged endpoints; zero refuses charged spend | owner | `0` |
| Owner-only items | Conditions objective data cannot decide and that the system hands back to the owner | project design | Unattributed or unverifiable external state, an exhausted cumulative-harm ceiling, unresolved accounting, supplier with no usage data, a new threshold or object, corrupted logs or host |
| Writer of governance decisions | The single application service that runs the independent verifier and writes governance decisions | project design | No reference default |
| Record store layout | Where records, the governance index, the look ledger, the research root and the active pointer live | project design | No reference default |

## Checklist

- [ ] Every declared layer names what changes, its feedback signal, gate, measure and reversal path.
- [ ] No model-written text enters a label, metric, threshold, ranking key, quota, retirement or
      verdict; a search finds no path from model text to a computation.
- [ ] The model only proposes, critiques and writes narrative text; every gate, metric, state and
      verdict is computed by deterministic code.
- [ ] No step asks a person to approve or reject one case, and no switch delays an automatic action
      until a person confirms it.
- [ ] Every place a person appears is a one-time policy setting, an optional intervention or a
      human-only supply; the owner-only list is written and closed.
- [ ] A person-pressed stop is cleared only by a person, and a freeze does not block hard stops,
      automatic demotion, automatic rollback or protection.
- [ ] Screening records carry `decision_grade: false`, and a governance decision cannot cite one.
- [ ] Decision-grade evidence is the conjunction of a holdout evaluation under a frozen protocol, a
      verifier result of `verified` and a governance decision.
- [ ] Prediction verdicts are computed separately from gate outcomes and change no gate status,
      option state or nomination.
- [ ] Offline research runs only in the `offline` configuration, never reads the holdout, holds no
      external credential and writes no active pointer.
- [ ] A look line is appended to the look ledger before holdout data is read, and the ledger is never
      reset, deleted or widened.
- [ ] Every automated step can be recomputed offline from raw records without a model call.
- [ ] A resume skips committed steps and never repeats a committed model call.
- [ ] Every activation has a previous version and a governance decision, and a monitoring guard
      failure rolls back automatically.
- [ ] Every statement in the design carries its class: fact with a source, design decision with
      reason and rejected alternative, assumption marked, or unverified.
- [ ] No gate, threshold or governance decision rests on an unverified statement.
- [ ] Every threshold in the design has a source or is named as a parameter in the project's own
      parameter table.

## Common ways this goes wrong

### A person is inserted at every step

What happens: the flow stops at the first candidate because nobody is there to approve it, and
approvals that do arrive become rubber stamps. Why: a per-case approval turns an objective gate into
a queue, and the data for judging a single case is never assembled for a person. Preventing rule: no
per-case approval and no confirmation switch; people appear only in the three places, and objective
conditions are settled by the controller.

### The model output becomes the approval or the source of thresholds

What happens: the verdict cannot be reproduced and can be argued into any outcome. Why: model text
is untrusted and not repeatable; letting it feed a computation lets it set its own standard.
Preventing rule: model text is an audited output field only; thresholds, metrics and verdicts come
from the controller on records.

### Live data is put straight into evaluation

What happens: an apparent improvement cannot be attributed, because there is no baseline arm, the
sample is not repeatable and the change cannot be undone. Why: live outcomes are observational and
entangled with the system's own actions. Preventing rule: live data reaches research only as an
offline evidence snapshot and deterministic triggers; decision-grade evidence comes from the holdout
under a frozen protocol.

### A screening record is promoted to evidence

What happens: a candidate chosen on the validation split is adopted without unseen data, and the
false-discovery rate is uncontrolled. Why: screening reuses one split across many candidates.
Preventing rule: mark every screening record `decision_grade: false`, and have the resolver and the
verifier reject screening identifiers in decisions.

### Research runs inside the live process

What happens: search competes with the path that carries consequences, and model-driven options
enter it unfiltered. Why: the boundary between the research subsystem and the live host is erased.
Preventing rule: research is offline, runs only in the `offline` configuration and writes directly only under
its own root; a nomination crosses to the adoption flow as a record.

### An automatic activation has no reversal path

What happens: the first bad change cannot be undone. Why: there is no previous version, no frozen
candidate digest and no monitoring rollback. Preventing rule: every activation has a previous version,
a governance decision and a monitoring guard whose failure rolls back automatically.

### The candidate space is left open

What happens: screening never ends, the budget is unbounded, and options are not comparable because
the model chooses them from an unlimited set. Why: an open space cannot be enumerated, frozen or
replayed. Preventing rule: a finite option domain fixed before the first screening; free text and
safety or cost parameters stay outside it.

### "No improvement found" is written as "the ceiling is reached"

What happens: an operator concludes that no better option exists in fact, not only in the tested
domain, and stops looking. Why: finding no better option in a finite, sampled domain is not a bound
on the domain. Preventing rule: terminal states distinguish `closed`, `blocked`, `budget_exhausted`
and `invalid`, and none claims a capacity ceiling (`05-auto-research.md` section 7.1).

### The look ledger is reset or widened after a disappointing look

What happens: the false-discovery guarantee is lost and every later threshold is invalid. Why: the
online procedure assumes one permanent sequence of looks. Preventing rule: one append-only permanent
ledger; every look takes the next index and the alpha that index implies; never reset, delete or
widen it.

### A temporary note store grows beside the records

What happens: text that cannot be rebuilt accumulates and begins to influence what is proposed or
accepted. Why: it looks like memory but is neither bounded nor derived from committed records.
Preventing rule: only a bounded index derived from committed records, and it may only order the
shortlist.
