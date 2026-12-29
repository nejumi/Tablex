from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("email"),)

    id: Mapped[str] = mapped_column(String, primary_key=True)
    org_id: Mapped[str] = mapped_column(String, default="local-org", nullable=False)
    email: Mapped[str] = mapped_column(String, nullable=False)
    display_name: Mapped[str | None] = mapped_column(String)
    password_hash: Mapped[str | None] = mapped_column(Text)
    auth_provider: Mapped[str] = mapped_column(String, default="password", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    locale: Mapped[str] = mapped_column(String, default="en-US", nullable=False)
    requested_locale: Mapped[str] = mapped_column(String, default="", nullable=False)
    dynamic_language_request: Mapped[str] = mapped_column(Text, default="", nullable=False)
    display_theme: Mapped[str] = mapped_column(String, default="light", nullable=False)
    intervention_countdown_seconds: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    agent_model: Mapped[str] = mapped_column(String, default="codex-default", nullable=False)
    utility_model: Mapped[str] = mapped_column(String, default="utility-default", nullable=False)
    chat_submit_shortcut: Mapped[str] = mapped_column(String, default="locale_default", nullable=False)
    user_avatar_data_url: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    __table_args__ = (UniqueConstraint("session_token_hash"),)

    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id"), nullable=False)
    session_token_hash: Mapped[str] = mapped_column(String, nullable=False)
    user_agent: Mapped[str | None] = mapped_column(Text)
    ip_address: Mapped[str | None] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    org_id: Mapped[str] = mapped_column(String, default="local-org", nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    task_type: Mapped[str | None] = mapped_column(String)
    target_column: Mapped[str | None] = mapped_column(String)
    primary_dataset_snapshot_id: Mapped[str | None] = mapped_column(String)
    current_phase: Mapped[str] = mapped_column(String, default="DRAFT", nullable=False)
    status: Mapped[str] = mapped_column(String, default="active", nullable=False)
    autonomy_mode: Mapped[str] = mapped_column(String, default="full_auto", nullable=False)
    created_by: Mapped[str] = mapped_column(String, default="local-user", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class Artifact(Base):
    __tablename__ = "artifacts"
    __table_args__ = (
        UniqueConstraint("project_id", "asset_type", "name", "version"),
        Index("ix_artifacts_project_created", "project_id", "created_at"),
        Index("ix_artifacts_project_type_created", "project_id", "asset_type", "created_at"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    org_id: Mapped[str] = mapped_column(String, default="local-org", nullable=False)
    project_id: Mapped[str | None] = mapped_column(String, ForeignKey("projects.id"))
    asset_type: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    uri: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String, nullable=False)
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_by: Mapped[str | None] = mapped_column(String, default="local-user")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class DatasetSnapshot(Base):
    __tablename__ = "dataset_snapshots"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    artifact_id: Mapped[str] = mapped_column(String, ForeignKey("artifacts.id"), nullable=False)
    source_type: Mapped[str] = mapped_column(String, nullable=False)
    source_ref: Mapped[str | None] = mapped_column(Text)
    row_count: Mapped[int | None] = mapped_column(Integer)
    column_count: Mapped[int | None] = mapped_column(Integer)
    schema_hash: Mapped[str] = mapped_column(String, nullable=False)
    data_hash: Mapped[str | None] = mapped_column(String)
    parent_snapshot_id: Mapped[str | None] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class SemanticCatalog(Base):
    __tablename__ = "semantic_catalogs"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    dataset_snapshot_id: Mapped[str] = mapped_column(
        String, ForeignKey("dataset_snapshots.id"), nullable=False
    )
    artifact_id: Mapped[str | None] = mapped_column(String, ForeignKey("artifacts.id"))
    columns_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    question_set_id: Mapped[str] = mapped_column(String, nullable=False)
    topic: Mapped[str | None] = mapped_column(String)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    why_it_matters: Mapped[str] = mapped_column(Text, nullable=False)
    default_assumption: Mapped[str | None] = mapped_column(Text)
    impact_if_wrong: Mapped[str | None] = mapped_column(Text)
    choices_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    status: Mapped[str] = mapped_column(String, default="open", nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    risk_level: Mapped[str] = mapped_column(String, default="medium", nullable=False)
    value_of_answer: Mapped[str] = mapped_column(String, default="medium", nullable=False)
    can_proceed_without_answer: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    fallback_policy: Mapped[str] = mapped_column(String, default="conservative_default", nullable=False)
    related_assumption_id: Mapped[str | None] = mapped_column(String)
    blocks_next_phase: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Answer(Base):
    __tablename__ = "answers"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    question_id: Mapped[str] = mapped_column(String, ForeignKey("questions.id"), nullable=False)
    answered_by: Mapped[str] = mapped_column(String, default="local-user", nullable=False)
    answer_value: Mapped[str] = mapped_column(Text, nullable=False)
    answer_text: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Assumption(Base):
    __tablename__ = "assumptions"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    topic: Mapped[str] = mapped_column(String, nullable=False)
    subject_type: Mapped[str | None] = mapped_column(String)
    subject_ref: Mapped[str | None] = mapped_column(String)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    risk_level: Mapped[str] = mapped_column(String, nullable=False)
    fallback_policy: Mapped[str] = mapped_column(String, nullable=False)
    requires_user_confirmation: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by_type: Mapped[str] = mapped_column(String, default="system", nullable=False)
    created_by: Mapped[str | None] = mapped_column(String, default="local-user")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class Evidence(Base):
    __tablename__ = "evidence"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    strength: Mapped[str] = mapped_column(String, nullable=False)
    source_artifact_id: Mapped[str | None] = mapped_column(String, ForeignKey("artifacts.id"))
    source_run_id: Mapped[str | None] = mapped_column(String)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AssumptionEvidenceLink(Base):
    __tablename__ = "assumption_evidence_links"
    __table_args__ = (UniqueConstraint("assumption_id", "evidence_id"),)

    id: Mapped[str] = mapped_column(String, primary_key=True)
    assumption_id: Mapped[str] = mapped_column(String, ForeignKey("assumptions.id"), nullable=False)
    evidence_id: Mapped[str] = mapped_column(String, ForeignKey("evidence.id"), nullable=False)
    effect: Mapped[str] = mapped_column(String, nullable=False)
    weight: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class EvaluationCandidate(Base):
    __tablename__ = "evaluation_candidates"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    dataset_snapshot_id: Mapped[str] = mapped_column(
        String, ForeignKey("dataset_snapshots.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    scenario_id: Mapped[str | None] = mapped_column(String)
    split_type: Mapped[str] = mapped_column(String, nullable=False)
    split_params_json: Mapped[str] = mapped_column(Text, default="{}", server_default="{}", nullable=False)
    primary_metric: Mapped[str] = mapped_column(String, nullable=False)
    secondary_metrics_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    time_column: Mapped[str | None] = mapped_column(String)
    group_column: Mapped[str | None] = mapped_column(String)
    stratify_column: Mapped[str | None] = mapped_column(String)
    excluded_columns_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    assumption_ids_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    rationale_md: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    risk_level: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    created_by: Mapped[str | None] = mapped_column(String, default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class EvaluationSpec(Base):
    __tablename__ = "evaluation_specs"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    dataset_snapshot_id: Mapped[str] = mapped_column(
        String, ForeignKey("dataset_snapshots.id"), nullable=False
    )
    source_evaluation_candidate_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("evaluation_candidates.id")
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    split_type: Mapped[str] = mapped_column(String, nullable=False)
    split_params_json: Mapped[str] = mapped_column(Text, default="{}", server_default="{}", nullable=False)
    primary_metric: Mapped[str] = mapped_column(String, nullable=False)
    secondary_metrics_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    time_column: Mapped[str | None] = mapped_column(String)
    group_column: Mapped[str | None] = mapped_column(String)
    stratify_column: Mapped[str | None] = mapped_column(String)
    excluded_columns_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    assumption_ids_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    rationale_md: Mapped[str] = mapped_column(Text, nullable=False)
    risk_level: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, default="draft", nullable=False)
    created_by: Mapped[str | None] = mapped_column(String, default="local-user")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class SplitManifest(Base):
    __tablename__ = "split_manifests"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    evaluation_spec_id: Mapped[str] = mapped_column(
        String, ForeignKey("evaluation_specs.id"), nullable=False
    )
    artifact_id: Mapped[str] = mapped_column(String, ForeignKey("artifacts.id"), nullable=False)
    train_count: Mapped[int] = mapped_column(Integer, nullable=False)
    valid_count: Mapped[int] = mapped_column(Integer, nullable=False)
    test_count: Mapped[int | None] = mapped_column(Integer)
    summary_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ExperimentRun(Base):
    __tablename__ = "experiment_runs"
    __table_args__ = (Index("ix_experiment_runs_project_started", "project_id", "started_at"),)

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    idea_id: Mapped[str | None] = mapped_column(String)
    dataset_snapshot_id: Mapped[str | None] = mapped_column(String, ForeignKey("dataset_snapshots.id"))
    evaluation_spec_id: Mapped[str | None] = mapped_column(String, ForeignKey("evaluation_specs.id"))
    evaluation_candidate_id: Mapped[str | None] = mapped_column(String, ForeignKey("evaluation_candidates.id"))
    split_manifest_id: Mapped[str | None] = mapped_column(String, ForeignKey("split_manifests.id"))
    feature_set_id: Mapped[str | None] = mapped_column(String)
    model_version_id: Mapped[str | None] = mapped_column(String)
    runner_type: Mapped[str] = mapped_column(String, default="local_stub", nullable=False)
    status: Mapped[str] = mapped_column(String, default="created", nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    params_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    metrics_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    summary_md: Mapped[str | None] = mapped_column(Text)
    failure_reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str | None] = mapped_column(String, default="local-user")


class DeliverableExpectation(Base):
    __tablename__ = "deliverable_expectations"
    __table_args__ = (
        UniqueConstraint("project_id", "kind", "subject_ref"),
        Index("ix_deliverable_expectations_project_status", "project_id", "status", "created_at"),
        Index("ix_deliverable_expectations_project_subject", "project_id", "subject_ref"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    kind: Mapped[str] = mapped_column(String, nullable=False)
    subject_ref: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, default="open", nullable=False)
    created_from: Mapped[str] = mapped_column(Text, default="", nullable=False)
    fulfilled_by_artifact_id: Mapped[str | None] = mapped_column(String, ForeignKey("artifacts.id"))
    fulfilled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    waived_rationale: Mapped[str | None] = mapped_column(Text)
    notification_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class ResearchPlan(Base):
    __tablename__ = "research_plans"
    __table_args__ = (
        UniqueConstraint("project_id"),
        Index("ix_research_plans_project_updated", "project_id", "updated_at"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    org_id: Mapped[str] = mapped_column(String, default="local-org", nullable=False)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    active_revision_id: Mapped[str | None] = mapped_column(String)
    created_by: Mapped[str | None] = mapped_column(String, default="local-user")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class ResearchPlanRevision(Base):
    __tablename__ = "research_plan_revisions"
    __table_args__ = (
        UniqueConstraint("research_plan_id", "revision_index"),
        UniqueConstraint("research_plan_id", "document_hash"),
        Index("ix_research_plan_revisions_plan_created", "research_plan_id", "created_at"),
        Index("ix_research_plan_revisions_project_created", "project_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    org_id: Mapped[str] = mapped_column(String, default="local-org", nullable=False)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    research_plan_id: Mapped[str] = mapped_column(String, ForeignKey("research_plans.id"), nullable=False)
    parent_revision_id: Mapped[str | None] = mapped_column(String, ForeignKey("research_plan_revisions.id"))
    revision_index: Mapped[int] = mapped_column(Integer, nullable=False)
    author_type: Mapped[str] = mapped_column(String, default="codex", nullable=False)
    author_id: Mapped[str | None] = mapped_column(String)
    reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    document_json: Mapped[str] = mapped_column(Text, nullable=False)
    document_hash: Mapped[str] = mapped_column(String, nullable=False)
    source_artifact_id: Mapped[str | None] = mapped_column(String, ForeignKey("artifacts.id"))
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ResearchPlanCurrentWork(Base):
    __tablename__ = "research_plan_current_work"
    __table_args__ = (
        UniqueConstraint("research_plan_id"),
        Index("ix_research_plan_current_work_project_updated", "project_id", "updated_at"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    org_id: Mapped[str] = mapped_column(String, default="local-org", nullable=False)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    research_plan_id: Mapped[str] = mapped_column(String, ForeignKey("research_plans.id"), nullable=False)
    revision_id: Mapped[str | None] = mapped_column(String, ForeignKey("research_plan_revisions.id"))
    node_id: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, default="active", nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    expected_outputs_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    updated_by_type: Mapped[str] = mapped_column(String, default="codex", nullable=False)
    updated_by: Mapped[str | None] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class ResearchBrief(Base):
    __tablename__ = "research_briefs"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    dataset_snapshot_id: Mapped[str | None] = mapped_column(String, ForeignKey("dataset_snapshots.id"))
    evaluation_spec_id: Mapped[str | None] = mapped_column(String, ForeignKey("evaluation_specs.id"))
    title: Mapped[str] = mapped_column(String, nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    summary_md: Mapped[str] = mapped_column(Text, nullable=False)
    sources_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    key_findings_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    recommended_approaches_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    artifact_id: Mapped[str | None] = mapped_column(String, ForeignKey("artifacts.id"))
    status: Mapped[str] = mapped_column(String, default="draft", nullable=False)
    created_by_type: Mapped[str] = mapped_column(String, default="system", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Idea(Base):
    __tablename__ = "ideas"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    dataset_snapshot_id: Mapped[str | None] = mapped_column(String, ForeignKey("dataset_snapshots.id"))
    evaluation_spec_id: Mapped[str | None] = mapped_column(String, ForeignKey("evaluation_specs.id"))
    research_brief_id: Mapped[str | None] = mapped_column(String, ForeignKey("research_briefs.id"))
    title: Mapped[str] = mapped_column(String, nullable=False)
    hypothesis: Mapped[str] = mapped_column(Text, nullable=False)
    approach_type: Mapped[str] = mapped_column(String, nullable=False)
    rationale_md: Mapped[str] = mapped_column(Text, nullable=False)
    feature_strategy_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    modeling_strategy_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    evaluation_notes_md: Mapped[str | None] = mapped_column(Text)
    expected_artifacts_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    agent_task_contract_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    risk_level: Mapped[str] = mapped_column(String, default="medium", nullable=False)
    status: Mapped[str] = mapped_column(String, default="proposed", nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    artifact_id: Mapped[str | None] = mapped_column(String, ForeignKey("artifacts.id"))
    created_by_type: Mapped[str] = mapped_column(String, default="system", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    report_type: Mapped[str] = mapped_column(String, nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    artifact_id: Mapped[str] = mapped_column(String, ForeignKey("artifacts.id"), nullable=False)
    source_asset_ids_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    status: Mapped[str] = mapped_column(String, default="draft", nullable=False)
    created_by_type: Mapped[str] = mapped_column(String, default="system", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class VisualizationSpec(Base):
    __tablename__ = "visualization_specs"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    chart_type: Mapped[str] = mapped_column(String, nullable=False)
    spec_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    source_artifact_id: Mapped[str | None] = mapped_column(String, ForeignKey("artifacts.id"))
    artifact_id: Mapped[str] = mapped_column(String, ForeignKey("artifacts.id"), nullable=False)
    status: Mapped[str] = mapped_column(String, default="draft", nullable=False)
    created_by_type: Mapped[str] = mapped_column(String, default="system", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Insight(Base):
    __tablename__ = "insights"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    insight_type: Mapped[str] = mapped_column(String, nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String, default="info", nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    status: Mapped[str] = mapped_column(String, default="open", nullable=False)
    source_asset_ids_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    evidence_ids_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    artifact_id: Mapped[str] = mapped_column(String, ForeignKey("artifacts.id"), nullable=False)
    created_by_type: Mapped[str] = mapped_column(String, default="system", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ModelVersion(Base):
    __tablename__ = "model_versions"
    __table_args__ = (UniqueConstraint("project_id", "name", "version"),)

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    experiment_run_id: Mapped[str] = mapped_column(String, ForeignKey("experiment_runs.id"), nullable=False)
    dataset_snapshot_id: Mapped[str | None] = mapped_column(String, ForeignKey("dataset_snapshots.id"))
    evaluation_spec_id: Mapped[str | None] = mapped_column(String, ForeignKey("evaluation_specs.id"))
    split_manifest_id: Mapped[str | None] = mapped_column(String, ForeignKey("split_manifests.id"))
    artifact_id: Mapped[str] = mapped_column(String, ForeignKey("artifacts.id"), nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    model_family: Mapped[str] = mapped_column(String, nullable=False)
    model_type: Mapped[str] = mapped_column(String, nullable=False)
    task_type: Mapped[str] = mapped_column(String, nullable=False)
    target_column: Mapped[str | None] = mapped_column(String)
    primary_metric_name: Mapped[str | None] = mapped_column(String)
    primary_metric_value: Mapped[float | None] = mapped_column(Float)
    metrics_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    params_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    status: Mapped[str] = mapped_column(String, default="created", nullable=False)
    created_by: Mapped[str | None] = mapped_column(String, default="local-user")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class PilotDeployment(Base):
    __tablename__ = "pilot_deployments"
    __table_args__ = (Index("ix_pilot_deployments_project_status", "project_id", "status"),)

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    pipeline_artifact_id: Mapped[str] = mapped_column(String, ForeignKey("artifacts.id"), nullable=False)
    model_version_id: Mapped[str | None] = mapped_column(String, ForeignKey("model_versions.id"))
    experiment_run_id: Mapped[str | None] = mapped_column(String, ForeignKey("experiment_runs.id"))
    status: Mapped[str] = mapped_column(String, default="active", nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)


class PilotPredictionBatch(Base):
    __tablename__ = "pilot_prediction_batches"
    __table_args__ = (Index("ix_pilot_prediction_batches_deployment_created", "deployment_id", "created_at"),)

    id: Mapped[str] = mapped_column(String, primary_key=True)
    deployment_id: Mapped[str] = mapped_column(String, ForeignKey("pilot_deployments.id"), nullable=False)
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    input_artifact_id: Mapped[str] = mapped_column(String, ForeignKey("artifacts.id"), nullable=False)
    predictions_artifact_id: Mapped[str] = mapped_column(String, ForeignKey("artifacts.id"), nullable=False)
    row_count: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class PilotOutcomeBatch(Base):
    __tablename__ = "pilot_outcome_batches"
    __table_args__ = (Index("ix_pilot_outcome_batches_deployment_ingested", "deployment_id", "ingested_at"),)

    id: Mapped[str] = mapped_column(String, primary_key=True)
    deployment_id: Mapped[str] = mapped_column(String, ForeignKey("pilot_deployments.id"), nullable=False)
    outcomes_artifact_id: Mapped[str] = mapped_column(String, ForeignKey("artifacts.id"), nullable=False)
    join_keys_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    matched_rows: Mapped[int | None] = mapped_column(Integer)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    org_id: Mapped[str] = mapped_column(String, default="local-org", nullable=False)
    asset_type: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    scope: Mapped[str] = mapped_column(String, default="organization", nullable=False)
    owner_user_id: Mapped[str | None] = mapped_column(String)
    tags_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    semantic_tags_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    latest_version_id: Mapped[str | None] = mapped_column(String)
    visibility: Mapped[str] = mapped_column(String, default="private", nullable=False)
    status: Mapped[str] = mapped_column(String, default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class AssetVersion(Base):
    __tablename__ = "asset_versions"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    asset_id: Mapped[str] = mapped_column(String, ForeignKey("assets.id"), nullable=False)
    version: Mapped[str] = mapped_column(String, nullable=False)
    artifact_id: Mapped[str] = mapped_column(String, ForeignKey("artifacts.id"), nullable=False)
    digest: Mapped[str] = mapped_column(String, nullable=False)
    inputs_schema_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    outputs_schema_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    runtime_requirements_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_from_project_id: Mapped[str | None] = mapped_column(String)
    created_from_run_id: Mapped[str | None] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="active", nullable=False)
    created_by: Mapped[str | None] = mapped_column(String, default="local-user")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AssetReference(Base):
    __tablename__ = "asset_references"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    source_type: Mapped[str] = mapped_column(String, nullable=False)
    source_id: Mapped[str] = mapped_column(String, nullable=False)
    target_asset_id: Mapped[str] = mapped_column(String, ForeignKey("assets.id"), nullable=False)
    target_asset_version_id: Mapped[str] = mapped_column(
        String, ForeignKey("asset_versions.id"), nullable=False
    )
    relation_type: Mapped[str] = mapped_column(String, nullable=False)
    locked: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class LineageEdge(Base):
    __tablename__ = "lineage_edges"
    __table_args__ = (
        Index("ix_lineage_edges_project_created", "project_id", "created_at"),
        Index("ix_lineage_edges_project_relation", "project_id", "relation_type"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    org_id: Mapped[str] = mapped_column(String, default="local-org", nullable=False)
    project_id: Mapped[str | None] = mapped_column(String, ForeignKey("projects.id"))
    from_asset_type: Mapped[str] = mapped_column(String, nullable=False)
    from_asset_id: Mapped[str] = mapped_column(String, nullable=False)
    to_asset_type: Mapped[str] = mapped_column(String, nullable=False)
    to_asset_id: Mapped[str] = mapped_column(String, nullable=False)
    relation_type: Mapped[str] = mapped_column(String, nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AgentSession(Base):
    __tablename__ = "agent_sessions"
    __table_args__ = (Index("ix_agent_sessions_project_updated", "project_id", "updated_at"),)

    id: Mapped[str] = mapped_column(String, primary_key=True)
    org_id: Mapped[str] = mapped_column(String, default="local-org", nullable=False)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    session_type: Mapped[str] = mapped_column(String, default="main_autonomous", nullable=False)
    status: Mapped[str] = mapped_column(String, default="starting", nullable=False)
    autonomy_mode: Mapped[str] = mapped_column(String, default="full_auto", nullable=False)
    runner_kind: Mapped[str] = mapped_column(String, default="codex_cli", nullable=False)
    goal_text: Mapped[str] = mapped_column(Text, nullable=False)
    workspace_path: Mapped[str | None] = mapped_column(Text)
    codex_thread_id: Mapped[str | None] = mapped_column(String)
    pid: Mapped[int | None] = mapped_column(Integer)
    turn_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str | None] = mapped_column(String, default="local-user")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AgentSupervisorLease(Base):
    __tablename__ = "agent_supervisor_leases"

    session_id: Mapped[str] = mapped_column(String, ForeignKey("agent_sessions.id"), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String, nullable=False)
    acquired_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    heartbeat_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AgentTranscriptSequence(Base):
    __tablename__ = "agent_transcript_sequences"

    session_id: Mapped[str] = mapped_column(String, ForeignKey("agent_sessions.id"), primary_key=True)
    next_index: Mapped[int] = mapped_column(Integer, nullable=False)


class AgentTranscriptEvent(Base):
    __tablename__ = "agent_transcript_events"
    __table_args__ = (
        Index("ix_agent_transcript_events_session_index", "session_id", "event_index"),
        Index("ix_agent_transcript_events_project_created", "project_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False)
    session_id: Mapped[str] = mapped_column(String, ForeignKey("agent_sessions.id"), nullable=False)
    event_index: Mapped[int] = mapped_column(Integer, nullable=False)
    source: Mapped[str] = mapped_column(String, nullable=False)
    event_type: Mapped[str] = mapped_column(String, nullable=False)
    role: Mapped[str | None] = mapped_column(String)
    title: Mapped[str | None] = mapped_column(Text)
    content: Mapped[str | None] = mapped_column(Text)
    payload_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    artifact_id: Mapped[str | None] = mapped_column(String, ForeignKey("artifacts.id"))
    job_id: Mapped[str | None] = mapped_column(String, ForeignKey("jobs.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        Index("ix_jobs_project_status_updated", "project_id", "status", "updated_at"),
        Index("ix_jobs_project_created", "project_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str | None] = mapped_column(String, ForeignKey("projects.id"))
    job_type: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, default="queued", nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    input_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    output_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    context_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    policy_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    dependency_job_ids_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text)
    approval_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_by: Mapped[str | None] = mapped_column(String)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_by: Mapped[str | None] = mapped_column(String)
    run_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    locked_by: Mapped[str | None] = mapped_column(String)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[str | None] = mapped_column(String, default="local-user")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
