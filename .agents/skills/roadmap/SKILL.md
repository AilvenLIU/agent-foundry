---
name: roadmap
description: Plan and track work that spans several sessions or phases, with dependencies, a current task and a handoff. Use when the user asks for a roadmap or phased plan, when a task is too large for one session, or when agent_roadmaps/ exists and you are continuing its work.
---

# Roadmap

`agent_roadmaps/` holds one folder per phase: `ROADMAP.md` (goal, "done when", scope) and
`roadmap.yml` (state). Decisions that bind every phase go in `agent_roadmaps/README.md`, one line
each. The tool checks the whole series and refuses a change that would make it inconsistent.

```bash
.agents/bin/agent-roadmap status                      # start here: phases, current task, last handoff
.agents/bin/agent-roadmap create "<goal>" <phase>...  # add phases, each after the one before
.agents/bin/agent-roadmap start <phase-folder>        # when its dependencies are completed
.agents/bin/agent-roadmap update complete-task        # finish the current task, move to the next
.agents/bin/agent-roadmap update block-task "<why>"   # also: unblock-task, set-focus <task-id>
.agents/bin/agent-roadmap handoff "<note>"            # replaces the previous note
.agents/bin/agent-roadmap validate                    # after editing roadmap.yml by hand
.agents/bin/agent-roadmap complete                    # after the last phase: removes agent_roadmaps/
```

## Planning

- A phase is a vertical slice, one to three days, that ends in something you can run and observe.
  Its "done when" says what to run and what to see, not which report exists.
- At most six tasks per phase, each needed for its "done when". Tests and documentation belong to
  the task they cover; no phase or task has them as its only output.
- Detail only the next phase. Later ones are a name, a goal and a "done when", because the first
  phase will change them.
- `depends_on_phases` and a task's `depends_on` carry the order. `create` makes a chain; edit it
  where phases are independent.

## Working

- One active phase, one current task, on branch `roadmap/<phase-folder>`. Work on the current task
  only; if it is stuck, record why with `block-task` and take another ready one.
- Before each task, check it against the phase's `ROADMAP.md` and the decisions in
  `agent_roadmaps/README.md`. Change or drop a task that the goal no longer needs.
- End a session with `complete-task` or `handoff`: where things stand, what was surprising, what is
  first next time. Commit it with the work.
- When a phase completes, open its PR; start the next one after the merge.
- These files are temporary. Keep phase and task names out of code, configuration and lasting
  documents, and move what should last there before `complete`.
