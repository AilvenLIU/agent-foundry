"""The roadmap tool, through its command line in a small repository."""

import shutil
from pathlib import Path

import pytest
import yaml
from conftest import call

TOOL = Path(__file__).parents[1] / ".agents/bin/agent-roadmap"
FIRST, SECOND = "phase-1-parse", "phase-2-serve"


class Roadmap:
    """A repository with a two-phase roadmap whose first phase has a chain of two tasks."""

    def __init__(self, root: Path) -> None:
        self.root = root
        (root / ".agents/bin").mkdir(parents=True)
        shutil.copy(TOOL, root / ".agents/bin/agent-roadmap")
        call(root, "git", "init", "-q")
        self.ok("create", "Ship the demo", "parse", "serve")
        data = self.read(FIRST)
        task = data["tasks"][0]
        data["tasks"].append({**task, "id": "task-1-2", "depends_on": ["task-1-1"]})
        self.write(FIRST, data)

    def ok(self, *args: str) -> str:
        result = call(self.root, "python3", ".agents/bin/agent-roadmap", *args)
        assert result.returncode == 0, result.stdout
        return result.stdout

    def refused(self, *args: str) -> str:
        result = call(self.root, "python3", ".agents/bin/agent-roadmap", *args)
        assert result.returncode == 1, result.stdout
        assert "Traceback" not in result.stdout
        return result.stdout

    def read(self, phase: str) -> dict:
        return yaml.safe_load((self.root / "agent_roadmaps" / phase / "roadmap.yml").read_text())

    def write(self, phase: str, data: dict) -> None:
        path = self.root / "agent_roadmaps" / phase / "roadmap.yml"
        path.write_text(yaml.safe_dump(data, sort_keys=False))


@pytest.fixture
def roadmap(tmp_path: Path) -> Roadmap:
    return Roadmap(tmp_path)


def test_a_roadmap_runs_from_the_first_phase_to_its_removal(roadmap: Roadmap) -> None:
    assert FIRST in roadmap.refused("start", SECOND)
    roadmap.ok("start", FIRST)
    assert roadmap.read(FIRST)["focus"]["current_task"] == "task-1-1"
    roadmap.ok("update", "complete-task")
    assert roadmap.read(FIRST)["focus"]["current_task"] == "task-1-2"
    roadmap.ok("handoff", "The parser is done; the escapes are not.")
    assert "the escapes are not" in roadmap.ok("status")
    assert SECOND in roadmap.ok("update", "complete-task")
    assert SECOND in roadmap.refused("complete")

    roadmap.ok("start", SECOND)
    roadmap.ok("update", "complete-task")
    roadmap.ok("validate")
    assert "commit" in roadmap.refused("complete")
    call(roadmap.root, "git", "add", "-A")
    call(roadmap.root, "git", "commit", "-qm", "x")
    roadmap.ok("complete")
    assert not (roadmap.root / "agent_roadmaps").exists()


def test_a_blocked_task_keeps_its_reason_until_it_resumes(roadmap: Roadmap) -> None:
    roadmap.ok("start", FIRST)
    roadmap.ok("update", "block-task", "no test data")
    assert "no test data" in roadmap.ok("status")
    roadmap.refused("update", "complete-task")
    roadmap.ok("update", "unblock-task")
    assert roadmap.read(FIRST)["focus"]["current_task"] == "task-1-1"


def test_a_task_cannot_be_started_before_what_it_depends_on(roadmap: Roadmap) -> None:
    roadmap.ok("start", FIRST)
    assert "task-1-1" in roadmap.refused("update", "set-focus", "task-1-2")


@pytest.mark.parametrize(
    ("key", "value"),
    [("depends_on", ["task-9-9"]), ("depends_on", ["task-1-2"]), ("status", "done")],
)
def test_validate_reports_an_inconsistent_task(roadmap: Roadmap, key: str, value: object) -> None:
    data = roadmap.read(FIRST)
    data["tasks"][0][key] = value
    roadmap.write(FIRST, data)
    assert FIRST in roadmap.refused("validate")
