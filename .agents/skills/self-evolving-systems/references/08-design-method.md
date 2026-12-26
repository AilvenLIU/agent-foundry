# 08 Design method

This article defines the recurring failure patterns of self-evolving designs, the rules for designing
and revising their rule text, the scenario walk-through and cold-review practice, and the order in
which to build the mechanisms. It leaves the mechanisms themselves to their owning articles: the
roles, evidence grades and invariants to `01-model-and-boundaries.md` sections 2 to 4, the experience
store to `02-experience-store.md`, the record contract and statistics to
`04-evidence-and-statistics.md` sections 1, 3 and 4, governed change to
`03-governed-change.md` (records, the change flow and the adoption flow), research to
`05-auto-research.md`, modes to `06-operating-modes-and-autonomy.md` (the mode ladder and start-up
recovery) and safety stops to `07-safety-and-reliability.md` (the check chain, hard stops, latches
and reconciliation). It applies to every adopting project. The rules it carries come from a frozen design that has never
been implemented or run (`01-model-and-boundaries.md` section 1), so the method below treats the rule
text itself as the thing to verify.

## 1. The failure patterns

These designs are rule texts, not code. They are revised in place, read by several people and
implemented later, so most defects come from how the text grows rather than from a wrong calculation:
a local fix adds a statement that interacts with existing statements nobody re-read. The patterns
below recur; each row gives the symptom, why it happens and the practice that prevents it.

| Pattern | Symptom | Why it happens | Preventing practice |
|---|---|---|---|
| One fact defined in two places | Two documents each treat the same fact as their own definition, or a definition and its restatement disagree: a list has four fields in one place and six in another, or a condition appears in a rule but not in the verdict order. | A restatement is written for convenience; a revision updates the definition and not its copies; a second document takes ownership of a fact already owned elsewhere. | One definition point per fact; every other mention is a reference. A restatement that conflicts with a single self-consistent definition is deleted or turned into a reference; if following it would cause a safety or money consequence, the conflict is design-level. |
| Exceptions stacked on exceptions | A waiver is added for one circumstance, then another for its interaction with a second mechanism; after a few rounds every case needs a waiver and no one can state the default. | Each fix answers the reported case; the new exception creates state and input combinations that the next reader reports. | A revision may only choose one of two existing statements, delete or simplify, or fill a cell of an existing table. A second exception is a signal to look for a mechanism to delete. |
| A stalled state with no way out | Under some condition the flow has no next step, or two roles each wait for the other; a stop whose release condition can never hold, or a release that names a command that does not exist in that mode. | The stop was written without an exit, or the exit names a state or an actor that cannot occur. | Every stop, latch and wait state names its release condition, who or what clears it, and what happens if the condition never holds; the walk tries the release condition true and false and asks who clears the latch. |
| Unreachable branches | A rule's precondition can never hold: it guards a state an earlier rule already consumed, or it settles an orphan that its flow never creates. | A rule is copied from a neighbouring flow with different entry points; a merge leaves behind a branch of the removed mechanism. | Every branch names the event that reaches it and the walk-through must reach it. Delete branches with no reaching event; never add a branch to repair an unreachable one. |
| A state machine written in prose | The rules for stops, latches and releases are spread across several sections; a reader walking an existing state into a new input finds no rule, or finds two that disagree. | Prose states the common path and adds general clauses; the set of combinations is never enumerated, so each new clause leaves a combination unwritten. | One closed interaction table: rows are existing states or latches, columns are inputs, and every cell has exactly one outcome. Prose outside the table states only what the table cannot hold. |
| Growth by addition | Every revision adds a field, state, reason code or branch; the number of findings does not fall from one review to the next, and new names are reported with an undefined scope. | Adding a name is quicker than choosing between existing ones, and a new name carries combinations nobody has reviewed. | Before adding any name, write down the real failure it prevents; if none can be written, do not add it. Prefer choosing an existing statement or filling an existing cell. |

The patterns share a root: every local fix is a new statement that interacts with all existing
statements. A design of this kind cannot be tested into correctness before it exists in code, so the
defence is to keep the number of statements and the number of combinations small and to make every
combination written.

## 2. Practices for designing and revising

Each practice states the rule, the reason and the pattern it prevents. They are cheap while the text
is small and expensive once it has grown exceptions.

### 2.1 One definition point per fact

**Rule.** Every fact - a table, a constant, a field list, a default, a threshold, a transition, a
reason code, a validation rule - has one definition point in one owning section of one document. Any
other mention references it by file and section; it does not restate its members, values or wording.

**Reason.** A copy drifts from its source; when they disagree the implementer chooses, and a reviewer
cannot tell which is binding. A reference makes a disagreement impossible instead of detectable.

**Prevents.** One fact defined in two places; contradictions that surface only when two sections are
read together.

**Resolution.** When a restatement disagrees with a single, self-consistent definition, delete the
restatement or turn it into a reference; that is detail-level. If following the restatement would
cause a safety or money consequence, the conflict is design-level and is fixed before closing.

### 2.2 A revision does one of three things

**Rule.** A revision to an existing design does exactly one of: (a) choose one of two existing
statements and delete the other; (b) delete or simplify, asking first whether simplifying the rule
makes the reported case cease to exist; (c) fill one cell of an existing closed table with a value
from an existing set. A new member of an existing enumeration is a filled cell, not a new state.
Before adding a field, state, reason code, command or configuration key, write down the real failure
it prevents; if no such failure can be written, do not add it, and if one can, record the decision
that permits the addition.

**Reason.** Adding is easy to write and expensive to combine. Every new name has to be carried
through records, tables, validation and tests, and creates state x input pairs no reviewer has seen.

**Prevents.** Exceptions stacked on exceptions; a revision that creates the next round's defect; a
new field with an undefined scope.

### 2.3 Closed matrix check where rules are dense

**Rule.** Where several mechanisms interact (stops, latches, releases, restarts, mode changes), write
one table with one row per existing state or latch and one column per input that can arrive. Every
cell states the action, the change to each latch or flag, the record written and whether a level
change follows. Every cell has exactly one outcome. A case that two rules could both answer is
resolved in the cell; prose outside the table states only rules the table cannot hold, and every
other section references the table. When tables are merged, write down in advance the stopping rule
(a reader reports a cell that cannot be filled or two cells that conflict; fix cells, then one
confirmation round on the changed cells only) and the fallback (if a reader still reports a design
problem that filling cells cannot fix, delete one mechanism named in advance rather than add a rule).

**Reason.** Prose hides missing combinations; a grid makes an empty or double-occupied cell visible
at a glance and turns a reviewer's finding into a location.

**Prevents.** A state machine written in prose; a stalled state; contradictions between scattered
general clauses; an open-ended merge.

### 2.4 A walk-through by a reader who did not write it

**Rule.** For a change with safety or money consequences, after the change is written, a reader who
took no part in writing walks each affected scenario from the current text alone. At each step the
walker names the section the step was read from. The change is closed only when every walk yields
exactly one outcome. A reply that the item was fixed is not evidence and does not close it. A walk
that gets stuck is not repaired by rewording the sentence; it is a design-level finding and goes to
the structural order of section 2.5.

**Reason.** The author reads the intended meaning; only a reader who has nothing else finds the
sentence that has two readings or none.

**Prevents.** False closure; a safety hole that survives several "fixed" replies.

### 2.5 Cap regression re-reads at the set limit, then change structure

**Rule.** After a batch of changes, a non-author re-reads only the changed sections and the
definitions they cite, not the whole text. A design-level finding is fixed and re-read once more. If
the second re-read still reports a design-level problem, stop patching and make a structural change
in this order: (1) delete a mechanism; (2) establish a single definition point; (3) merge the
scattered rules into one closed table. After the structural change, one confirmation round on the
changed mechanism only.

A finding is design-level only when the reader states a concrete scenario (state and input) and its
consequence: a safety or money failure if implemented as written; two definition points, or a
definition and a requirement, giving different observable behaviour for the same case; a flow with no
next step or two roles waiting for each other; an owner-decided item with no rule; or a breach of the
delivery rules. Everything else that can be filled uniquely from the owning rule is detail-level. A
finding that carries no concrete scenario is not blocking.

**Reason.** Repeated full re-reads do not converge: each patch adds interactions, and the count of
reported problems stays level. A structural change removes the interactions instead of describing
them.

**Prevents.** Review loops; exception stacking; the same mechanism failing review round after round.

### 2.6 Deleting a mechanism comes before adding a rule

**Rule.** When a rule appears to need another clause, first look for a wait state, a scope, an arm or
a branch that can be deleted. A wait state that exists for a single trigger, a per-item switch beside
a whole-set switch for the same stop, and an arm that duplicates a comparison are the first
candidates. Choose the smallest scope and the fewest states that still meet the requirement. A
deletion changes behaviour: record it and let the owner veto it.

**Reason.** Most state combinations come from mechanisms that multiply scopes and waits; deleting one
removes many cells at once, whereas a new clause adds a row of cells.

**Prevents.** Exceptions stacked on exceptions; tables no reader can close; a stalled state kept
alive by an exception.

### 2.7 Safety of recovery and edits

**Rule.**

- Restore deleted text verbatim from a source made before the deletion (a recorded version, a saved
  copy, a recorded tool output), checked line by line against that source. Rewriting from memory is
  not a restore.
- Before a scripted range replacement, assert the range: the block to be replaced has the expected
  length and contains no heading or table row outside what was intended. After the write, compare
  the line-count difference with the expected one. If either check fails, write nothing.
- Keep a timed backup of the working copy while several writers edit the same documents; keep a
  bounded number of copies and delete them when the work is frozen.
- While a document is being restored and checked, only its owner edits it.

**Reason.** A range replacement in dense Markdown can delete a whole section without an error, and
without a backup the only source left is a fragment someone happened to print.

**Prevents.** Silent loss of a definition section or a table; unrecoverable edits; two writers
restoring different versions.

### 2.8 No new name as the first response to a gap

**Rule.** When a review reports a gap, close it by choosing one of the existing statements or filling
a cell of an existing table. A new field, state, record kind, reason code, command or configuration
key is the last option and needs a named failure that no existing statement covers.

**Reason.** Each new name must be carried through every record, table, validation and test, and its
scope has not been walked.

**Prevents.** A new state with no route to it; a new field duplicating an existing fact; growth.

### 2.9 Fail closed

**Rule.** When two readings are plausible and the evidence does not settle the choice, choose the
smaller, clearer, more verifiable option. When a required input is missing, stale or contradictory,
refuse, record the refusal and stop that path; do not guess a value and do not continue on the last
good one. A rejected input writes only its own record and makes no external effect.

**Reason.** The smaller option has fewer combinations; a refusal is visible and reversible; a guessed
value cannot be told apart from a real one afterwards.

**Prevents.** Wrong effects on missing data; branches that rest on an assumption; ambiguity resolved
silently by whoever implements it.

### 2.10 One term per gate, metric and status; records are not rewritten

**Rule.** Each gate, metric and status has one term. Counts carry their unit and are read from the
final artefact. "Final" and "current" follow from a selected identifier (a digest, an identifier, a
version), never from a hard-coded word. A failed or invalid run stays recorded and is never pooled;
a correction is a new record, never a rewrite.

**Reason.** Synonyms become second definitions; a count without a unit cannot be checked against a
threshold; an edited record destroys the audit trail.

**Prevents.** One fact in two places; unverifiable claims; statistics mixed across runs.

## 3. The scenario list for a walk-through

A walk-through is a reading of the current text under a named scenario, recorded together with the
section each step was read from. Try every scenario in the table, plus the project's own additions.
Each walk starts from a named initial state and ends in exactly one outcome; "no rule" and "two
rules" are both failures.

| Scenario | What the walker must be able to state |
|---|---|
| 1. Normal path | The trigger, each step with the section it was read from, the resulting state, and the release or end condition that holds. |
| 2. Two triggers of the same mechanism in both orders | Run trigger A then B, and B then A. Each order has a stated final state; the two outcomes need not be equal, but each must be defined. |
| 3. One mechanism triggered while already inside another stop or latch | A second automatic stop, of the same or a different cause, arrives while a latch exists. State what happens to the first cause, the second cause, the latch and the release condition. |
| 4. Release condition true and false | An input that satisfies the release condition and one that does not; a release that arrives while another latch remains; which rule clears which latch. |
| 5. Restart or crash recovery | For each written crash point the process dies and restarts: what is recovered from records, what is re-emitted, and whether the state after restart equals the state before. |
| 6. A boundary moment | A day change, a period change, a time-zone boundary, or a timer due exactly at the boundary. State which rule applies first and that the boundary cannot be crossed twice. |
| 7. External state missing or stale | The external status cannot be read, or is older than its allowed window. State the failure path and that missing is not read as clean or absent. |
| 8. The state not existing in the lower-risk mode | For every row of a table, whether that state can arise in each mode. If it cannot, the table says so explicitly and no rule assumes it. |
| 9. Who clears a latch | For every latch, the exact actor and condition. A latch that no rule and no person can clear is a stalled-state defect. |

Record each walk with: scenario, initial state, inputs, the section read at each step, and the one
final outcome. A scenario without a single outcome is a design-level finding, and its fix goes
through sections 2.4 to 2.6, not through a new sentence.

## Example: a walk-through in a trading system

This section is an example and not a rule. A trading system has a hard stop with two automatic
causes: a daily loss limit and a failed repair of a protective stop. The stop closes the position,
latches, and releases when a clean reconciliation arrives while the cumulative-harm ceiling remains. The walker
tries scenario 3: the system is already latched by the daily loss limit, the position is flat, and
the protective-stop cause arrives.

- From the interaction table, row "automatic latch present", column "automatic stop of another
  cause": the latch keeps its first cause, no second latch is created, and the closing action has
  nothing to close.
- From the release rule, scenario 4: release holds only on a clean reconciliation and a remaining
  cumulative-harm ceiling; while the reconciliation still shows the failed repair, the latch stays.
- From the recovery rule, scenario 5: a restart re-evaluates the release condition from the records
  and keeps the latch.
- From the table row "release condition true": the system clears the latch and lands in the lower
  mode in one step. If the text instead says the system "waits for the day change", the walk fails
  scenario 6, because no rule makes the day change an input of this mechanism.

The walk is closed only when every step yields one outcome. A cell with two outcomes is fixed by
filling the cell or by a structural change, never by a sentence above the table.

## 4. Common misconceptions

### "Automatic decision" means "no need to write the rules precisely"

What happens: thresholds, conditions and precedence stay implicit, so whoever implements fills them
from judgement and an automatic decision becomes unreviewed discretion. Why: automation does not
remove judgement; it moves judgement into the written rule, which now has to cover every case. Rule:
an automatic decision names its metric, threshold, comparison, evidence and precedence in one place;
a case the text does not cover is refused by the controller, not settled by judgement.

### A table that is really prose in rows

What happens: a cell says "handled as above" or "see section 4", a row covers several states with
"any", or a cell admits two outcomes. The table looks closed and hides exactly the combinations it
was meant to expose. Rule: every cell holds one outcome - the action, the state change, the record
and whether a mode change follows - and can be executed without reading another section. If two
outcomes are possible, split the row or fill a cell for each input. A cell that is only a reference
is not a cell.

### A gate written as a point estimate without an interval

What happens: the gate compares one measured value with a threshold, noise decides, and the same
evidence would pass or fail if measured again. Rule: a gate uses the registered statistic with its
interval or p-value, the pre-registered threshold and the frozen protocol; a point estimate alone
passes nothing. See `04-evidence-and-statistics.md sections 3 and 4`.

### A budget expressed in currency without a usage basis

What happens: a currency cap does not bind an endpoint that charges nothing, and an upper bound with
no measured usage or unit cost is a guess; the spend is discovered afterwards. Rule: state the
budget in the unit the system measures - calls, tokens, requests - with a reservation checked before
the call and settled against recorded usage afterwards. A currency cap applies only to a charged
endpoint and is never the only cap; any projection is usage times the charge per unit of that
endpoint. See `07-safety-and-reliability.md section 4` and `05-auto-research.md section 8`.

### Verification written as a self-declaration

What happens: a reply saying "fixed" or "checked" closes a finding while the text still has the
defect, because the reviewer never walked the sentence. Rule: closure requires a record - a walk by
a reader who did not write the change, naming the section read at each step, or an independent
verifier recomputing the result from raw records and an empty state. An author's statement is not
evidence. See `04-evidence-and-statistics.md section 6`.

## 5. Adoption order for another project

Build in this order because each step supplies definitions the next one cites. Articles 01 to 04 are the core (steps 1 to 5); article 05 adds offline research, article 06 the mode ladder and article 07 the safety stops, so a project may stop after step 5 and add the later steps when it needs them. A step is finished
only when it has four things: one definition point for every fact it introduces; a checkable
checklist of its own; a walk-through record by a reader who did not write it where the step carries
safety or money consequences; and a mechanical check that passes.

| Step | Build | Finished when |
|---|---|---|
| 1. Objects to change and the feedback signal | For each object that may change, name the layer's five fields: what changes, the feedback signal, the gate, the measure and the reversal path. The feedback signal is computed from the system's own records. | Every object names all five fields; an object without a gate or a reversal path leaves scope; the list of objects has one definition point. |
| 2. Two evidence grades and the data splits | State which evidence may support a decision (decision-grade) and which may not; define the three splits and their isolation rules. | A closed list says what is decision-grade and what is not; every reader of data has a split rule; a checklist rejects a screening record cited in a decision (a synthetic record of that kind is enough for the check). |
| 3. Record contract and digests | Canonical serialisation, digest rule, identifier allocation, the record skeleton and the field set of each record kind. | A fixed test vector rehashes to its expected digest (a worked example is in `05-auto-research.md` section 9.2, or the step writes its own vector); "final" and "current" are defined by identifiers; each field set has one definition point. |
| 4. Retrieval and bounded storage | Retrieval as a pure function of records with mandatory guards; store bounds, retirement and compression; outcome signals. | Every guard has a failure path; every bound is a named parameter; a checklist covers retrieval, retirement and compression; a walk-through reaches a store at its bound (an extra walk-through scene of the project's own). |
| 5. Automatic content-change flow and independent verification | The flow from proposal through evaluation under a frozen protocol, governance decision, activation, monitoring and rollback, plus a separate verifier that recomputes from raw records and empty state. | The flow is one closed set of steps; each transition names one writer and one record; the verifier runs on stored records; a non-author walk covers release, rollback and failure. |
| 6. Offline research | A finite option domain, a frozen campaign protocol, validation screening, controller states and a closed control table, and a budget with reservation. | The control table has one outcome per cell; the option domain is finite and enumerated; a walk covers pause, resume and budget exhaustion; verification recomputes every controller decision without model calls. |
| 7. Objective mode ladder and start-up recovery | Ordered modes with limits and evidence requirements, an objective gate for promotion, automatic demotion, start-up validation and crash recovery. | Every promotion and demotion is decided by a gate record; the recovery table covers each crash point; a non-author walk covers restart in each mode and the lower mode where a state does not exist. |
| 8. Safety stops and closed tables | Check chain, action classes, hard stops, latches and release conditions, reconciliation, unknown outcomes, and spend and token caps. | One closed interaction table for states x inputs; every latch names who clears it; the nine scenarios of section 3 are walked by a non-author and each yields one outcome; the invariants are written as checkable statements. |

### 5.1 A project already in progress

The order above is for a new project. A project that is already running builds the first step whose
output it lacks and never builds a step before the steps it depends on exist. `Enter at` holds one
meaning: the single first step to build; the remaining steps follow in step order once their
prerequisites exist. When a project matches several rows, it starts at the smallest `Enter at` among
them, every matched row's `Do not add yet` applies until that row's prerequisite steps exist, and the
rows are then satisfied in step order. Before anything else it settles one precondition: the paired
evidence protocol applies only where both arms can be replayed on the same recorded input by one of
the three means of `01-model-and-boundaries.md` section 6 (recorded input that does not vary with the
decision, a deterministic simulator fixed in the version the protocol binds, or a blind judgement of
each arm's output under a registered rule); a project that has none of them builds one first, because
the guide gives no other evidence protocol. If the project can already lose money,
damage data or make an irreversible change, build steps 1 to 3 first, then step 8 (the check chain,
stops and latches), then the remaining steps: step 8 comes before steps 5 to 7. Sending a message to
someone outside the system, changing infrastructure or deleting data already counts as an external
effect (`07-safety-and-reliability.md` section 10), so a project that answers customers or writes to
an external system matches the external-effects row.

| What the project already has | Enter at | First deliverable and what follows | Do not add yet |
|---|---|---|---|
| Decisions and outcomes in logs, no evaluation discipline | Step 1 | Step 1: the five fields of each layer; then steps 2 to 4: the three splits under the unseen-holdout rule of `04-evidence-and-statistics.md` section 2, the two evidence grades | Research or any gate |
| An evaluation suite but no holdout isolation or look ledger | Step 3 | After steps 1 and 2: the record contract, a frozen protocol, exclusive segments, the append-only look ledger of `04-evidence-and-statistics.md` sections 2 and 4 | A second test or another threshold |
| Prompt, knowledge or parameters edited by hand | Step 1 | Step 1: the five fields of each layer; then step 5 once steps 2 to 4 exist: the governed change flow with independent verification and rollback | Automatic adoption or research |
| A model in the loop with external effects | Step 1 | Steps 1 to 3, then step 8, then steps 4 to 7: the check chain, the stops and latches, the closed state table, unknown-outcome handling | Any automatic change to how it decides |
| Unattended operation with hand-run promotion | Step 1 | Then step 7 once steps 2 to 5 exist: the mode ladder with the objective mode gate and start-up recovery | Automatic promotion higher than the current mode |
| A research or search loop already proposing changes | Step 1 | Then step 6 once steps 2 to 5 exist: screening and decision-grade evidence kept apart; an option domain | Any research result written to the active version |

- Adopt one step at a time and finish it by the same completion test as the table: one definition
  point, a checklist, a non-author walk where consequences exist, and a mechanical check.
- Keep the running process as the current active version, installed through the bootstrap path of
  `03-governed-change.md` section 1.4 when nothing governs it yet; the new flow decides changes made
  after it is in place, and no existing behaviour is rewritten in the same change.
- How the mechanism attaches to a service that cannot stop is the project's decision: from which
  release the event log records, whether older logs are backfilled into it, and whether the new path
  runs beside the running one before it decides anything. The project states which it chose.
- A step may be simplified (a smaller option domain, fewer guards, a lower `max_auto_mode`) but not reordered past
  a dependency; a project that cannot meet a prerequisite fixes the prerequisite first.

### 5.2 What the adopting project decides and what it cannot change

Two kinds of values appear throughout the guide. The project chooses the first; the second is part of
the model and a design that breaks it is not an instance of it.

| The adopting project decides | The design does not allow |
|---|---|
| The objects that may change, their feedback signal and the measure of each layer (`01-model-and-boundaries.md` section 1) | A change object with no gate or no reversal path |
| The domain meaning of partition subject, granularity, time step and outcome value (`01-model-and-boundaries.md` section 5) | Model-written text in a label, metric, threshold, ranking key or verdict |
| Every parameter in the parameter tables: thresholds, quotas, caps, windows, budgets and their values | A per-case human approval, or a switch that delays an automatic change until a person confirms it |
| The environment of each mode, the limits of each mode's block (`06-operating-modes-and-autonomy.md` parameter tables), and the ceiling `max_auto_mode` | Removing or reordering a ladder step, renaming the five modes of `06-operating-modes-and-autonomy.md` section 1, or promoting on a point estimate alone |
| The option domain of research (`05-auto-research.md` section 4.3), and the guard thresholds and `min_effect` (`04-evidence-and-statistics.md` section 3) | Screening evidence, or live performance, used as decision-grade evidence |
| The owner policy values and the owner-only list (`06-operating-modes-and-autonomy.md` section 8) | An owner-only item settled automatically, or a latch cleared by an unnamed path |
| Where records live, the names of the project's own fields, and the project's model-call contract (restricted schema subset, failure-code table and per-call limits) | A holdout read by screening or extraction; a look that is not recorded before the data is read; a ledger reset or widened |
| The additional invariants the project needs | An unknown external outcome resent; a protective or reducing action blocked by a halt; a failed run pooled into a statistic; a record edited in place |
| A stand-in environment for `demo` where no rehearsal environment exists; without one the highest automatic mode stays at `simulated` | Replacing the paired evidence protocol with a gate that has no registered comparison and no recorded outcome rule |

## 6. Cold review of a finished design

The review below applies to any design of this kind. It assumes a frozen text and written criteria.

1. **Independence.** The reviewer took no part in writing and receives only the frozen text and the
   stated criteria, not the author's conclusions, earlier findings or rationale. For a long text,
   several reviewers may take disjoint parts covering every section between them; each writes only
   its own review.
2. **Frozen inputs.** Before the round, list every reviewed file with its digest. If a file changes
   during the round, restore the frozen version, disclose the change and review the frozen text
   only.
3. **Verdict and findings.** The reviewer returns `ACCEPT` or `REJECT` with the number of blocking
   items; `ACCEPT` means no blocking item, where a blocking item is any design-level finding or any failed mechanical check; a detail-level finding is not blocking and is fixed before the closing record is written. Each blocking item states the criterion it breaks, its
   location (section, record or digest), the evidence (a quotation or digest), the concrete scenario
   (state and input) and the smallest fix. A remark that breaks no criterion is listed separately
   and is not blocking. A blocking item with no concrete scenario is not accepted as design-level.
4. **Two levels.** Each finding is design-level or detail-level. Design-level: a safety or money
   failure under a stated scenario; two definition points, or a definition and a requirement,
   giving different observable behaviour for the same case; a flow with no next step or two roles
   waiting for each other; an owner-decided item with no rule; a breach of the content delivery contract of `03-governed-change.md` section 2.
   Detail-level: anything a reader can fill uniquely from the owning rule, including a restatement
   that conflicts with a single self-consistent definition, unless following it would cause a safety
   or money failure, which is design-level. The level is written with the finding, its scenario and
   its consequence.
5. **Mechanical checks.** Run over the frozen text before the round and again after fixes: ASCII
   only; the spelling variant recorded in the project's parameter table; no internal identifiers or drafting history; every
   cross-reference names an existing file and section; every quoted digest recomputes; no empty or
   double-occupied cell in a closed table. A mechanical failure blocks acceptance whatever the
   content findings say.
6. **After a rejection.** Fix every blocking item, rerun the mechanical checks and the affected
   walks, and start a new round with fresh reviewers; do not argue a blocking item away. Record
   every round, including rejections, in a review file that keeps the findings, the response and the
   disposition. If the same mechanism collects design-level findings in two consecutive rounds,
   apply section 2.5 instead of another revision.
7. **Pass criteria.** Every design-level finding is fixed and confirmed by a reviewer who did not
   write the change: for a safety or money consequence, by walking the scenario from the fixed text
   and reading back the section of each step. Every detail-level finding is fixed. Every mechanical
   check passes. An author's reply closes nothing.
8. **Closing record.** The review ends with a record: the frozen manifest of digests, the review
   file of every round, the final dispositions and the mechanical check results. A design without
   this record has not been reviewed, whatever was said while it was being written.

## Parameters to set for your own project

The values below are choices for the adopting project. The reference default column gives examples
only, not requirements.

| Parameter | What it controls | Set by | Reference default (example) |
|---|---|---|---|
| Consequences that count as a safety or money impact | Which changes need a walk-through by a non-author before closing, and which findings are design-level | Project owner | A change to a stop, latch, gate or spend cap, or any path that can leave the system unable to stop, lose money or lose data |
| Documents under change control | The files in the frozen manifest to which the three revision options apply | Design owner | Every normative document, table and record contract; scratch notes excluded |
| Regression re-read limit and stopping rule | How many re-reads follow a batch of changes before a structural change is required | Review owner | 2 (example); then delete a mechanism, establish one definition point, merge tables |
| Extra walk-through scenarios | Scenarios added to the closed nine for this project | Safety owner | A boundary at the project's own reset time; a release arriving during an automatic latch |
| Who may review | How a fresh reviewer is drawn and what it may see | Review owner | A reviewer who worked on nothing else, given only the frozen text and the criteria |
| Working-copy backup | Interval and number of copies kept while several writers edit | Design owner | At a fixed interval; a bounded set of recent copies; deleted when frozen |
| Mechanical check set | The checks that block acceptance | Review owner | ASCII, spelling variant, internal identifiers, cross-references, digests, empty cells |

## Checklist

- [ ] Every fact in the design has exactly one definition point, and every other mention references
      it.
- [ ] A restatement that disagrees with its definition is deleted or turned into a reference.
- [ ] Every revision chooses one of two statements, deletes or simplifies, or fills one cell of a
      closed table.
- [ ] Every added field, state, reason code, command or configuration key names the real failure it
      prevents, or was not added.
- [ ] Every dense interaction area is a closed table with exactly one outcome in every state x input
      cell.
- [ ] A table merge has a stopping rule and a named fallback written down before the merge starts.
- [ ] Every change with safety or money consequences is closed by a walk-through record from a
      non-author that names the section read at each step.
- [ ] Regression re-reads are capped at the parameter-table limit (reference default two), and a second design-level report leads to a structural
      change rather than another patch.
- [ ] A wait state, scope or arm that can be deleted is deleted before a new rule is added.
- [ ] Recovery is verbatim from a recorded source, and scripted range replacements assert the range
      before and the line difference after.
- [ ] A timed backup of the working copy exists while several writers edit.
- [ ] Missing, stale or contradictory input refuses and records; it never continues on a guess.
- [ ] All nine walk-through scenarios are walked and each yields exactly one outcome.
- [ ] No unreachable branch remains: every branch names the event that reaches it.
- [ ] Every stop or latch names who clears it and under which condition.
- [ ] No cell of a table can be executed only by reading another section.
- [ ] Gates use the registered statistic with its interval or p-value, never a point estimate alone.
- [ ] Budgets are in the measured unit, reserved before the call and settled afterwards, with a
      currency cap only on a charged endpoint.
- [ ] Verification is a recorded walk or an independent recomputation, never an author's
      declaration.
- [ ] Every cold-review round is kept, and acceptance requires design-level findings fixed and
      confirmed, detail-level findings fixed and mechanical checks passed.
- [ ] The build order was followed, and each step has a definition point, a checklist, a walk-through
      record and a mechanical check.

## Common ways this goes wrong

### The review loop never converges

What happens: each round reports as many design-level items as the last, and the fixes add
exceptions until the text grows faster than it is understood. Why: the fixes are new prose statements
that interact with existing ones. Preventing rule: cap regression re-reads at the cap set in the parameter table (section 2.5),
then apply a structural change; before merging tables, write the stopping rule and the fallback.

### A new field or state is added at the first gap

What happens: the next round reports the new name's scope or its missing transition, and a second
field follows. Why: a new name brings combinations nobody reviewed. Preventing rule: close a gap by
choosing an existing statement or filling a cell (sections 2.2 and 2.8); an addition needs a named
failure.

### A safety fix is closed by the author's word

What happens: the same scenario still gets stuck after several "fixed" replies. Why: the author
reads the intended meaning. Preventing rule: closure requires a non-author walk that names the
section read at each step (section 2.4 and section 6, item 7).

### An exception is kept because without it a state has no exit

What happens: the exception adds a second path, the table grows, and the state still has no reliable
exit. Why: the exception answers one case and multiplies the combinations. Preventing rule: first
ask whether deleting the wait state or scope that caused the problem meets the purpose (section
2.6), and walk the exit with the release condition false.

### Two scopes of the same switch

What happens: a per-item and a whole-set switch for the same stop produce combinations that are
never all written, and a reader finds an input with no outcome. Why: each scope multiplies the state
space. Preventing rule: one scope, the smallest that meets the requirement; per-item control uses an
existing pause mechanism.

### A scripted replacement deletes a section

What happens: a range replacement runs past its target and removes a definition and two tables;
without a backup only fragments remain. Why: dense Markdown has no reliable end marker, and the
range was not checked. Preventing rule: assert the range before the write and compare the line
difference after, with a timed backup in place (section 2.7).

### A branch stays after its flow is gone

What happens: a resolution path exists for a case its flow can no longer produce, hiding a real gap
and blocking a later review. Why: merging and deleting leave branches behind. Preventing rule: every
branch names the event that reaches it; delete branches with no reaching event (section 1).

### A table with references in its cells

What happens: the table looks closed, but a reader must follow a reference to learn the outcome, and
the missing combination stays hidden. Why: prose moved into a grid keeps the prose's omissions.
Preventing rule: a cell holds the whole outcome (section 4); split the row if two outcomes are
possible.

### A gate or a budget that cannot bind

What happens: a point estimate passes a candidate by noise, or a currency cap does nothing on an
endpoint that charges nothing. Why: the gate has no uncertainty, or the budget is in an unmeasured
unit. Preventing rule: a gate uses the registered statistic with its interval or p-value; a budget is
in the measured unit, reserved before and settled after (section 4).

### The cold review is not cold

What happens: the reviewer receives the author's reasons or the previous round's findings and
confirms the intended reading, so defects pass. Why: a reader who knows what was meant cannot find
what the text says. Preventing rule: a reviewer who took no part in writing, given only the frozen
text and the criteria, with the frozen digests listed before the round (section 6).

### The project's values are written into the rules

What happens: another project inherits a threshold, an interval or a scenario specific to the example
and treats it as a requirement. Why: defaults and examples sit beside rules without a class.
Preventing rule: every statement is a rule, an example or an assumption; project values live in the
parameter table, and reference defaults are marked as examples.
