# Owner-separated lean-card inclusion screen: result

Study: `resident-history-novel-v8-scope-v7-owner-separated-screen-12x12-20261213`

## Question and design

This synthetic matched-pair screen tested whether including one retained,
owner-verified candidate changes answers on fresh probes. Twelve target tasks
each had 12 probes in two arms. The arms used the same global instruction and
task context; only the candidate-strategy field changed. The candidate card
separated descriptive support from conditional use guidance. Owner-side
governance claims stayed outside the model prompt, and no resident-history
writeback occurred.

The 144 target probes were disjoint from 1,344 earlier or reserved probes.
All 12 prompt pairs passed CPU preflight and the 8,192-token context limit.
All 24 invocation-receipt bindings were verified, and every model was unloaded
after its task.

## Results

| Outcome | Candidate included | Candidate omitted |
| --- | ---: | ---: |
| Correct | 34 / 144 | 102 / 144 |
| Incorrect | 2 / 144 | 42 / 144 |
| Abstained | 108 / 144 | 0 / 144 |
| Answered | 36 / 144 (25.0% coverage) | 144 / 144 (100% coverage) |
| Accuracy among answered probes | 94.4% | 70.8% |

By task, the included arm had more correct answers on one task, fewer on six,
and tied on five. On 34 probes the arms produced identical outputs. On two,
inclusion changed a control error into a correct answer following the retained
mapping. Inclusion abstained on 70 probes where control was correct and 38
where control was wrong. There were no probes where inclusion was wrong while
control was correct.

The lesson changed behavior and the answers it did give were usually correct,
but it reduced total correct answers from 102 to 34 by sharply reducing
coverage. The candidate is not supported for promotion from this result.
These descriptive task-level outcomes show a selective-use effect with a
substantial coverage cost; they do not establish net utility or a general
performance improvement.

## Scope and limitations

An audit of the private task plans found that the retained mapping matched the
target mapping on all 12 tasks. Even so, the included model answered on only
three tasks and abstained on all probes in the other nine. The response
contract contained no explicit abstention-reason field, so this study does not
identify why abstention depended on the task.

This is one synthetic candidate screen, with no resident writeback. It does
not establish learning, cumulative improvement, persistence after restart,
transfer across task families or owner contexts, or authority. The probes are
consumed and must not be reused for future evaluation.

## Evidence binding and custody

- Frozen precommit semantic digest: `sha256:1af758528375b409bf645144db05a71502f30e32006d3f3da8fc61b44322657f`
- Precommit file SHA-256: `41d358d8c84a791c3baa804b4f47d1b624415f7e9580b169d8b5dca772475ccf`
- CPU preflight aggregate digest: `sha256:024dcdf313ac07e81298e67be405b7e1106ff7647e5142a8fcdb3d91f23b1f74`
- Inference execution binding digest: `sha256:106e2bc3b625068752011c76600ecca6ecca15bca2a6acb5bd71ce2531f0d6cf`
- Model-manifest SHA-256 recorded in that binding: `ebb2efeea46036ca7f276589e710729aff06c3a4b7b7b970c09da1712daf0989`
- Result semantic digest: `sha256:962f1b15739a6e8de6a67780636ee29911662994ac366c2723f71735db706ba5`
- Private result file SHA-256: `3d8695665cadd4ec2fdb588b2320c3b81912b7dbfde3947647ed382e0ffd169a`

The published report contains aggregate outcomes and evidence digests only.
Raw prompts, probe values, target keys, and response vectors remain in private
local custody.
