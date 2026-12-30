# Changelog

## Unreleased · 0.5.0 development

- Added three opt-in evaluators for directed analogy, conceptual novelty and open-ended discovery.
- Recheck path permissions around model calls. Keep previous proposals in novelty screening even when a cited observation is exempt.
- Added paired Ollama studies, raw synthetic outputs, scoring sheets and replay tests. See the [research index](docs/Results.md).
- Kept all evaluation defaults unchanged. Mechanism discovery can still reverse an intervention or mistake a word match for a causal connection.

## 0.4.0-alpha · Adaptive 3D propagation and thought refinement

Research prerelease following the Milestone 2 memory-web prototype.

- Added the local service, OpenAPI contract, Python and JavaScript clients, MCP companion and optional stdio gateway.
- Added an offline memory atlas, local Ollama adapter, semantic duplicate screening, execution budgets, feedback and opt-in idle scheduling.
- Added graph diffusion, cross-topic indexing, residual energy, optional parallel transport and adaptive stopping.
- Added experimental relationship validation, calibration and multi-pass question generation.
- Published raw synthetic trials, review labels, reproducible comparisons and regression tests.

Existing hosts retain legacy traversal by default. New evaluator switches are optional. Invalid model responses can still interrupt a run. Use separate test databases and review proposals before acting.

[Announcement](docs/Release-0.4.0.md) · [Next milestone](ROADMAP.md)
