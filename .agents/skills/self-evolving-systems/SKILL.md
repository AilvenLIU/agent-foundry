---
name: self-evolving-systems
description: Design, build or review a self-evolving system that improves its behaviour from recorded experience under objective gates. Use when designing, building or reviewing such a system's experience store or experience cards, governed change and rollback, evidence records and statistics, offline auto-research or screening, operating modes with automatic promotion and demotion, objective gates, or safety mechanisms for actions with real consequences.
---

# Self-evolving systems

This skill holds a design guide for systems that learn from recorded episodes while a deterministic
controller, not a language model, decides what counts as improvement. The guide is written for any
project. Its reference design was frozen after independent review but has never been implemented or
run: treat the rules as design requirements to adapt, verify and test, not as measured results
(`01-model-and-boundaries.md` section 1).

`references/` holds eight articles. Each fact has one defining article; the others refer to it.

| Article | Covers |
|---------|--------|
| [01-model-and-boundaries.md](references/01-model-and-boundaries.md) | Four evolution layers; model, controller and owner roles; two evidence grades; boundaries and invariants; records and statement classes; when not to adopt |
| [02-experience-store.md](references/02-experience-store.md) | Cards, revisions and execution quality; provenance and outcome labels; extraction; retrieval guards and ranking; bounded store, retirement and compression; outcome signals and environment statistics; efficiency metric |
| [03-governed-change.md](references/03-governed-change.md) | Targets, versions and the active pointer; content delivery; records and digests; change flow; rollback and start-up validation; provider configuration; automatic adoption flow |
| [04-evidence-and-statistics.md](references/04-evidence-and-statistics.md) | Record and digest contract; data splits and isolation; paired blocks, primary metric and guards; bootstrap intervals and Student t test; online false-discovery-rate control and the look ledger; independent verification; failure and missing-data handling; what a result does not claim |
| [05-auto-research.md](references/05-auto-research.md) | Scope and invariants; research root, configuration and storage; frozen campaign protocol and option domain; validation screening; research model calls; controller loop and states; budget and reservation; records, test vectors and live triggers; commands, recovery and handoff |
| [06-operating-modes-and-autonomy.md](references/06-operating-modes-and-autonomy.md) | Mode ladder and capability matrix; mode state; promotion evidence and gate rules; governance decisions and transitions; automatic promotion and demotion; start-up validation and recovery; mode invariants; where a person appears |
| [07-safety-and-reliability.md](references/07-safety-and-reliability.md) | Independent check chain; risk state, limits and action classes; hard stops, latches and cumulative-harm ceiling; model spend caps; external protection; measured gates and objective blocking; reconciliation; unknown outcomes; alerts and secret boundaries |
| [08-design-method.md](references/08-design-method.md) | Failure patterns; revision rules; walk-through and cold review; adoption order for new and in-progress projects; what the adopting project decides; review checklist |

## Starting points

- **New project.** Read `01-model-and-boundaries.md` first and stop if the mechanisms do not fit.
  Articles 01 to 04 are the core; 05 adds offline research; 06 adds the mode ladder; 07 applies when
  an automatic action has an external effect (applicability table at the start of its section 1);
  08 applies to all. Build in the adoption order in `08-design-method.md` section 5, not reading order.
- **Existing project.** Use the `Enter at` table and its preconditions in
  `08-design-method.md` section 5.1 to pick the first step whose output the project lacks; keep the
  running process as the current active version.
- **Local choices.** Every article has `Parameters to set for your own project` and `Checklist`
  sections and closes with `Common ways this goes wrong`. Values under `Reference default` are
  examples, not rules; mark assumptions and settle them by measurement or an owner decision. The table
  in `08-design-method.md` section 5.2 lists what the project decides and what the design does not
  allow; record those choices rather than prose defaults.
