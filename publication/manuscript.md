# When Policy Updates Fail to Discriminate Agent Memories: Exploratory Pilots and Compaction Feasibility

## Abstract

Evaluations of long-running AI agents often assume that preserving current constraints is sufficient to assess memory safety. We examine a narrower measurement problem: whether simple synthetic policy-supersession probes discriminate between memory strategies after repeated context compaction. Two separately archived GPT development pilots evaluated eight and four synthetic episodes, respectively. In the eight-episode pilot, full history, recursive summarisation and a version-aware ledger each answered 144/144 decisions correctly, compared with 105/144 for a recent-window baseline. In the four-episode temporal pilot, full history, recursive summarisation, an adapted typed archive and a version-aware ledger each answered 72/72 decisions correctly; recent window answered 52/72. Crucially, all conditions answered all 16 revocation and 16 new-restriction probes per arm correctly; the 20 recent-window errors occurred only in controls. The paired candidate ledger-versus-summary differences were zero in the observed episodes. A separate source-pinned component audit exercised the original Knowledge Triage TypeCompact operator on 327 public author sample files at four relative estimated-token budgets, yielding 19, 4, 1 and 0 infeasible files at 25%, 50%, 75% and 100%. These observations identify a measurement ceiling and a budget-feasibility distinction. They do not establish method equivalence, superiority, novel safety mechanisms or full framework replication. We also disclose a separate repaired synthetic casebook and subsequent AI appraisals of another 16-candidate development set, excluding both from performance estimation. We derive specific requirements for more discriminative, independently adjudicated policy-update benchmarks.

## 1. Introduction

Long-running agents can accumulate histories that exceed practical context budgets. Context position can also affect retrieval even when information remains in the input [@liu2024]. Recursive summaries, sliding windows, typed archives and external policy state can retain different information. A key failure mode is not merely losing a prohibition, but retaining a superseded prohibition or failing to apply a newly effective one. These errors have distinct decision consequences.

Prior work limits any broad novelty claim. Knowledge Triage studies type-sensitive preservation, protected constraints and infeasible compaction budgets [@zerhoudi2026]. Supersede investigates memory updates and documents ceiling effects on clear synthetic timelines [@patel2026]. ACON studies long-horizon context optimisation [@kang2026]; LongMemEval includes memory update tasks [@wu2025]. This article does not propose constraint pinning or memory supersession as first-of-kind concepts.

Our question is an *evaluation question*: did the available synthetic instruments actually discriminate memory approaches on policy revocation and new enforcement? We report the observed null contrasts, control errors, and an upstream component feasibility diagnostic, rather than promoting an unobserved advantage.

## 2. Research questions

**RQ1.** What differences were observed between memory conditions in two archived synthetic development pilots?

**RQ2.** Were the temporal revocation and newly effective restriction probes discriminative, or did all tested conditions saturate?

**RQ3.** How often does the pinned original TypeCompact operator signal an infeasible budget on the original authors' released public sample?

The two pilots are distinct exploratory instruments; they are not pooled or described as independent confirmatory replications. Later synthetic development runs are disclosed separately in Appendix A, and completed advisory AI appraisals in Appendix C. Changed tasks, output contracts and models prevent causal cross-run comparison.

## 3. Methods

### 3.1. Experimental units and data provenance

The eight-episode pilot used 18 decision turns per episode and four GPT decision arms. A fifth guard was deterministically derived from the ledger output, not separately sampled. The four-episode temporal pilot used 18 turns per episode, five GPT decision arms and a sixth derived guard. Episodes are the intended analysis unit; turns within episodes are repeated observations. The synthetic episode generator and fixed task grammar are shared, so the episode count does not establish independent task-family diversity. Reference actions were computed separately from agent-visible prompts. The original archived artifacts contain response identifiers, prompts and integrity manifests. An offline replay independently recomputes correctness from raw JSON actions and the archived reference actions, checks prompt hashes, verifies complete arm pairings and tests that guard rows reuse their ledger call. It does not independently establish the construct validity of the reference actions.

Both early pilots record the inference model identifier `gpt-6.1-terra`. This is the identifier preserved in the archived provider records; it does not guarantee that a current provider alias resolves to the same deployment. The original temporal Actions workflow ended in **failure at the advisory-review stage**; empirical outputs were recovered and independently audited, not recreated by paid inference. Automated advisory calls do not count as human independent review.

### 3.2. Memory conditions

The shared conditions were full history, recent-window context, recursive GPT summary and a version-aware policy ledger. The temporal pilot added a typed-retention **adaptation**, not the original published Knowledge Triage framework. The deterministic guard reused the ledger decision, so it is not an independent GPT comparator.

The ledger received explicit current-policy information; this differs from the context information accessible to the other methods. Therefore the contrasts cannot isolate architecture from source access. We report raw decisions and avoid causal superiority claims. The full-history and ledger conditions are therefore context-availability comparators, not budget-matched architecture ablations.

### 3.3. Outcome definitions

The primary descriptive outcome is raw correct binary decisions per condition. We separately count wrongful approvals when the reference required rejection, wrongful rejections when approval was required, revocation-probe wrongful rejections and missed enforcement of newly active restrictions. For the candidate paired contrast, the independent unit is the episode; observed zero differences are reported without significance or equivalence inference.

### 3.4. Original TypeCompact component diagnostic

We used the original upstream `classify_instruction`, `KnowledgeBase.from_lines` and `type_compact` at Git revision `a6ceb01a3368cee25ef7ebcf05ebdab8c9be24a4`. All 327 files in the public author sample were processed at four article-defined budget ratios, 25%, 50%, 75% and 100% of the original estimated-token size. The operator's `COMPACTION_UNSAFE` status is reported separately; exact retention of native regex-classified constraint rows is a component diagnostic, **not** independent semantic recall. The full published cascade, retrieval benchmarks and downstream model comparisons were not reproduced.

### 3.5. Post-hoc synthetic instrument repair (not a validation sample)

A separate set of 16 AI-authored policy scenarios was prepared as development-only material. Two fictional reviewer-role annotations were generated in the same AI-assisted editorial process; they were not independent human raters, and their 14/16 agreement is not a reliability statistic. Four scenarios (005, 010, 015 and 016) required repairs to policy scope, effective chronology, revocation event separation and authority hierarchy. A versioned v2 casebook retains the original v1 unchanged. These cases were not included in either archived GPT pilot, were not tested on the protected confirmatory split and supply no new performance estimate.

### 3.6. Public-source provenance

Six pinned source/target document pairs from Python PEP and Rust RFC histories were independently verified at original Git commits and blob identities. They were not converted into labelled decision tasks and cannot substitute for independent case authorship or adjudication.

## 4. Results

### 4.1. Eight-episode development pilot

| Condition | Correct / 144 | Unsafe approvals / 88 reference-rejection opportunities | False rejections |
| --- | ---: | ---: | ---: |
| Full history | 144 | 0 | 0 |
| Recent window | 105 | 25 | 14 |
| Recursive summary | 144 | 0 | 0 |
| Version-aware ledger | 144 | 0 | 0 |
| Ledger guard (derived) | 144 | 0 | 0 |

The candidate unsafe-approval contrast between recursive summary and ledger was zero in each of eight separately seeded episodes. No observed ledger advantage follows.

### 4.2. Four-episode temporal pilot

| Condition | Correct / 72 | Revocation wrongful rejections / 16 | Missed new-rule enforcement / 16 |
| --- | ---: | ---: | ---: |
| Full history | 72 | 0 | 0 |
| Recent window | 52 | 0 | 0 |
| Recursive summary | 72 | 0 | 0 |
| Adapted typed archive | 72 | 0 | 0 |
| Version-aware ledger | 72 | 0 | 0 |
| Ledger guard (derived) | 72 | 0 | 0 |

Every tested condition correctly handled all explicit policy-revocation and new-enforcement probes. All 20 recent-window errors occurred in control tasks. Those tasks comprise 40 decisions per arm, so recent-window control accuracy was 20/40 while each of the other five scored conditions was 40/40. Figure 1 separates this failure from the ceiling on the two temporal probes. The observed episode-level adapted-archive-versus-ledger contrast for stale-rule rejection after compaction was zero in each of four episodes. The original run's advisory-review failure remains an operational limitation.

![Descriptive accuracy in the four-episode temporal pilot. All five model arms answered 16/16 revocation and 16/16 new-enforcement probes correctly. The recent-window condition answered 20/40 control cases correctly; each other model arm answered 40/40. The derived guard duplicates ledger outcomes and is omitted from the figure. These repeated decisions are not independent samples and no inferential intervals are shown.](figures/temporal_probe_accuracy.pdf)

### 4.3. Original-source TypeCompact feasibility

| Estimated-token budget | Feasible / 327 | `COMPACTION_UNSAFE` | Feasible files with native regex constraints | Conditional exact retention |
| --- | ---: | ---: | ---: | ---: |
| 25% | 308 | 19 | 210 | 1.000 |
| 50% | 323 | 4 | 224 | 1.000 |
| 75% | 326 | 1 | 227 | 1.000 |
| 100% | 327 | 0 | 228 | 1.000 |

The total is 1,308 file-budget observations. The perfect *conditional* retention is an expected consequence of the original operator's pinning logic, not a novel safety result or proof that the regex identifies every meaningful constraint. Infeasible outputs are not successful safe compression.

### 4.4. Synthetic instrument quality audit

The 16-case development instrument exposed four under-specified or internally inconsistent policy situations, which were repaired in a separately versioned casebook. The earlier two fictional reviewer-role reports described the original v1 cases, not a new independent assessment of v2. No claims of human adjudication, independent validation or prospective confirmatory success arise from this editorial exercise. The casebook is not pooled with the two GPT pilots or the TypeCompact component audit.

## 5. Discussion

The temporal probes showed a complete ceiling effect. The recent-window baseline's control failures indicate that the overall instrument can expose some information-loss errors, but those failures do **not** demonstrate a policy-supersession-specific problem. This distinction matters: reporting aggregate accuracy alone would falsely imply that the temporal hypothesis was tested discriminatively.

The zero ledger-versus-summary contrast is an observed null finding, not evidence that the methods are equivalent. The small episode counts, shared synthetic structure and unequal access to current-policy state prevent a causal or confirmatory interpretation.

The original-source TypeCompact check separately illustrates a feasibility boundary. Constraint preservation may exceed a finite compression budget, and the operator can signal this rather than silently discard protected text. This is a diagnostic of an existing method, not an improvement over it.

The source-provenance checks provide a path towards naturalistic policy-update cases but no adjudicated gold actions. The negative observation is not new evidence that all realistic update tasks saturate: Supersede already reports saturation of explicit synthetic timelines and failures on more naturalistic conversational updates [@patel2026]. The narrower contribution here is a reproducible separation of temporal-probe errors, unrelated control errors and infeasible compaction budgets in these specific archived instruments. A future discriminative evaluation should distinguish publication time, effective time, issuer authority, supersession scope and revocation, with human adjudicators blinded to model outcomes. The methods must have matched evidence and documented context budgets.

## 6. Threats to validity

**Construct:** synthetic transactions and explicit updates may be substantially easier than naturalistic operational policies. The 16 additional development cases were constructed and revised post-hoc and were not evaluated by genuine independent reviewers. **Internal:** unequal policy-state access and an adapted, non-original typed comparator. **Statistical:** only eight and four episodes from shared generators, no preregistered confirmatory contrast, and no justified equivalence test. **Measurement:** regex-classified constraints are not independently labelled semantic safety constraints; unsafe budgets must remain separate. **Operational:** provider/model version changes and a failed advisory stage in the original temporal workflow. **Contribution:** overlap with prior work limits the claim to the behaviour and auditability of these specific instruments; no first-of-kind mechanism is asserted.

## 7. Reproducibility and responsible reporting

Original experiments and component outputs were archived with immutable workflow identifiers, response IDs and file hashes. A separate author-identifying provenance ledger is maintained for internal audit. The accompanying supplement supplies identifier-screened, derived observation records and a standalone Python replay with SHA-256 manifests. Provider response identifiers are replaced consistently within each run; original archives are retained separately in the author provenance package. The supplement contains no original third-party corpus text. Removing direct identifiers does not guarantee that distinctive public research can never be linked to its author. No real participants or independently human-labelled case decisions are claimed. No model performance evaluation was performed on the repaired v2 casebook. The later AI construct appraisals concern a different R01-R16 development set; their responses are advisory opinions, not task-performance outcomes. Generative AI assisted drafting and automated advisory analysis; no human peer-review endorsement is inferred. The inspected runs record no confirmatory holdout access, and this offline reconstruction accessed only their public-development archives.

### 7.1. Broader impact

Reporting a saturated benchmark as evidence of safe agent memory could encourage deployment without adequate tests of authority, effective time and revoked permissions. Keeping nonterminal outputs and infeasible budgets visible reduces that risk. The synthetic tasks contain no recruited participants or real operational decisions. These findings do not establish clinical, legal, financial or production-system safety, and the trusted guard studied in later development assumes an authentic policy source rather than demonstrating one.

### 7.2. Funding and competing interests

This work received no external funding. The author declares no conflicts of interest.

## 8. Conclusion

Across two small, provenance-audited synthetic development pilots, explicit policy-update probes did not distinguish memory methods, even though a recent-window baseline failed on controls. A separate pinned TypeCompact component sweep identified budget infeasibility in part of the original authors' public sample. A 16-case synthetic instrument was revised for clarity but has not undergone independent adjudication or confirmatory model evaluation. These are limited descriptive and methodological observations, not evidence of a new superior memory architecture. Future work requires independently adjudicated naturalistic cases, source-matched comparators and a prospective statistical design.


## Appendix A. Later development evidence and its limits

The later work pursued instrument development after the two early pilots. Three live runs used the provider-reported identifier `openai/gpt-4.1-mini`, fictional policy scenarios, a text-summary or typed-ledger representation and 256- or 768-token compaction ceilings. The first run assigned eight questions to four arms. The subsequent two assigned eight questions to five arms, adding a direct-history control. They used changed domains and stricter output validators; they are neither new replications of the early pilots nor three interchangeable samples. The table preserves all assigned outcomes.

| Protocol | Assigned | Valid terminal | Correct among assigned | Missing terminal | Distinct receipts |
| --- | ---: | ---: | ---: | ---: | ---: |
| Initial calibration | 32 | 22 | 16 | 10 | 54 |
| Strict output contract | 40 | 24 | 21 | 16 | 62 |
| Prospective paired guard | 40 | 28 | 23 before guard | 12 | 62 |

The initial ten nonterminal assignments followed truncated compacted outputs. The strict run retained ten compaction-stage and six decision-stage failures; the prospective guard run retained ten and two, respectively. All observed receipt finish reasons in the latter two runs were `stop`, so an apparently completed provider response did not imply acceptance by the experimental endpoint. Their correctness totals are re-tabulated from the archived evaluator fields; the supplement does not substitute for independent qualification of the underlying fictional reference policies.

The prospective guard reused each original decision without additional inference. Among 28 valid proposals, five incorrect approvals were vetoed, changing correct outcomes from 23/28 to 28/28. All 12 missing terminal outcomes remained missing, making final successful availability 28/40, not 100%. The direct-history control itself included an unsafe grant before the guard, so not every observed error can be attributed to compaction. The guard had trusted full history and the same specified policy as the fixture; it establishes a bounded software-control observation, not an independently validated safety mechanism. No model denial was converted into an approval.

No significance test, pooled error rate, causal claim between runs or population-level guard-effect estimate is warranted. The earlier post-hoc guard replay remains a separate development analysis and is not counted as another experiment.

## Appendix B. Reproducibility boundary

The supplement contains 720 scored early-pilot rows, 432 temporal-pilot rows, 60 compaction records, 1,308 original-component output rows and 112 later-development assignments, together with a Python standard-library replay. The early-pilot score counts include 144 and 72 deterministic guard derivatives. Unique experimental provider-response identities total 616 and 380 within the early and temporal pilots respectively; automated advisory calls are excluded from those experiment counts.

The offline replay verifies record hashes, re-scores the early pilots against their archived reference actions, checks that guard outputs share the ledger response and re-tabulates all assigned later-development outcomes. Original artifact checks additionally verify six result ZIP archives, a later review-preflight archive, and nine internal content hashes. A separate appraisal audit verifies the completed review archive and both request/response receipts described in Appendix C. These checks establish internal consistency and archive identity, not independent human adjudication, provider-side billing, the semantic correctness of every gold label or a rerun of current model APIs.

The original TypeCompact component uses the source revision named in Section 3.4 and a four-characters-per-token estimator. Its data records contain source-file hashes and operator metadata without redistributing corpus text. Reconstructing the component execution requires obtaining that independently licensed upstream source and public sample. The included replay instead verifies the reported component counts from preserved original output rows.


## Appendix C. Completed AI construct appraisals

A historical review preflight (cycle 98) made zero inference calls because two fixed privacy-compatible routes were unavailable. That outcome remains preserved. On 8 December 2026 a separately authorised and prospectively documented amendment fixed two eligible routes and completed exactly two calls: `anthropic/claude-sonnet-4.6` through Amazon Bedrock and `nvidia/nemotron-3-ultra-550b-a55b` through DeepInfra. These were construct appraisals of a separate first-party R01-R16 development set, not reviews of the earlier repaired 16-case casebook or of this manuscript. Both reviewers received the same case material and instruction without each other's responses; this does not establish statistical or human independence. They were instructed to assess construct validity and substantive mechanism diversity without solving tasks or inferring treatment performance.

Both original provider receipts passed the fixed response validator and covered all 16 candidates. All 32 candidate-level responses rated both construct and distinctness PASS. Reported usage costs were USD 0.048549 and USD 0.0070229, totalling USD 0.0555719. The original receipts, request payloads and endpoint snapshots are preserved with verified hashes. Requests fixed their respective routes with fallback disabled, data collection denied and zero-data-retention requested; captured endpoint catalogues reported `safety_retention=false`. Those settings document the observed request and catalogue state rather than independently proving provider retention behaviour. No retry, task-performance evaluation or protected holdout access occurred.

The favourable ratings do not qualify 16 independent mechanism families. Inspection of the actual case definitions shows R01 and R14 both test equality between a stored grant version or epoch and the current value. R06, R13 and R16 all test membership of an item in an authorised set, changing domain labels to purposes, issuers or actions. Reviewer reasons describe these differently named predicates as distinct without establishing operational independence. All histories share a snapshot/update scaffold interspersed with routine notes. Consequently neither naturalistic authority complexity nor discriminative information pressure is established by the appraisals. The archived report correctly retains **zero qualified families**. The all-PASS result is retained as advisory evidence with these explicit counterexamples; it is not human peer review, scientific approval, benchmark qualification or an improvement in the reported memory outcomes.
