# Causal validation and persistent mechanism learning

The v0.5.0 development branch adds two optional evaluator modes. Start the [local service](Host-Integration.md) with --causal to test interventions, or --learn to enable explicit approval and reuse. Select only one evaluator. Both work with --wave controlled. No defaults change.

## What is validated

An ordered pair supplies a source remedy and a target problem. Qwen proposes an intervention, question and metric. The runtime checks action overlap with the source or reviewed principle, recipient evidence, metric overlap, explicit negation, already-used language, several reversal patterns and copied objects following selected action verbs. Earlier proposals and other memories keep the novelty checks. Four-character stems and English patterns can miss valid paraphrases and allow invalid inferences. This is a consistency check on a hypothesis. It does not establish causation.

## Review lifecycle

Use a separate private SQLite file per agent and policy boundary. Keep the bearer token with a trusted reviewer host. Any token holder in learning mode can approve or revoke. Do not expose this credential to an untrusted agent. No approval tool was added to the MCP companion.

After personally reviewing a current proposal, its two evidence records, the intended actor, outcome and direction, use the Python SDK. Here proposal_id is the selected inbox ID. The example applies only to an independently reviewed verification technique.

~~~python
from thought_sdk import Client
client = Client()
client.feedback(proposal_id, "useful")
client.approve_mechanism(
    proposal_id, ["independent verification", "independent review"],
    "A different reviewer checks the original work to catch missed errors."
)
print(client.mechanisms())
~~~

Rating alone never promotes a proposal. Approval requires a current useful inbox item. The list is capped at 128 principles per database. Choose one to five specific English phrase triggers. Each approved principle is reviewer-authored and persists beyond the ordinary seven-day inbox window. This is retrieval-based learning with no model weight changes. The longest matching phrase on the current source wins, breaking ties by review recency and ID. A match may be irrelevant. The stored principle goes into the prompt as data. Its original evidence IDs, fingerprints and review time support auditing. The database records parent and child run IDs.

Call `client.revoke_mechanism(proposal_id)` to remove approval. Revocation, withdrawing a useful rating or forgetting supporting observations also removes dependent inbox proposals. Derived proposals cannot promote themselves. Changed or inaccessible evidence blocks retrieval and hides derived proposals until that evidence is valid again. Permission and approval checks also run around inference and before commit. Restarting without --learn disables reuse and review routes without clearing stored approvals. The JavaScript SDK exposes mechanisms(), approveMechanism() and revokeMechanism(). See [OpenAPI](openapi.json).

## Local Ollama evaluation

The first 20 cases exposed a failed prompt. B and C echoed an example question and withheld all outputs. The revised D and E prompts used those same 20 cases. A second panel of 16 new cases tested the revised prompt plus a copied-object check. A is strict discovery, D adds the causal prompt and checks, E also loads a reopened store containing eight manually curated principles from previously reviewed discovery results. No current trial output trains subsequent cases.

| Panel | Arm | Useful | Partial | Unsupported | Withheld |
|---|---|---:|---:|---:|---:|
| Revised pilot, 20 | A discovery | 4 | 3 | 3 | 10 |
| | D causal | 5 | 0 | 1 | 14 |
| | E causal + memory | 5 | 2 | 1 | 12 |
| Fresh replication, 16 | A discovery | 4 | 2 | 0 | 10 |
| | D causal | 2 | 1 | 0 | 13 |
| | E causal + memory | 4 | 2 | 0 | 10 |

On the fresh panel, memory gained three useful outcomes and lost one versus D (paired two-sided exact p = 0.625). Against A it gained three and lost three (p = 1). E retrieved a principle in ten cases, including controls. E kept four of six useful drafts. Its remaining false rejections included a timer experiment. One retained question asked whether a different person verifying each inventory entry would reduce undetected errors. Memory helped in that case. It did not reliably outperform discovery. The alignment of the synthetic cases with curated triggers and the single reviewer limit these results. No automatic promotion is justified.

Across both panels including the discarded prompt there were 148 arm attempts, 142 local calls and 29,472 reported tokens with zero logged inference errors. The model was Qwen2.5 1.5B at temperature zero, seed 42. MiniLM was available for residual comparisons. Calls above include all model routes. These direct evaluator trials exclude graph traversal. SQLite persistence, SDK access and worker commit behavior are tested separately. All arms shared the same limits per pair. Shuffled distinct questions were rated with arm names concealed. The first panel was seen twice. [Protocol](Causal-Protocol.md) · [Fresh review sheet](causal-repeat-review.csv) · [Seed principles](../causal_training.py)

## Reproduction

Run python -B -m unittest. Use python -B causal_review.py, then repeat with --revised and --repeat to summarize each saved panel. To regenerate, work in a scratch copy and move only the causal-*.jsonl, causal-*ratings.json and causal-*review.csv files aside. Keep the prior discovery logs. Start [local Ollama](Local-Evaluation.md), run python -B causal_trial.py A B C D E and python -B causal_trial.py --repeat A D E. Logs resume by case. Do not mix model versions or prompt edits. Rerun the three review commands, grade each shuffled sheet separately and save fresh JSON key-to-grade mappings. The next priority is independent scoring on source formulations that were unavailable to the trigger author.
