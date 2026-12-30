# v0.4.0-alpha · Adaptive 3D propagation and thought refinement

The first prototype asked whether two distant memories could suggest a useful question. This alpha lets you watch the search, connect it to an agent and inspect the questions it produces.

A small example captures both the promise and the problem. The local model suggested staggering school dismissals to reduce hallway crowding after seeing a similar idea in ferry scheduling. In another test it suggested using network backup links on water pumps. Recognizing a pattern is only the start. A useful analogy has to make sense in its new setting.

## What you can try today

- Explore a 3D memory graph and replay a recorded experiment offline.
- Connect through HTTP, Python, JavaScript or MCP. Try an optional gateway with an existing MCP server.
- Follow energy through multiple paths, compare fixed and adaptive depth, and inspect why a pulse stopped.
- Generate questions with local Ollama, review the evidence and compare abstentions with accepted proposals.

## What we learned

The controller cut median selection time from 6.521 ms to 0.275 ms against fixed four-hop propagation on synthetic graphs. Fixed two hops was slightly faster still. On 36 question pairs, relationship validation kept one useful question and removed 14 unsupported ones. It also declined most cases. The confidence score performed worse than a constant estimate.

For the next milestone we want to find more useful connections without flooding the inbox with plausible mistakes. If you follow this project, try a pair of synthetic memories that share a technique and another pair that merely share vocabulary. Tell us which one the agent should question and why.

[Get started](../README.md) · [Inspect results](Results.md) · [Follow the roadmap](../ROADMAP.md)
