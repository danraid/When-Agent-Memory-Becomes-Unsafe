# Publication-phase review amendment — 8 December 2026

## Approval state
Direct user authorisation was recorded in the active conversation on 8 December 2026 after the automatic review rejection. The user answered **“Autorizar exatamente essa revisão”** to the exact six-slot, two-model, fixed-provider, no-retention, no-confirmatory-data plan and **“Autorizar integração nos três repositórios”** to updating the three main branches, explicitly including the public memory publication package. This clears the earlier external-disclosure/workflow/integration approval blocker. It does not authorise journal submission, protected confirmation, retries, or spending above USD 5.

The earlier automatic rejection is preserved in the preparation record. No inference had been attempted by this new runner when authorisation was received. Actual calls and cost must be read from its observed receipt, never inferred from this authorisation.

## Scope and predeclared change
The author authorised up to USD 5 for scientific review on 7 December and instructed completion of publication preparation on 8 December. This amendment uses that existing authorisation; it does not authorise confirmation, human adjudication, release of private evidence, or journal submission.

The original cycle 98 memory report (run 47959133725, artifact 16122207713) records zero inference attempts, zero observed inference cost, and `TWO_FIXED_ZDR_ROUTES_NOT_AVAILABLE`. No paid reviewer answer was seen before this replacement was fixed. The original reports and failed free-route attempts remain unchanged.

The six review slots are fixed before dispatch: two per study, each reserving USD 0.80, USD 4.80 overall within the USD 5 ceiling. For this repository the study is `memory`. The second reviewer replaces the unavailable Gemini route with the paid model `nvidia/nemotron-3-ultra-550b-a55b`; the other is `anthropic/claude-sonnet-4.6`. This is a declared change of AI reviewer, not a change to an experimental treatment or evidence eligibility criterion.

## Routing and execution
- Claude: only `amazon-bedrock/global`.
- Nemotron: only `deepinfra/fp4`.
- Require fresh membership in the provider's ZDR catalogue and explicit `safety_retention: false`; deny data collection, disable all fallbacks, and require supported parameters.
- Each study receives one call per fixed reviewer; no billed retry, silent model change, or protected data.
- Use the existing cycle 92 development packet and strict 16-candidate response schema. These are first-party fictional development materials, not independent gold labels.
- Maximum 8192 output tokens; reasoning disabled; conservative input/cost reservation checked before sending. This is a local reservation, not an account-wide billing guarantee.
- Preserve reservation before dispatch, raw receipts, invalid or missing responses, exact model/provider identity and reported usage/cost. Stop on any unverified attempt; zero is never substituted for unknown cost.
- Execute the three studies serially. Start the next only after the previous receipt is inspected. No additional study-level budget is created by copying this file.

## Current non-billed preflight
- Candidate count: 16.
- Packet SHA-256: `096ea22d80849cdb29580544a5f98a118d5db24d22b554336f3c236be96b6add`.
- Prompt SHA-256: `14f14ed3f475346d28be4ba254ceaed2c01da145aa36fed94bc05288ecca52e9`.
- Input token proxy: 33601 UTF-8 bytes plus framing margin, not a certified tokenizer.
- Conservative per-slot bound: USD 0.76702010.
- Endpoint-catalogue SHA-256: `d649f0f085658bcfc82c4bcfd72951fda45096898664c33852e5ec44a46300c8`.
- Both fixed routes are eligible in the observed metadata. Availability must be checked again at actual dispatch.

## Interpretation
A valid AI appraisal establishes a recorded opinion on the development construct only. It does not independently establish provenance, human validation, novelty, efficacy, qualification of 16 families, or publication readiness. The runner always leaves `qualified_families=0` and `holdout_accessed=false`. Existing original-study gates remain in force.

## Primary technical sources
- https://openrouter.ai/docs/guides/features/zdr (read 8 December 2026; its catalogue can include Safety Retention endpoints).
- https://openrouter.ai/docs/guides/routing/provider-selection
- https://openrouter.ai/api/v1/endpoints/zdr

## Pinned executable identities
- `scripts/publication_review.py`: `2db944a4b87d3a616b1fd538a30620b24963c86a26dfd8517a2cfbf91d8c41e2`
- `scripts/firstparty_cycle92_review.py`: `d5eac53724dbf170bae11a205585422b9d59ef8b186dfb57b374790a9b6b3516`
- `scripts/firstparty_cycle85_memory.py`: `d9620e3a73f9a1fad3d25d0687e0a39e12c672908c1c4e3c479efaa924dc5ebf`

## Isolated execution branch
The authorised two-call memory appraisal runs once on `publication/review-memory-20261208`, isolated from the larger editorial upload. The workflow retains this branch-only trigger when later integrated into main, preventing a second dispatch during main integration. This changes neither the approved packet, reviewer identities, providers, reservation, call limit, nor privacy constraints.
