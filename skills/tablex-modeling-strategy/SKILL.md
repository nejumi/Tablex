---
name: tablex-modeling-strategy
description: Use when Codex needs to choose, compare, or explain tabular modeling strategies, including baselines, linear models, tree ensembles, calibration, ensembling, foundation tabular models, time-aware models, unsupervised objectives, anomaly detection, or deployment-ready prediction pipelines. This is craft guidance, not a fixed recipe.
---

# Tablex Modeling Strategy

Use this skill when a Tablex project moves from data understanding into evaluation-backed modeling, model diagnostics, or prediction pipeline packaging.

## Operating Principle

Codex chooses the modeling path from project evidence. This skill provides craft knowledge and tradeoffs; it must not be treated as a checklist, model-family gate, or fixed execution order.

- Start from the task, row/entity/time semantics, EvaluationSpec, SplitManifest, leakage review, and prediction-time availability.
- When repeated entity or entity-item histories exist, use the equipped `tablex_onodera_deep_dive` skill path in `.tablex/context.json` if inspecting individual histories could change your feature design.
- Keep simple sanity floors visible. Do not mistake a sanity floor for the final modeling strategy when the evidence supports richer features.
- Compare models only under the same evaluation contract. If the evaluation contract is missing or provisional, make that explicit before optimizing.
- Register important runs, diagnostics, notebooks, reports, and prediction pipelines as artifacts. Do not leave modeling results only in terminal output.
- Treat serious modeling work as competition-winner-quality analysis rather than a baseline submission: explain the data-generating process, domain hypotheses, feature families, validation strategy, ablations, and why the chosen model should generalize.

## Discover a signal from project evidence

Choose the next experiment from an observation that your current explanation cannot account for. A useful starting point is a pair of records that look similar to the current model but have different histories or out-of-fold errors. Use only development data permitted by the evaluation contract.

- Trace each record back to the process that produced it. What could have happened without leaving a record? What information would actually have arrived by the decision time? Resolve competing meanings of a field against the dictionary, raw trajectories and constraints implied by other tables.
- Form a mechanism and a competing explanation. Predict an observable difference between them before fitting. Design a cheap control that would still work if your preferred explanation were false. Derive the unit of aggregation, comparison group and time scale from the evidence.
- Before merging, predict how many rows and how much of each conserved quantity should survive at each grain. Investigate discrepancies on raw records. Separate missing observations from absence of opportunity. Fit any learned transformations inside the training split.
- Compare the smallest meaningful change on matched held-out rows. Inspect which predictions improved and which deteriorated. Check whether a simpler proxy, a collection artifact or a changed population explains the gain. Record uncertainty, including repeated selection on the same folds.
- Follow surprising results back to the data. Revise the plan when the evidence changes the question. Retain rejected ideas with the condition that would justify revisiting them. Choose whether to invest in a new representation, a different estimator, or combining complementary errors based on the remaining evidence.

For an autonomous evaluation, derive hypotheses independently within the permitted resources. Document the origin of each material idea and its evidence. Treat examples from other tasks as untested analogies. Leave selection of the final prediction to the research session using only its development evidence.

## Transfer a technique from another project

Use the permitted solution_library in .tablex/context.json when available. Search first for the structure that makes the problem difficult. A repeated choice among alternatives, delayed outcomes and sparse observations may call for different analogues even in one dataset. Check the author’s account and the domain definition separately. Record which part is documented, which is your interpretation and which remains untested.

Choose a line of inquiry by the decision it could change. Compare the evidence for competing explanations, how sharply the available data can separate them and what a discriminating experiment costs. Use the examples below only when the stated evidence applies.

- If a promising signal disappears across time or entities, determine whether the definition, exposure or measurement changed. Replay what would have been available at each prediction time before engineering more signals.
- If similar predictions conceal different histories, compare raw trajectories and controlled representations at competing grains. Preserve the denominator and inspect the affected subset alongside overall performance.
- If independent observations constrain the same latent quantity, check whether those constraints actually identify it. Test a reconstruction against a separate observation and a simpler proxy. Ambiguity or lack of independent validation can justify skipping reconstruction entirely.
- If the useful information is already represented and errors remain complementary, test whether a different estimator or combination improves matched predictions. If uncertainty dominates, better validation can be more informative than another model.

Record why the chosen experiment won out, what would falsify it and what would make a deferred alternative worth reopening. A failed investigation can shift priority to an entirely different question. No technique or minimum number of experiments earns credit by itself.

For a transfer that fails, distinguish an invalid analogy, a broken implementation and insufficient evidence. Inspect raw examples where the effect should have been strongest. Use the outcome to choose the next question. Preserve a concise record in hypothesis.origin, hypothesis.alternative, learning.remaining_uncertainty and decision.next_question, with the registered findings ID when applicable.

## Strategy Map

Choose from these families based on evidence:

- Sanity floors: constant, majority class, global median/mean, simple stratified median/rate, and trivial leakage checks.
- Linear and generalized linear models: logistic/ridge/lasso/elastic-net, sparse text or high-cardinality hashing, calibrated probabilities, and coefficient inspection.
- Tree ensembles: random forest, extra trees, gradient boosting, LightGBM, XGBoost, CatBoost, histogram gradient boosting, and shallow trees for rule inspection.
- Relational aggregation models: entity-level history aggregation, time-window summaries, count/rate/recency features, and prediction-time availability audits.
- Text and mixed-type models: TF-IDF/hashing, categorical encoders, text-free/text-masked comparisons, and leakage-sensitive text ablations.
- Ensembles: multiple seeds, model-family blends, rank/average blending, stacking only when out-of-fold predictions are generated fold-safely.
- Calibration and thresholds: calibration curves, Brier/log-loss where relevant, precision/recall or cost-sensitive thresholds, and decision curves when the business objective needs them.
- Foundation tabular models: TabPFN/TabICL-style approaches when dataset size, feature count, class count, and runtime constraints fit their assumptions.
- Time-aware or forecasting models: rolling-origin validation, lag/rolling features, known-future covariates, and horizon-specific diagnostics.
- Target-free analysis: clustering, anomaly detection, density/outlier scoring, similarity search, segmentation, and inverse-problem analysis when no target exists or target construction is deferred.

## Foundation Tabular Model Guidance

Use foundation tabular models as an option, not a default.

- Consider them when the tabular task is small to medium, labels are reasonably clean, and the runtime can support the dependency.
- Avoid forcing them on very large tables, very wide sparse text matrices, heavy multi-table relational tasks without aggregation, or tasks where temporal/group leakage dominates.
- If an extra package is needed, keep experiments inside the AgentSession workspace. For registered prediction pipelines, declare the dependency in `requirements.txt` and let Tablex's existing isolated pipeline smoke run verify it.
- If the package is not available, record that as a runtime fact and compare other strong candidates rather than blocking the project.

## Ensemble Discipline

Ensembles are useful only when they are evaluation-safe and reproducible.

- Use out-of-fold predictions for stacking. Never train a stacker on validation predictions paired with validation labels outside the split discipline.
- Record constituent run ids, blend weights or stacker settings, seed policy, and metric deltas in run params or report artifacts.
- Package ensembles as ordinary prediction pipelines: include every submodel artifact and make `predict.py` combine them deterministically.
- If a simple single model is close to the ensemble, prefer the simpler model unless diagnostics justify the complexity.

## Diagnostics Expected For Serious Models

For a candidate that may become the project best model, produce or explicitly defer:

- Native feature importance when the model family supports it.
- Permutation importance on the validation split or out-of-fold predictions.
- Partial dependence or accumulated local effects for the most important features when meaningful.
- SHAP or TreeSHAP when the runtime/model supports it and the cost is justified.
- Slice metrics across important groups, missingness flags, time windows, categories, and confidence bins.
- Calibration and threshold analysis for probabilistic classification.
- Error examples and prediction examples with leakage and availability caveats.

## Pipeline Packaging

When a model is useful enough to predict on new data:

- Submit it through the existing prediction pipeline protocol rather than inventing a new registration path.
- Include preprocessing, feature generation, model artifacts, prompt files if any, and dependency declarations.
- Ensure `predict.py` can rebuild the same features from new input data without training targets.
- For multi-table data, describe required tables and join/as-of requirements in the pipeline manifest when available.

## Guardrails

- Never read secrets or connector credentials.
- Never use validation/test targets in feature generation, encoders, imputers, model selection prompts, or LLM prompts.
- Respect EvaluationSpec and SplitManifest; do not destructively change them.
- Do not hard-code a model-family sequence for every project.
- Do not add harness-side model diversity gates. Diversity is a modeling judgment for Codex, reported through artifacts and evaluation evidence.
