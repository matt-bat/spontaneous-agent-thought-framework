# Causal transfer pilot

Twenty new synthetic ordered pairs include ten aligned with eight manually approved historical abstractions, four outside the store and six controls (existing practice, prior suggestion, prohibition, reversed roles and homonyms). Reviewer annotations and trigger synonyms were authored with knowledge of the scenarios. This is a test of aided reuse, not an independent training split. No target question or grade enters the model as training data.

A runs the previous strict discovery evaluator. B uses a causal prompt, polarity checks and action and outcome grounding without memory. C uses the same B implementation with manual approvals loaded after closing and reopening the local state. Compare C versus B for memory and B versus A for the combined prompt and filter change. Show pre-filter drafts separately. The same hypotheses may appear in more than one arm. No proposal from this trial is promoted.

Score shuffled distinct questions with arm labels hidden. Give 2 for a feasible target intervention preserving the action, actor roles and effect direction, with an observable target outcome. Give 1 for a plausible but incomplete analogy or a question needing substantive editing. Give 0 for an invented causal link, reversal, repeated knowledge, unsupported idea or a control emission. Count all 20 pairs including abstentions and errors. Report useful yield, unsupported emissions, coverage, control leakage and exact paired two-sided sign tests. A single reviewer and small panel limit generalization.

## Revisions

The first B/C prompt generated extensive template echoes. D/E replace the prompt using the same cases and the original screen. The revised scores are exploratory. The replication uses a new panel of 16 pairs, with eight intended reuse cases, four unfamiliar actions and four controls. The screen also rejects copied resources after several transfer verbs. The earlier panels retain their original screening behavior. D/E differ only in mechanism retrieval. The comparison includes retrieval matches on controls. For a negative control, emission earns zero regardless of fluency.
