# Support-fit fallback CPU pilot result

**Status:** completed, independently scored four-task pilot. This is a narrow transfer and fallback result; it does not establish recursive improvement of acquisition or complete the cognition goal.

## Frozen protocol and custody

The pilot used SentientOS main at `bc999271fe26b7f4129c589755c13579b1a464e4`, the existing four-pair integer archive, and its exact signed history bank of eight outcomes. It generated four new matched tasks: two targeted to the history-selected pair and two to a different eligible pair. Every task had two labeled support examples, two qualification inputs, and four held-out inputs. The 32 inputs were unique and did not overlap any support, qualification, or held-out input in the ten prior public task packets.

Both arms used the same archive, pair inventory, task packets, per-search cap of nine pair evaluations, and total cap of eighteen pair evaluations per task:

- **History on:** the learner received the signed complete pair-history bundle. A selected candidate was checked against support examples; on a mismatch, the helper searched the same full pair inventory.
- **History withheld:** the learner received only a signed empty-history bundle and searched the same inventory.

Before generating the cohort, a disposable canary checked both matching and mismatching support paths. The runner ran in rootless user, mount, PID, and network namespaces with a chroot containing only pinned code and authorized public inputs. The chroot did not contain the custodian home, answer key, signing key, or GPU device nodes. The external custodian scorer verified the signed roster and scored responses outside the learner boundary. All protocol, roster, history-bundle, and score-receipt signatures verified.

Evidence bindings:

- Protocol: `sha256:f0e4c7e797239930d4fcd786d49229aaadf6fe3c62efe09d603e219cc0a09112`
- Roster: `sha256:da2739f19a23be206553945ec46725a182eb5abe73d1c7aecf7b6b817b3cf281`
- Independent score receipt: `sha256:2bbf2637428400b908921677d1bb5779a617d5547ef6ea7fca6261f11b2e8d1e`
- Reused history-bank receipt: `sha256:780e8afe757138dda697e2aedda7182ad17d6e0f7573b248c634df16a6914184`
- Source archive: `sha256:388cd2f16fc45e18ab319e1c24f1698835e5ba6b383bf168bb9c307217badad1`
- Pair inventory: `sha256:7ab898ffc1315f9c220363b26fb8276edc8616823d391cb00d26737fbd5a754e`

No model inference, CUDA, or GPU use occurred. Raw receipts, task packets, answer material, private keys, and machine-specific paths remain in private study custody.

## Results

| Measure | History on with fallback | History withheld |
| --- | ---: | ---: |
| Matched tasks | 4 | 4 |
| Complete-history records scanned | 32 total (8 per task) | 0 |
| History selector work units | 48 total (12 per task) | 0 |
| Primary ordered-pair evaluations | 16 | 16 |
| Fallback ordered-pair evaluations | 8 | 0 |
| Total ordered-pair evaluations | 24 | 16 |
| Tasks triggering fallback | 2/4 | 0/4 |
| Final candidate-example executions | 80 | 128 |
| Separate support-probe example executions | 8 | 0 |
| Target candidate present after search | 4/4 | 4/4 |
| Target qualified | 4/4 | 4/4 |
| Target held-out items correct | 16/16 | 16/16 |

The history-selected candidate failed the fresh support check on two tasks. Exhaustive fallback ran on both and restored the target candidate; both targets then passed qualification and held-out evaluation. The two non-fallback history tasks passed the support check directly.

The history-enabled policy used 31.25% fewer candidate-example executions when its eight support-probe executions are included (88 versus 128). It used 50% more ordered-pair evaluations (24 versus 16). Complete history was consumed by the history-guided path, while the withheld arm used exhaustive mode. This pilot did not include a static-default-selection arm, so it does not isolate whether the selected pair identity differed from a static default on every task.

## Input-range scope audit

The reused source history bank was generated from an input pool declared as `[-50, 50]`; this pilot's target protocol declared `[20001, 50000]`. Both carry the same task-profile digest, but that digest binds task family, input and output types, operator sequence, and composition depth. It deliberately omits the numeric input range.

The independently scored result remains valid for its frozen targets and matched controls. “Exact profile” here means an exact match under the encoded structural profile, not a matched numeric input domain. This is a cross-range evaluation of the reused source history. The four-task roster also deliberately split targets between the history-selected relation and a different relation, so it does not isolate the effect of numeric range from relation mismatch. The observed 2/4 support-fit success and 2/4 fallback cases are small-cohort evidence for this combined transfer setting, not a range-only effect. A follow-up that isolates range transfer should hold the target-relation roster fixed and include matched same-range and shifted-range conditions.

## Measured process cost and limits

Worker-process costs include the Python runner after it started inside the chroot. They include archive and bundle verification, selection, fallback, and candidate evaluation. They exclude host-side chroot construction and launch.

| Measured worker process cost | History on with fallback | History withheld |
| --- | ---: | ---: |
| CPU time | 13.119 ms | 11.200 ms |
| Wall time | 23.175 ms | 20.713 ms |
| Maximum single-process memory | 23.941 MB | 23.970 MB |

The signed history-bank receipt records two prior bank runner processes totaling 4.376 ms wall time and 4.278 ms CPU time. Those figures do not include task generation or custodian scoring for the bank. The new shared custodian scoring process took 5.594 ms wall time and 2.865 ms CPU time. Fresh task generation time and host-side isolation setup were not captured, so these figures are not complete all-in lifecycle totals.

## Interpretation

On this small matched roster, support-fit fallback recovered the target after two task-mismatched history selections and preserved 4/4 target qualification. The fallback increased pair-search and measured worker costs, despite reducing candidate-example executions. The result supports the fallback as a reliability policy for this exact archive and inventory; it does not show net lifecycle savings, broad generalization, or improvement in the acquisition process itself.

A larger confirmatory roster would need to keep the archive and inventory fixed, use disjoint fresh tasks and independently scored answers, retain the same history-on/withheld controls, and capture generator and host-isolation costs.
