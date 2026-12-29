from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from tabular_harness.core.ids import new_id
from tabular_harness.core.json import dumps_json, loads_json
from tabular_harness.models.entities import Job, Project, utc_now

JOB_TYPES = {
    "profile_dataset",
    "infer_assumptions",
    "design_evaluation_candidates",
    "compare_evaluation_scenarios",
    "review_evaluation_approval",
    "build_split_manifest",
    "run_benchmark_fixture_smoke",
    "create_benchmark_collection_plan",
    "create_benchmark_evidence_pack",
    "create_relational_feature_plan",
    "build_relational_feature_recipe",
    "diagnose_relational_feature_scenarios",
    "upload_relational_schema_hint",
    "upload_data_bundle",
    "select_primary_table",
    "run_public_benchmark_workflow",
    "run_baseline",
    "train_model_candidates",
    "plan_baseline_strategy",
    "create_adaptive_strategy_brief",
    "save_guided_journey_snapshot",
    "save_autonomous_decision_brief",
    "compare_guided_journey_snapshots",
    "start_autonomous_loop",
    "continue_autonomous_session",
    "stop_autonomous_loop",
    "run_agent_task",
    "agent_chat_turn",
    "team_review",
    "run_planned_agent_task_codex",
    "run_planned_agent_task_stub",
    "validate_model_package",
    "plan_agent_task",
    "plan_research",
    "create_research_source_pack",
    "run_research_source_pack_stub",
    "create_research_synthesis",
    "generate_research_brief",
    "generate_approach_candidates",
    "draft_project_report",
    "create_visualization_spec",
    "generate_insights",
    "generate_decision_dashboard",
    "generate_decision_report",
    "run_eda_review",
    "create_notebook_authoring_brief",
    "prepare_data_understanding_notebook_authoring",
    "prepare_model_diagnostics_notebook_authoring",
    "prewarm_native_marimo_session",
    "generate_data_understanding_notebook",
    "generate_model_diagnostics_notebook",
    "materialize_model_diagnostics_artifacts",
    "plan_notebook_execution",
    "prepare_result_notebook_evidence",
    "prepare_agent_context",
    "prepare_planned_agent_workspace",
    "review_agent_task_readiness",
    "analyze_evaluation_diagnostics",
    "create_experiment_plan",
    "compare_experiments",
    "draft_run_report",
    "post_run_reading_workflow",
    "analyze_data_quality",
    "probe_kaggle_benchmark_access",
    "fetch_kaggle_competition_inventory",
    "download_kaggle_selected_files",
    "download_public_benchmark_archive",
    "import_benchmark_dataset",
    "create_benchmark_scenario_pack",
    "translate_tier3_content",
    "generate_user_avatar_candidates",
    "register_prediction_pipeline",
    "run_prediction_pipeline",
    "run_agent_compute",
    "score_pilot_outcomes",
}

TERMINAL_STATUSES = {"succeeded", "failed", "cancelled", "timed_out"}
RUNNABLE_STATUSES = {"queued"}
POWER_CONTROLLED_JOB_TYPES = {
    "agent_chat_turn",
    "team_review",
    "continue_autonomous_session",
    "run_agent_compute",
    "run_agent_task",
    "run_planned_agent_task_codex",
}
APPROVAL_REQUIRED_JOB_TYPES = {"run_agent_task"}
JOB_LOCK_EXPIRY_SECONDS = 10 * 60
STALE_RUNNING_JOB_TIMEOUT_SECONDS = {
    "agent_chat_turn": 5 * 60,
    "team_review": 6 * 60,
    "continue_autonomous_session": 10 * 60,
    # Planned Codex tasks run with a 30-minute execution policy. The extra
    # grace period covers workspace ingestion and worker cleanup after Codex exits.
    "run_planned_agent_task_codex": 40 * 60,
    "select_primary_table": 15 * 60,
    "upload_data_bundle": 60 * 60,
}


def project_agent_power_was_explicitly_stopped(db: Session, project: Project) -> bool:
    if project.current_phase == "AUTONOMOUS_LOOP":
        return False
    if project.status == "deleting":
        return True
    # A completed restart supersedes an earlier pause even after the phase returns to IDLE.
    latest = db.scalar(
        select(Job.job_type)
        .where(
            Job.project_id == project.id,
            or_(
                (Job.job_type == "stop_autonomous_loop") & (Job.status != "cancelled"),
                (Job.job_type == "start_autonomous_loop") & (Job.status == "succeeded"),
            ),
        )
        .order_by(Job.created_at.desc(), Job.job_type.desc())
        .limit(1)
    )
    return latest == "stop_autonomous_loop"


def create_job(
    db: Session,
    *,
    job_type: str,
    project_id: str | None,
    input_payload: dict[str, Any] | None = None,
    context: dict[str, Any] | None = None,
    policy: dict[str, Any] | None = None,
    dependency_job_ids: list[str] | None = None,
    priority: int = 50,
    max_attempts: int = 1,
    approval_required: bool = False,
    run_after: datetime | None = None,
    created_by: str | None = None,
) -> Job:
    if job_type not in JOB_TYPES:
        raise ValueError(f"Unsupported job type: {job_type}")
    effective_policy = policy or {}
    requires_approval = approval_required or job_requires_approval(job_type, effective_policy)
    job = Job(
        id=new_id("job"),
        project_id=project_id,
        job_type=job_type,
        status="approval_required" if requires_approval else "queued",
        priority=priority,
        max_attempts=max_attempts,
        input_json=dumps_json(input_payload or {}),
        output_json="{}",
        context_json=dumps_json(context or {}),
        policy_json=dumps_json(effective_policy),
        dependency_job_ids_json=dumps_json(dependency_job_ids or []),
        approval_required=requires_approval,
        run_after=run_after,
        created_by=created_by or project_owner_id(db, project_id),
    )
    db.add(job)
    db.flush()
    return job


def project_owner_id(db: Session, project_id: str | None) -> str:
    if not project_id:
        return "local-user"
    project = db.get(Project, project_id)
    return project.created_by if project is not None and project.created_by else "local-user"


def mark_job_running(job: Job) -> None:
    job.status = "running"
    job.attempt_count += 1
    job.error_message = None
    job.started_at = utc_now()
    job.updated_at = utc_now()


def mark_job_succeeded(job: Job, output: dict[str, Any] | None = None) -> None:
    job.status = "succeeded"
    job.output_json = dumps_json(output or {})
    job.locked_by = None
    job.locked_at = None
    job.ended_at = utc_now()
    job.updated_at = utc_now()


def mark_job_waiting(job: Job, status: str, output: dict[str, Any] | None = None) -> None:
    if status not in {"waiting_for_agent", "waiting_for_agent_review"}:
        raise ValueError(f"Unsupported waiting job status: {status}")
    job.status = status
    job.output_json = dumps_json(output or {})
    job.locked_by = None
    job.locked_at = None
    job.ended_at = None
    job.updated_at = utc_now()


def mark_job_failed(job: Job, error_message: str, output: dict[str, Any] | None = None) -> None:
    job.status = "failed"
    job.error_message = error_message
    job.output_json = dumps_json(output or {})
    job.locked_by = None
    job.locked_at = None
    job.ended_at = utc_now()
    job.updated_at = utc_now()


def mark_job_timed_out(job: Job, error_message: str, output: dict[str, Any] | None = None) -> None:
    job.status = "timed_out"
    job.error_message = error_message
    job.output_json = dumps_json(output or {})
    job.locked_by = None
    job.locked_at = None
    job.ended_at = utc_now()
    job.updated_at = utc_now()


def approve_job(job: Job, *, approved_by: str = "local-user") -> None:
    if job.status != "approval_required":
        return
    job.status = "queued"
    job.approved_by = approved_by
    job.approved_at = utc_now()
    job.updated_at = utc_now()


def cancel_job(job: Job, *, cancelled_by: str = "local-user") -> None:
    if job.status in TERMINAL_STATUSES:
        return
    job.status = "cancelled"
    job.cancelled_by = cancelled_by
    job.locked_by = None
    job.locked_at = None
    job.ended_at = utc_now()
    job.updated_at = utc_now()


def retry_job(job: Job) -> None:
    if job.status not in {"failed", "cancelled", "timed_out"}:
        raise ValueError("Only failed, cancelled, or timed_out jobs can be retried")
    if job.attempt_count >= job.max_attempts:
        raise ValueError("Job has reached max_attempts")
    job.status = "queued"
    job.error_message = None
    job.output_json = "{}"
    job.locked_by = None
    job.locked_at = None
    job.ended_at = None
    job.updated_at = utc_now()


def acquire_next_job(
    db: Session,
    *,
    worker_id: str,
    job_types: set[str] | None = None,
    project_id: str | None = None,
) -> Job | None:
    now = utc_now()
    reap_stale_running_jobs(db, now=now)
    stmt = select(Job).where(Job.status.in_(RUNNABLE_STATUSES)).order_by(Job.priority.desc(), Job.created_at)
    if job_types:
        stmt = stmt.where(Job.job_type.in_(job_types))
    if project_id is not None:
        stmt = stmt.where(Job.project_id == project_id)
    candidates = db.scalars(stmt.limit(50)).all()
    for job in candidates:
        if job.job_type in POWER_CONTROLLED_JOB_TYPES and job.project_id is not None:
            project = db.get(Project, job.project_id)
            if project is None or project_agent_power_was_explicitly_stopped(db, project):
                cancel_job(job, cancelled_by="tablex-agent-power-boundary")
                continue
        if job.locked_by and not queued_job_lock_is_stale(job, now=now):
            continue
        run_after = job.run_after
        if run_after is not None and run_after.tzinfo is None:
            run_after = run_after.replace(tzinfo=timezone.utc)
        if run_after and run_after > now:
            continue
        if not dependencies_satisfied(db, job):
            continue
        stale_cutoff = now - timedelta(seconds=JOB_LOCK_EXPIRY_SECONDS)
        claim = db.execute(
            update(Job)
            .where(
                Job.id == job.id,
                Job.status.in_(RUNNABLE_STATUSES),
                or_(Job.locked_by.is_(None), Job.locked_at.is_(None), Job.locked_at <= stale_cutoff),
            )
            .values(locked_by=worker_id, locked_at=now, updated_at=now)
            .execution_options(synchronize_session=False)
        )
        if claim.rowcount != 1:
            continue
        db.flush()
        db.expire_all()
        return db.get(Job, job.id)
    return None


def requeue_waiting_agent_chat_jobs(
    db: Session,
    *,
    now: datetime | None = None,
    project_id: str | None = None,
) -> int:
    """Recover chat turns left waiting by the former main-session-only reply path."""
    observed_at = now or utc_now()
    stmt = select(Job).where(
        Job.job_type == "agent_chat_turn",
        Job.status == "waiting_for_agent",
    )
    if project_id is not None:
        stmt = stmt.where(Job.project_id == project_id)
    jobs = list(db.scalars(stmt.order_by(Job.created_at)).all())
    for job in jobs:
        project = db.get(Project, job.project_id) if job.project_id is not None else None
        if project is None or project_agent_power_was_explicitly_stopped(db, project):
            cancel_job(job, cancelled_by="tablex-agent-power-boundary")
            continue
        job.status = "queued"
        job.locked_by = None
        job.locked_at = None
        job.run_after = None
        job.updated_at = observed_at
    if jobs:
        db.flush()
    return len(jobs)


def requeue_interrupted_agent_compute_jobs(db: Session, *, now: datetime | None = None) -> int:
    """Migrate compute jobs interrupted before durable executor reattachment existed."""
    observed_at = now or utc_now()
    jobs = list(
        db.scalars(
            select(Job)
            .where(
                Job.job_type == "run_agent_compute",
                Job.status == "timed_out",
            )
            .order_by(Job.created_at)
        ).all()
    )
    recovered = 0
    for job in jobs:
        project = db.get(Project, job.project_id) if job.project_id is not None else None
        if project is None or project_agent_power_was_explicitly_stopped(db, project):
            continue
        output = loads_json(job.output_json, {})
        if output.get("schema_version") != "orphaned_worker_job.v1":
            continue
        job.status = "queued"
        job.error_message = None
        job.output_json = dumps_json(
            {
                "schema_version": "interrupted_compute_job_recovery.v1",
                "previous_status": "timed_out",
                "recovery": "reattach_or_restart_durable_compute_execution",
            }
        )
        job.locked_by = None
        job.locked_at = None
        job.run_after = None
        job.ended_at = None
        job.updated_at = observed_at
        recovered += 1
    if recovered:
        db.flush()
    return recovered


def reap_stale_running_jobs(db: Session, *, now: datetime | None = None) -> int:
    observed_at = now or utc_now()
    candidates = db.scalars(
        select(Job).where(
            Job.status == "running",
            Job.job_type.in_(set(STALE_RUNNING_JOB_TIMEOUT_SECONDS)),
        )
    ).all()
    reaped = 0
    for job in candidates:
        timeout_seconds = STALE_RUNNING_JOB_TIMEOUT_SECONDS[job.job_type]
        reference = latest_job_activity_at(job)
        if reference.tzinfo is None:
            reference = reference.replace(tzinfo=timezone.utc)
        if (observed_at - reference).total_seconds() < timeout_seconds:
            continue
        mark_job_timed_out(
            job,
            f"{job.job_type} exceeded the local worker stale-running timeout of {timeout_seconds}s.",
            {
                "schema_version": "stale_running_job_timeout.v1",
                "job_type": job.job_type,
                "timeout_seconds": timeout_seconds,
                "stale_reference_at": reference.isoformat(),
            },
        )
        reaped += 1
    if reaped:
        db.flush()
    return reaped


def reap_orphaned_worker_jobs(db: Session, *, worker_id: str) -> int:
    """Close jobs left running by a previous process with the same worker identity."""
    candidates = db.scalars(
        select(Job).where(Job.status == "running", Job.locked_by == worker_id)
    ).all()
    for job in candidates:
        if job.job_type == "run_agent_compute":
            project = db.get(Project, job.project_id) if job.project_id is not None else None
            if project is None or project_agent_power_was_explicitly_stopped(db, project):
                cancel_job(job, cancelled_by="tablex-agent-power-boundary")
                continue
            job.status = "queued"
            job.output_json = dumps_json(
                {
                    "schema_version": "orphaned_worker_job_recovery.v1",
                    "job_type": job.job_type,
                    "worker_id": worker_id,
                    "recovery": "reattach_to_durable_compute_execution",
                }
            )
            job.locked_by = None
            job.locked_at = None
            job.ended_at = None
            job.updated_at = utc_now()
            continue
        mark_job_timed_out(
            job,
            f"{job.job_type} was interrupted when worker {worker_id} restarted.",
            {
                "schema_version": "orphaned_worker_job.v1",
                "job_type": job.job_type,
                "worker_id": worker_id,
                "recovery": "worker_startup",
            },
        )
    if candidates:
        db.flush()
    return len(candidates)


def latest_job_activity_at(job: Job) -> datetime:
    timestamps = [job.updated_at, job.locked_at, job.started_at, job.created_at]
    normalized: list[datetime] = []
    for timestamp in timestamps:
        if timestamp is None:
            continue
        normalized.append(timestamp.replace(tzinfo=timezone.utc) if timestamp.tzinfo is None else timestamp)
    return max(normalized) if normalized else utc_now()


def queued_job_lock_is_stale(job: Job, *, now: datetime | None = None) -> bool:
    if not job.locked_by:
        return True
    if job.locked_at is None:
        return True
    observed_now = now or utc_now()
    locked_at = job.locked_at
    if locked_at.tzinfo is None:
        locked_at = locked_at.replace(tzinfo=timezone.utc)
    return (observed_now - locked_at).total_seconds() >= JOB_LOCK_EXPIRY_SECONDS


def dependencies_satisfied(db: Session, job: Job) -> bool:
    dependency_ids = loads_json(job.dependency_job_ids_json, [])
    if not dependency_ids:
        return True
    dependencies = db.scalars(select(Job).where(Job.id.in_([str(item) for item in dependency_ids]))).all()
    statuses = {dependency.id: dependency.status for dependency in dependencies}
    return all(statuses.get(str(job_id)) == "succeeded" for job_id in dependency_ids)


def job_requires_approval(job_type: str, policy: dict[str, Any]) -> bool:
    if policy.get("approval_mode") == "endpoint_invocation":
        return False
    if job_type in APPROVAL_REQUIRED_JOB_TYPES:
        return True
    if policy.get("network") in {"restricted", "full"}:
        return True
    if policy.get("allow_external_network") is True:
        return True
    if policy.get("allow_production_write") is True:
        return True
    return False
