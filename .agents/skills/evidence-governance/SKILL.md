---
name: evidence-governance
description: Rules for work whose result is evidence rather than code. Use for registered studies, experiments, benchmarks, acceptance records, archives, manifests with digests, and formal ACCEPT or REJECT review rounds. Not for ordinary features and fixes.
---

# Evidence and acceptance

Use this for results that someone will rely on later; exploration before that stays light. The
project defines the concrete paths, commands and protocols; the stricter rule wins.

## Before running

- A registered protocol does not change: baselines, target rows, tolerances, formulas and the
  wording of the criteria. Never recompute a pinned value or relax a tolerance after seeing a
  result.
- Forecasts and statistical inputs come from named files with checked digests. An advisory or
  model-written forecast is labelled as such and never replaces one or counts as corroboration.
- Do not open held-out or access-gated material before the protocol allows it.

## Records

- A result records the hashes of its source, build recipe, compiler and inputs. Editing any bound
  source invalidates it: run it again; never edit the hash.
- Keep failed builds, failed gates and extra attempts, with their logs and counts. Do not pool
  failed, pilot or blocked runs into final statistics.
- Never overwrite or silently delete evidence. A superseded record moves to a clearly named
  historical folder and is marked superseded in the index; a correction is annotated, not rewritten.
- Raw traces can contain environment variables. Treat them as sensitive, and do not pass
  credentials to a profiled process.
- Open existing databases and traces read-only.

## Manifests

- A manifest is generated, states its own algorithm, ordering and exclusions, and matches the code
  that writes it. It covers every file that the build or run really used, including modules named
  only in configuration; a test compares it with the real dependency closure.
- Regenerate it after any change, then check it independently against the disk: every file covered,
  every hash, size and count equal.
- Freeze the JSON first, then hash it, then quote the hash in Markdown. If the JSON changes, redo
  both.
- "Final" and "current" follow from the selected identifiers, never from a hard-coded one. An
  unknown status is an error.

## Reporting

- Give each count its unit (binaries, batches, rows, reviewers, files) and read it from the final
  artefact. Use one term for each gate, metric and status.
- State what was confirmed, what stayed unresolved and why, what was only advisory, what was waived
  and by whom, and which evidence carries each claim. A waived row is not a completed one.
- Name the commit the evidence was produced from separately from later documentation or tooling
  commits, and attribute each fix to the change that contains it.

## Acceptance review

1. Freeze the inputs. If one changes during the round, restore it and disclose that.
2. Use independent reviewers in fresh contexts, without the author's conclusions. Between them they
   cover the code, the text and data, the architecture and archive, the evidence and method, and the
   requirements. They write only their own review file and run no heavy or hardware workloads.
3. Each returns `ACCEPT` or `REJECT` with the number of blockers and, for each, the criterion it
   breaks, the evidence (file and line, or hash) and the smallest fix. Anything that breaks no
   criterion is a separate, non-blocking remark. `ACCEPT` means no blockers.
4. After a `REJECT`, fix every blocker, rerun what the fixes affect, and start a new round with fresh
   reviewers. Do not argue a blocker away.
5. Record every round, rejections included, then update the acceptance record and the manifest.
