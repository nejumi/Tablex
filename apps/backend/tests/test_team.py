from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from tabular_harness.db.session import init_db
from tabular_harness.models.entities import AgentSession, ExperimentRun, Job, Project, utc_now
from tabular_harness.services import team
from tabular_harness.services.agent_inbox import list_inbox_entries
from tabular_harness.services.artifacts import LocalArtifactStore
from tabular_harness.services.jobs import create_job
from tabular_harness.worker.runner import SyncWorker

Lab = tuple[Session, Project, AgentSession, Path]


@pytest.fixture()
def lab(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Lab]:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    init_db(engine)
    with Session(engine, expire_on_commit=False) as db:
        project = Project(id="p_team", name="Team")
        lead = AgentSession(
            id="lead",
            project_id=project.id,
            status="running",
            workspace_path=str(tmp_path),
            goal_text="Test",
        )
        db.add_all([project, lead])
        db.commit()

        def review(
            role: str, context: dict[str, Any], cancelled: Callable[[], bool]
        ) -> tuple[team.Reply, str]:
            assert not cancelled()
            if role == "ren":
                assert context["replies"][0]["message"] == "hypothesis"
            text = "hypothesis" if role == "mio" else "challenge"
            return team.Reply(message=text, run_ids=["made_up"]), "test"

        monkeypatch.setattr(team, "review", review)
        yield db, project, lead, tmp_path


def run(db: Session, job: Job, root: Path) -> Job:
    return SyncWorker(
        {"team_review": team.team_review_handler}, LocalArtifactStore(root / "store")
    ).run_job(db, job)


def test_question_stays_private_and_check_parent(lab: Lab) -> None:
    db, project, lead, root = lab
    job = team.enqueue(db, project, team.TeamPost(mode="question", message="why?"), "user")
    assert run(db, job, root).status == "succeeded"
    assert not list_inbox_entries(root)
    thread = team.feed(db, project)["threads"][0]
    assert [r["role"] for r in thread["replies"]] == ["mio", "ren"]
    assert thread["replies"][0]["references"] == []
    post = team.TeamPost(mode="question", message="explain", parent_id=job.id)
    second = team.enqueue(db, project, post, "user")
    ctx = team.context_for(db, project, json.loads(second.input_json))
    assert ctx["thread"][0]["message"] == "why?"
    other = Project(id="p_other", name="other")
    db.add(other)
    db.flush()
    with pytest.raises(ValueError, match="Unknown discussion"):
        team.enqueue(db, other, post, "user")
    with pytest.raises(ValueError, match="inside"):
        team.enqueue(db, project, post.model_copy(update={"mode": "insight"}), "user")


def test_insight_timing_and_restarted_session(lab: Lab) -> None:
    db, project, lead, root = lab
    db.add(ExperimentRun(id="old", project_id=project.id, started_at=utc_now()))
    db.commit()
    job = team.enqueue(db, project, team.TeamPost(mode="insight", message="test timeline"), "user")
    assert list_inbox_entries(root)[0]["content"] == "test timeline"
    lead.status = "completed"
    db.add(ExperimentRun(id="new", project_id=project.id, started_at=utc_now()))
    db.add(
        AgentSession(
            id="new_lead",
            project_id=project.id,
            status="running",
            goal_text="Hi",
            workspace_path=str(root),
        )
    )
    db.commit()
    assert run(db, job, root).status == "succeeded"
    feed = team.feed(db, project)
    assert feed["after_insight"] == ["new"]
    assert feed["threads"][0]["delivery"] == "ended"
    assert len(list_inbox_entries(root)) == 1


def test_lead_review_async_idempotent_with_disposition(
    lab: Lab, monkeypatch: pytest.MonkeyPatch
) -> None:
    db, project, lead, root = lab
    monkeypatch.setenv("TABLEX_TEAM_REVIEWS", "1")
    requests = root / ".tablex/requests/team"
    requests.mkdir(parents=True)
    req = {"action": "consult", "message": "challenge my finding"}
    (requests / "first.json").write_text(json.dumps(req))
    team.process_team_requests(db, project, lead, root)
    ack = json.loads((root / ".tablex/acks/team/first.ack.json").read_text())
    assert ack["status"] == "accepted"
    assert team.respond(db, project, lead, "first.json", req) == ack["discussion"]
    job = db.get(Job, ack["discussion"])
    assert job is not None and job.status == "queued"
    assert run(db, job, root).status == "succeeded"
    assert list_inbox_entries(root)[0]["type"] == "team_review"
    choice = {
        "action": "resolve",
        "discussion": job.id,
        "decision": "test",
        "reason": "confounder",
        "next": "paired check",
    }
    team.respond(db, project, lead, "second.json", choice)
    assert team.feed(db, project)["threads"][0]["decision"]["next"] == "paired check"
    with pytest.raises(ValueError, match="No open"):
        team.respond(db, project, lead, "third.json", choice)


def test_respect_stop_and_retain_partial_answers(lab: Lab, monkeypatch: pytest.MonkeyPatch) -> None:
    db, project, lead, root = lab
    lead.status = "completed"
    create_job(db, job_type="stop_autonomous_loop", project_id=project.id).status = "succeeded"
    db.commit()
    post = team.TeamPost(mode="review")
    with pytest.raises(ValueError, match="off"):
        team.enqueue(db, project, post, "user")
    create_job(db, job_type="start_autonomous_loop", project_id=project.id).status = "succeeded"
    db.commit()
    with pytest.raises(ValueError, match="No active"):
        team.enqueue(db, project, team.TeamPost(mode="insight", message="idea"), "user")

    def partial(
        role: str, context: dict[str, Any], cancelled: Callable[[], bool]
    ) -> tuple[team.Reply, str]:
        if role == "ren":
            raise RuntimeError("offline")
        return team.Reply(message="first", run_ids=[]), "test"

    monkeypatch.setattr(team, "review", partial)
    job = team.enqueue(db, project, post, "user")
    assert run(db, job, root).status == "failed"
    assert len(team.feed(db, project)["threads"][0]["replies"]) == 1
    assert not list_inbox_entries(root)


def test_consent_is_scoped_to_active_session(lab: Lab, monkeypatch: pytest.MonkeyPatch) -> None:
    db, project, lead, root = lab
    monkeypatch.delenv("TABLEX_TEAM_REVIEWS", raising=False)
    assert not team.feed(db, project)["consultations"]
    request = {"action": "consult", "message": "test this"}
    with pytest.raises(ValueError):
        team.respond(db, project, lead, "case", request)
    team.configure(db, project, team.TeamSettings(enabled=True), "user")
    db.commit()
    assert team.feed(db, project)["consultations"]
    assert list_inbox_entries(root)[0]["type"] == "team_consultations"
    job = db.get(Job, team.respond(db, project, lead, "case", request))
    assert job
    team.configure(db, project, team.TeamSettings(enabled=False), "user")
    db.commit()
    assert run(db, job, root).status == "failed"
    assert len(list_inbox_entries(root)) == 2
    team.configure(db, project, team.TeamSettings(enabled=True), "user")
    lead.status = "completed"
    db.add(
        AgentSession(
            id="new",
            project_id=project.id,
            status="running",
            goal_text="new",
            workspace_path=str(root),
        )
    )
    db.commit()
    assert not team.feed(db, project)["consultations"]


def test_team_api_contract(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient
    from tabular_harness.core.config import Settings
    from tabular_harness.main import create_app

    settings = Settings(
        app_display_name="Tablex",
        data_dir=tmp_path / "data",
        database_url=f"sqlite:///{tmp_path / 'data' / 'metadata' / 'app.db'}",
        artifact_root=tmp_path / "data" / "artifacts",
        max_upload_bytes=1048576,
        cors_origins=("http://localhost:5173",),
        api_agent_session_supervisor_enabled=False,
        local_worker_enabled=False,
    )
    with TestClient(create_app(settings)) as client:
        project = client.post("/api/projects", json={"name": "Team"}).json()["id"]
        url = f"/api/projects/{project}/team"
        assert client.get(url).json()["threads"] == []
        assert client.post(url, json={"mode": "consult", "message": "spoof"}).status_code == 422
        assert (
            client.post(
                "/api/jobs", json={"job_type": "team_review", "project_id": project}
            ).status_code
            == 422
        )
        assert client.put(url + "/consultations", json={"enabled": True}).status_code == 409
        assert client.post(url, json={"mode": "insight", "message": "hello"}).status_code == 409
        assert client.post(url, json={"mode": "question", "message": " "}).status_code == 409
        posted = client.post(url, json={"mode": "question", "message": "why?"})
        assert posted.status_code == 202
        thread = client.get(url).json()["threads"][0]
        assert thread["id"] == posted.json()["id"] and thread["status"] == "queued"
        assert thread["replies"] == [] and thread["decision"] is None
