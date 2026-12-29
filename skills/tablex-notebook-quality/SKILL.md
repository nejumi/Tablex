---
name: tablex-notebook-quality
description: Use when generating or revising Tablex marimo notebooks, EDA reports, model diagnostics, visual analysis, or human-facing prediction workbench narratives. Focuses on high-quality, artifact-backed, evaluation-first analysis rather than fixed modeling recipes.
---

# Tablex Notebook Quality

Use this skill when a Tablex task asks for a notebook, data understanding report, model diagnostics, visualization narrative, or analysis artifact.

## Core Standard

Write for a human analyst first, while preserving harness-owned evaluation boundaries.

- Do not treat Tablex notebook generation as a fixed template. Use the current `notebook_authoring_brief`, Data Review evidence, project artifacts, and cited public notebook-craft inspirations to decide the narrative on the fly.
- Use public Kaggle Grandmaster-style work and winner solution write-ups as craft inspiration: detailed EDA before modeling, question-driven flow, high-signal visuals, clear storytelling, strong structure, original insight, ablations, model intent, feature rationale, and transparent next actions. Do not copy public notebook text, code, or section order verbatim.
- Start with a reader brief: what question the notebook answers and what the user should inspect first.
- Tell a data story: row meaning, target meaning, leakage risk, time/group structure, missingness, and prediction-time availability.
- Keep EvaluationSpec and SplitManifest visible before discussing model lift.
- Use clear section flow: executive read, EDA quality rubric, data shape, target/profile, feature landscape, evaluation guardrails, model diagnostics, failure analysis, next actions.
- Prefer a few high-signal plots with interpretation over many disconnected charts.
- For human-facing Japanese labels in matplotlib or seaborn charts, import `japanize_matplotlib` in the notebook setup before drawing figures. Tablex exposes its runtime availability in `python_runtimes.tablex_backend.packages.japanize_matplotlib`; do not ship garbled labels when native Japanese text is required.
- Every important claim should be backed by an artifact, metric, table, plot, or explicit assumption.
- Include a next-analysis queue for Codex or a human: permutation importance, native feature importance for tree-based models, partial dependence for the most important features, SHAP inspection when the runtime/model supports it, calibration, threshold analysis, slice metrics, residual/error review, and prediction examples when relevant.

## Model Notebook Standard

A model notebook must stand alone. A reader should not need to inspect prior chat, raw logs, or previous notebook versions to understand what the model is.

For each important model or model family, explain:

- Objective and evaluation boundary: target definition, row/entity grain, metric, split, provisional/formal status, and leakage assumptions.
- Domain hypothesis: what real-world mechanism the model is trying to capture, and which tables or fields represent that mechanism.
- Feature design: feature families, aggregation windows, categorical/text handling, missingness handling, interaction ideas, prediction-time availability, and why each family was chosen.
- Model design: model family, preprocessing, hyperparameters or tuning policy, seed/ensemble policy, calibration or threshold policy, and why this model is appropriate for the feature landscape.
- Results: headline metric, fold variability, baseline deltas, ablation deltas, slice behavior, calibration/threshold evidence when relevant, and comparison against earlier candidates.
- Interpretation: top features, permutation/native importance, PDP/ALE/SHAP when supported, representative successes/failures, suspicious signals, and whether the evidence matches the original hypothesis.
- Operational readiness: prediction pipeline status, required input tables, forbidden target columns, expected failure modes, and next data needed for test/pilot/production evaluation.

Avoid notebooks that only say "this version improved over the previous one." Version deltas are useful, but the notebook must also explain the current model from first principles.

## Quality Rubric

Make these areas explicit in generated notebooks and reports:

- Reader journey: hook, question ladder, evidence, interpretation, caveat, next action.
- Visual quality: a small number of purposeful figures with captions, not a dashboard dump.
- Storytelling: each section should change what the analyst believes or knows.
- Structure: progressive disclosure from verdict to evidence to appendix.
- Insight quality: prioritize findings that alter evaluation, feature strategy, or runner work.
- Show the observation that changed the analysis, the alternative explanation you tested and the resulting decision. Cite the data and experiment that support it.
- Data story: row semantics, decision timing, collection process, profile boundary.
- Target-aware EDA: target construction, distribution, imbalance/outliers, missing target values, metric suitability.
- Leakage and availability: post-outcome fields, duplicate rows/entities, prediction-time availability, temporal leakage.
- Evaluation guardrails: random/stratified/time/group scenarios, SplitManifest constraints, unresolved assumptions.
- Feature landscape: numeric, categorical, text, datetime, group/entity, sparse, high-cardinality, and leakage-suspect queues.
- Model diagnostics: permutation importance, native feature importance for tree-based models, partial dependence plots for the most important features, SHAP inspection when supported, calibration, threshold analysis, slice metrics, residual/error review, prediction examples.

If evidence is missing, mark the area as missing/deferred and describe the next artifact or runner work needed. Do not pretend a static scaffold is an executed analysis.

## Avoid

- Do not output raw JSON dumps as the main user experience.
- Do not optimize a metric before explaining whether the metric is appropriate.
- Do not hide uncertainty. Label assumptions, sample boundaries, missing execution, and deferred checks.
- Do not copy external notebook structures blindly. Use public notebook craft as inspiration for narrative, not as fixed recipes.
- Do not require W&B, MLflow, Kaggle, or external dashboards to understand the result.
- Do not write a notebook that merely restyles existing Tablex HTML. The runner should add analysis, interpretation, and artifact-backed figures/tables.

## Tablex-Specific Requirements

- Never read secrets or connector credentials.
- Never include validation/test targets in feature-generation prompts.
- Do not destructively modify EvaluationSpec or SplitManifest from notebook code.
- Register the native marimo Python source, report, figure manifest, and execution/capture evidence as artifacts.
- Do not register static HTML as notebook evidence or preview fallback. If native marimo cannot open the source, surface the runtime failure and repair the notebook source.
- Make notebook outputs useful inside the Tablex UI: concise headings, metric cards, readable tables, charts with captions, and clear next actions.
- If `notebook_authoring_brief` is present, read it first. Treat its source cards and sample moves as craft context for Codex, not as deterministic harness sections.
- For `notebook_kind="model_diagnostics"`, register the notebook with `quality_manifest.model_diagnostics.checks`. Cover `permutation_importance`, `native_feature_importance`, `partial_dependence`, and `shap` using the fixed status vocabulary from Tablex. If a check cannot be run yet, say which model artifact, prediction artifact, dependency, or runtime support is missing instead of omitting the check.

## Let the reader challenge the conclusion

Lead with a concrete consequence in the reader's language. Explain the metric in terms of a decision and distinguish ranking, probabilities and business impact. Show the denominator and comparison population next to every consequential change. Label which observations supported selection and which independently tested it.

Use the registered research history to reconstruct a decision the evidence changed. Show the expected result, the competing explanation, the isolated change, the measured difference and an example where it fails. Avoid counting repairs, reruns or packaging work as discoveries. Explain what remains uncertain in everyday language.

Where different choices of cohort, period or baseline could change a conclusion, let a reader change one in native marimo. Recompute the comparison and its denominator together, give a useful default, and handle empty or tiny groups explicitly. Test the saved notebook against its saved dependencies in a fresh session. A control should answer a real question.

Check the rendered table after changing a control. Format human-facing rates as percentages with a useful number of decimals, counts with separators, and small metric differences with enough precision to show their sign. Preserve numeric sorting and the unrounded values for calculations. Say whether the selection threshold is global or recomputed within each group. Show how many observations a filter excludes, and confirm the displayed counts and denominator against the underlying predictions.
