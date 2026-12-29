from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from tabular_harness.api.routes import leaderboard_evaluation_grade, list_runs
from tabular_harness.core.json import dumps_json, loads_json
from tabular_harness.models.entities import (
    AgentSession,
    Artifact,
    Base,
    DatasetSnapshot,
    EvaluationSpec,
    ExperimentRun,
    LineageEdge,
    Project,
    SplitManifest,
)
from tabular_harness.services.agent_session_results import RunSpec, register_experiment_run_specs
from tabular_harness.services.approach import store_text_artifact
from tabular_harness.services.artifacts import LocalArtifactStore, artifact_primary_path
from tabular_harness.services.baseline import average_precision
from tabular_harness.services.experiment_evidence import register_experiment_evidence


def test_experiment_evidence_replays_oof_against_frozen_labels(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    store = LocalArtifactStore(tmp_path / "artifacts")
    with sessionmaker(engine)() as db:
        project, run, oof_artifact = create_run_fixture(db, store=store, project_id="p_evidence")
        artifact = register_experiment_evidence(
            db,
            store=store,
            project=project,
            run=run,
            payload=evidence_payload(run=run, oof_artifact=oof_artifact),
        )
        db.commit()

        saved = loads_json(artifact_primary_path(artifact).read_text(encoding="utf-8"), {})
        assert saved["schema_version"] == "experiment_evidence.v1"
        assert saved["verification"]["predictions"]["coverage_status"] == "complete"
        assert saved["verification"]["predictions"]["labels_read_from_frozen_dataset"] is True
        assert saved["verification"]["metric_replay"]["status"] == "passed"
        assert saved["verification"]["metric_replay"]["replayed_aggregate_value"] == pytest.approx(1.0)
        assert len(saved["verification"]["metric_replay"]["fold_values"]) == 2
        assert saved["verification"]["predictions"]["training_isolation"] == "not_attested"
        assert leaderboard_evaluation_grade(db, run) == "formal"
        run.metrics_json = dumps_json({"primary_metric_name": "roc_auc", "primary_metric_value": 0.7})
        assert leaderboard_evaluation_grade(db, run) == "provisional"
        edges = list(
            db.scalars(
                select(LineageEdge).where(
                    LineageEdge.project_id == project.id,
                    LineageEdge.to_asset_id == artifact.id,
                )
            ).all()
        )
        assert {edge.relation_type for edge in edges} == {
            "documents_experiment_evidence",
            "supports_experiment_evidence",
        }
        run_payload = list_runs(project.id, db)[0]
        assert run_payload["experiment_evidence"] == {
            "status": "verified",
            "artifact_id": artifact.id,
            "parent_run_id": None,
            "metric_replay_status": "passed",
            "prediction_coverage_status": "complete",
            "prediction_coverage_scope": "full_labeled_dataset",
            "hypothesis_verdict": "supported",
            "decision_action": "retain_and_refine",
        }


def test_experiment_evidence_rejects_incomplete_oof_coverage(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    store = LocalArtifactStore(tmp_path / "artifacts")
    with sessionmaker(engine)() as db:
        project, run, _ = create_run_fixture(db, store=store, project_id="p_incomplete")
        incomplete = store_text_artifact(
            db,
            store,
            project_id=project.id,
            asset_type="oof_predictions",
            name="incomplete_oof",
            filename="oof.csv",
            text="row_index,fold,score\n0,0,0.1\n1,0,0.9\n",
            metadata={"schema_version": "oof_predictions.v1"},
        )
        db.commit()

        with pytest.raises(ValueError, match="coverage is incomplete"):
            register_experiment_evidence(
                db,
                store=store,
                project=project,
                run=run,
                payload=evidence_payload(run=run, oof_artifact=incomplete),
            )


def test_experiment_registration_links_verified_evidence_to_run(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    store = LocalArtifactStore(tmp_path / "artifacts")
    with sessionmaker(engine)() as db:
        project, fixture_run, oof_artifact = create_run_fixture(db, store=store, project_id="p_registration")
        db.delete(fixture_run)
        session = AgentSession(
            id="ags_registration",
            project_id=project.id,
            goal_text="Register a verified candidate.",
            workspace_path=str(tmp_path / "workspace"),
        )
        db.add(session)
        db.flush()
        payload = evidence_payload(run=fixture_run, oof_artifact=oof_artifact)
        runs = register_experiment_run_specs(
            db,
            store=store,
            project=project,
            session=session,
            specs=[
                RunSpec(
                    source_key="verified-candidate",
                    model_id="verified_candidate",
                    summary="Candidate registered with replayed OOF evidence.",
                    metrics={
                        "roc_auc": 1.0,
                        "primary_metric_name": "roc_auc",
                        "primary_metric_value": 1.0,
                    },
                    params={"features_used": ["behavioral_aggregate"]},
                    primary_metric_name="roc_auc",
                    primary_metric_value=1.0,
                    dataset_snapshot_id=fixture_run.dataset_snapshot_id,
                    evaluation_spec_id=fixture_run.evaluation_spec_id,
                    split_manifest_id=fixture_run.split_manifest_id,
                    experiment_evidence=payload,
                )
            ],
            source_artifact=None,
            source_request_id="request-verified-candidate",
        )
        db.commit()

        assert len(runs) == 1
        params = loads_json(runs[0].params_json, {})
        assert params["experiment_evidence_status"] == "verified"
        evidence_artifact = db.get(Artifact, params["experiment_evidence_artifact_id"])
        assert evidence_artifact is not None
        assert evidence_artifact.asset_type == "experiment_evidence"


def test_experiment_evidence_keeps_custom_metric_as_registered_unreplayed(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    store = LocalArtifactStore(tmp_path / "artifacts")
    with sessionmaker(engine)() as db:
        project, run, oof_artifact = create_run_fixture(db, store=store, project_id="p_custom_metric")
        run.metrics_json = dumps_json(
            {
                "business_utility": 0.8,
                "primary_metric_name": "business_utility",
                "primary_metric_value": 0.8,
            }
        )
        payload = evidence_payload(run=run, oof_artifact=oof_artifact)
        payload["evaluation"]["primary_metric"] = "business_utility"  # type: ignore[index]
        payload["evaluation"]["aggregate_value"] = 0.8  # type: ignore[index]
        payload["evaluation"]["fold_values"] = [0.7, 0.9]  # type: ignore[index]
        artifact = register_experiment_evidence(
            db,
            store=store,
            project=project,
            run=run,
            payload=payload,
        )

        saved = loads_json(artifact_primary_path(artifact).read_text(encoding="utf-8"), {})
        assert saved["verification"]["predictions"]["coverage_status"] == "complete"
        assert saved["verification"]["metric_replay"]["status"] == "unsupported"


def test_experiment_evidence_replays_declared_validation_scope(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    store = LocalArtifactStore(tmp_path / "artifacts")
    with sessionmaker(engine)() as db:
        project, run, _ = create_run_fixture(db, store=store, project_id="p_validation_scope")
        validation_predictions = store_text_artifact(
            db,
            store,
            project_id=project.id,
            asset_type="validation_predictions",
            name="validation_predictions",
            filename="validation.csv",
            text="row_index,fold,score\n1,valid,0.9\n2,valid,0.2\n",
            metadata={"schema_version": "validation_predictions.v1"},
        )
        validation_split = store_text_artifact(
            db,
            store,
            project_id=project.id,
            asset_type="split_manifest",
            name="validation_scope_split",
            filename="split.csv",
            text="row_index,split\n0,train\n1,valid\n2,valid\n3,train\n",
            metadata={"schema_version": "split_manifest.v1"},
        )
        split = db.get(SplitManifest, run.split_manifest_id)
        assert split is not None
        split.artifact_id = validation_split.id
        payload = evidence_payload(run=run, oof_artifact=validation_predictions)
        payload["evaluation"]["coverage_scope"] = "split_manifest_validation"  # type: ignore[index]
        payload["evaluation"]["fold_values"] = [{"fold": "valid", "value": 1.0}]  # type: ignore[index]
        payload["artifacts"] = {"validation_predictions": validation_predictions.id}
        artifact = register_experiment_evidence(
            db,
            store=store,
            project=project,
            run=run,
            payload=payload,
        )

        saved = loads_json(artifact_primary_path(artifact).read_text(encoding="utf-8"), {})
        assert saved["verification"]["predictions"]["coverage_scope"] == "split_manifest_validation"
        assert saved["verification"]["predictions"]["expected_row_count"] == 2
        assert saved["verification"]["metric_replay"]["replayed_aggregate_value"] == pytest.approx(1.0)


def create_run_fixture(
    db: Session,
    *,
    store: LocalArtifactStore,
    project_id: str,
) -> tuple[Project, ExperimentRun, Artifact]:
    project = Project(id=project_id, name="Evidence Test", target_column="target")
    db.add(project)
    db.flush()
    dataset_artifact = store_text_artifact(
        db,
        store,
        project_id=project.id,
        asset_type="dataset_snapshot",
        name="training_data",
        filename="train.csv",
        text="feature,target\n10,0\n20,1\n30,0\n40,1\n",
        metadata={"project_id": project.id},
    )
    split_artifact = store_text_artifact(
        db,
        store,
        project_id=project.id,
        asset_type="split_manifest",
        name="evaluation_split",
        filename="split.csv",
        text="row_index,fold\n0,0\n1,0\n2,1\n3,1\n",
        metadata={"project_id": project.id},
    )
    dataset = DatasetSnapshot(
        id=f"ds_{project_id}",
        project_id=project.id,
        artifact_id=dataset_artifact.id,
        source_type="upload",
        row_count=4,
        column_count=2,
        schema_hash="schema",
    )
    evaluation = EvaluationSpec(
        id=f"eval_{project_id}",
        project_id=project.id,
        dataset_snapshot_id=dataset.id,
        name="Two-fold OOF",
        split_type="stratified_kfold",
        primary_metric="roc_auc",
        rationale_md="Replay OOF predictions against frozen labels.",
        risk_level="low",
        status="approved",
    )
    split = SplitManifest(
        id=f"split_{project_id}",
        project_id=project.id,
        evaluation_spec_id=evaluation.id,
        artifact_id=split_artifact.id,
        train_count=2,
        valid_count=2,
    )
    run = ExperimentRun(
        id=f"run_{project_id}",
        project_id=project.id,
        dataset_snapshot_id=dataset.id,
        evaluation_spec_id=evaluation.id,
        split_manifest_id=split.id,
        runner_type="codex_main_session",
        status="succeeded",
        params_json=dumps_json({"model_id": "candidate"}),
        metrics_json=dumps_json(
            {"roc_auc": 1.0, "primary_metric_name": "roc_auc", "primary_metric_value": 1.0}
        ),
        summary_md="A candidate with complete two-fold OOF predictions.",
    )
    db.add_all([dataset, evaluation, split, run])
    oof_artifact = store_text_artifact(
        db,
        store,
        project_id=project.id,
        asset_type="oof_predictions",
        name="candidate_oof",
        filename="oof.csv",
        text="row_index,fold,score\n0,0,0.1\n1,0,0.9\n2,1,0.2\n3,1,0.8\n",
        metadata={"schema_version": "oof_predictions.v1"},
    )
    db.flush()
    return project, run, oof_artifact


def evidence_payload(*, run: ExperimentRun, oof_artifact: Artifact) -> dict[str, object]:
    return {
        "schema_version": "experiment_evidence.v1",
        "hypothesis": {
            "statement": "The candidate ranks positive examples above negative examples.",
            "expected_observation": "OOF ROC-AUC improves consistently across folds.",
        },
        "change_set": {"feature_families_added": ["behavioral_aggregate"]},
        "evaluation": {
            "split_manifest_id": run.split_manifest_id,
            "primary_metric": "roc_auc",
            "aggregate_value": 1.0,
            "fold_values": [1.0, 1.0],
            "coverage_scope": "full_labeled_dataset",
        },
        "artifacts": {"oof_predictions": oof_artifact.id},
        "learning": {"verdict": "supported", "remaining_uncertainty": "Small synthetic fixture."},
        "decision": {"action": "retain_and_refine"},
    }


@pytest.mark.parametrize(
    "manifest",
    [
        "{}",
        "row_index,fold\n0,1\n1,1\n2,0\n3,0\n",
        "row_index,fold\n0,0\n1,0\n2,1\n2,1\n",
        "row_index,fold\n0,0\n1,0\n2,1\n",
        "row_index,fold\n0.1,0\n1,0\n2,1\n3,1\n",
        "row_index,split,fold\n0,train,0\n1,train,0\n2,valid,1\n3,valid,1\n",
    ],
)
def test_full_replay_requires_exact_frozen_folds(tmp_path: Path, manifest: str) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    store = LocalArtifactStore(tmp_path / "artifacts")
    with sessionmaker(engine)() as db:
        project, run, oof = create_run_fixture(db, store=store, project_id="mismatch")
        split = db.get(SplitManifest, run.split_manifest_id)
        assert split is not None
        split.artifact_id = store_text_artifact(
            db, store, project_id=project.id, asset_type="split_manifest", name="mismatch",
            filename="bad.csv", text=manifest, metadata={},
        ).id
        with pytest.raises(ValueError, match="SplitManifest"):
            register_experiment_evidence(
                db, store=store, project=project, run=run,
                payload=evidence_payload(run=run, oof_artifact=oof),
            )


def test_replay_rejects_modified_prediction_bytes(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    store = LocalArtifactStore(tmp_path / "artifacts")
    with sessionmaker(engine)() as db:
        project, run, oof = create_run_fixture(db, store=store, project_id="tamper")
        path = artifact_primary_path(oof)
        path.write_bytes(path.read_bytes().replace(b"0.9", b"0.8"))
        with pytest.raises(ValueError, match="content hash"):
            register_experiment_evidence(
                db, store=store, project=project, run=run,
                payload=evidence_payload(run=run, oof_artifact=oof),
            )


def test_average_precision_treats_ties_as_one_threshold() -> None:
    for y in ([1, 0, 1, 0], [0, 1, 0, 1]):
        assert average_precision(y, [0.8, 0.8, 0.2, 0.2]) == pytest.approx(0.5)
        assert average_precision(y, [0.2] * 4) == pytest.approx(0.5)
    assert average_precision([1, 0, 1], [1.0, 0.2, 0.2]) == pytest.approx(5 / 6)


def test_repair_replays_evidence_without_creating_another_run(tmp_path: Path) -> None:
    from tabular_harness.services.agent_session_results import (
        experiment_acks_dir,
        experiment_requests_dir,
        process_experiment_result_requests,
    )

    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    store = LocalArtifactStore(tmp_path / "artifacts")
    with sessionmaker(engine)() as db:
        project, run, oof = create_run_fixture(db, store=store, project_id="p_repair")
        workspace = tmp_path / "workspace"
        session = AgentSession(
            id="ags_repair", project_id=project.id, goal_text="Repair.", workspace_path=str(workspace),
        )
        db.add(session)
        run.params_json = dumps_json({
            "agent_session_id": session.id, "experiment_evidence_status": "invalid",
            "experiment_evidence_error": "Invalid change_set", "model_id": "candidate",
        })
        original = run.metrics_json
        evidence = evidence_payload(run=run, oof_artifact=oof)
        evidence["decision"] = {"action": "defer", "next_question": "Does timing explain the effect?"}
        experiment_requests_dir(workspace).mkdir(parents=True)

        def submit(key: str, payload: dict[str, object]) -> str:
            request = {
                "schema_version": "tablex_experiment_result_request.v1",
                "operation": "attach_evidence", "request_id": key,
                "payload": {"run_id": run.id, "experiment_evidence": payload},
            }
            (experiment_requests_dir(workspace) / f"{key}.json").write_text(dumps_json(request))
            assert process_experiment_result_requests(
                db, store=store, project=project, session=session, workspace=workspace,
            ) == []
            db.commit()
            ack = loads_json((experiment_acks_dir(workspace) / f"{key}.ack.json").read_text(), {})
            return str(ack["status"])

        assert submit("bad", {**evidence, "change_set": []}) == "failed"
        assert submit("retry", evidence) == "succeeded"
        params = loads_json(run.params_json, {})
        assert params["experiment_evidence_status"] == "verified"
        assert "experiment_evidence_error" not in params
        assert run.metrics_json == original
        assert submit("overwrite", evidence) == "failed"
        assert db.scalars(select(ExperimentRun)).all() == [run]
        history = loads_json((workspace / ".tablex/research_history.json").read_text(), {})
        assert len(history["experiments"]) == 1
        assert history["experiments"][0]["decision"] == evidence["decision"]
        assert history["experiments"][0]["value"] == 1.0
        assert history["experiments"][0]["folds"] == {"0": 1.0, "1": 1.0}


def test_history_excludes_unknown_and_incomparable_scores(tmp_path: Path) -> None:
    from tabular_harness.services.research_history import comparison, research_history

    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    store = LocalArtifactStore(tmp_path / "artifacts")
    with sessionmaker(engine)() as db:
        project, run, oof = create_run_fixture(db, store=store, project_id="p_history")
        artifact = register_experiment_evidence(
            db, store=store, project=project, run=run, payload=evidence_payload(run=run, oof_artifact=oof),
        )
        db.commit()
        assert not research_history(db, "p_unrelated")["experiments"]
        item = research_history(db, project.id)["experiments"][0]
        assert item["prediction_artifact_id"] == oof.id
        assert item["prediction_digest"]
        copy = comparison(item, {**item, "prediction_artifact_id": "another-file"})
        assert copy and copy["identical_predictions"] and not copy["same_predictions_artifact"]
        result = comparison(item, {**item, "value": 0.75, "folds": {"0": 1.0, "1": 0.5}})
        assert result and result["fold_deltas"] == {"0": 0, "1": 0.5}
        assert result["metric_delta"] == 0.25
        for key in ("split_manifest_id", "coverage_scope", "metric", "evaluation_spec_id", "replay_status"):
            assert comparison(item, {**item, key: "other"}) is None
        artifact_primary_path(artifact).write_text("{}")
        history = research_history(db, project.id)
        assert history["unavailable_artifact_ids"] == [artifact.id]
        assert history["experiments"] == []
