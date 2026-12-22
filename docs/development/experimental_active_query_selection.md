# Experimental active query selection

`sentientos.experimental_active_query_selection` provides a bounded way to choose a probe that distinguishes candidate executable procedures. The selector evaluates each distinct candidate program on each supplied, answer-free probe and chooses the probe with the highest output-partition entropy. Its receipt records partition sizes and output digests, not candidate predictions or target answers.

The selector accepts at most 4,096 candidates and 256 probes, with a configurable ceiling of 65,536 program-probe evaluations. It rejects probe rows that contain expected outputs, duplicate probe IDs, and repeated inputs. Semantically identical candidate programs count as one hypothesis for partitioning.

`select_longest_text_probe` is a separate fixed heuristic. It chooses the text probe with the most whitespace-separated tokens, performs no candidate executions, and does not use target labels.

## Verification and limits

Four focused CPU tests cover entropy-based selection, duplicate-program handling, receipt replay, rejection of label-bearing or repeated probes, and the candidate-independent heuristic. These tests verify the selector's bounded contract on fixtures. They do not demonstrate that active selection reduces evaluator feedback, improves acquisition, transfers to new task families, or produces durable memory.

The module is experimental and has no resident writeback path. Selection alone does not qualify a procedure; downstream evidence and qualification remain necessary.
