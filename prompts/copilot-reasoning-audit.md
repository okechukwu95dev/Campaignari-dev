# VS Code / Copilot — Source Audit and Blind Review (v3 companion)

Use accessible historical interactions and existing suitable tools to assess my demonstrated technical reasoning. Coordinate sampling with the master audit's shared 40-session/60-episode initial budget. Use deterministic parsing for indexing. Separate direct human-authored messages, mixed/edited prompts, agent-generated relays and unknown authorship. Preserve provenance; do not credit Claude-generated reasoning to me because it appears under my account.

Analyze frontend/browser, OS/networking, backend, databases/events, AI agents/orchestration, debugging, implementation, testing, verification, resource tradeoffs, creative synthesis, prediction, retention and follow-through. Include failed and abandoned ideas. For each episode distinguish original hypothesis, assistance, verification, actual outcome and transfer. Score U/0–4 with confidence L/M/H and distinct episode counts per the master rubric; U = unobserved. Assess assisted collaboration separately from independent knowledge.

If acting as reviewer, assess suitable evidence independently before seeing Claude's conclusions. Then challenge disagreements, trace claims to evidence and report uncertainty; model consensus is not proof. Flag duplicate episodes and agent-to-agent relays.

Save a SOURCE AUDIT v3 / COPILOT local report with source coverage, authorship counts, episode references, provisional scores, supporting and contradictory evidence, gaps and limitations. Return a concise handoff suitable for its receiving environment. Keep underlying records in their existing appropriate environment and do not publish results. If tools/history are unavailable, report that and continue. Claude Code makes the final synthesis. Execute rather than merely reviewing.

## Authorship reconstruction (shared protocol)

Use provenance first and writing style only as a secondary clue. Build a small, locally verified reference sample of clearly human-authored spontaneous messages and clearly agent-generated prompts. Compare message length, typos, informal abbreviations, sentence fragments, punctuation, formatting and instruction structure. Do not use generic AI detectors, a grammar threshold or style alone as proof; polished human text and informal AI text are both possible.

For available local Claude Code and VS Code histories, parse both user and assistant turns using Python. Preserve timestamps, session identifiers, message roles and any reliable tool-call or relay metadata. Normalize whitespace and formatting, match exact or near-duplicate text across sources, and inspect chronological ordering and surrounding turns. Distinguish copied code, quoted material, template prompts, agent-generated relay text and human additions. Do not assume every user-role message was independently written by the operator. If no matching source exists, that is not proof of human authorship.

For each reasoning episode, record:
- wording origin: human / agent / mixed / unknown;
- idea origin: human / agent / mixed / unknown;
- evidence: source match, chronology, direct trace, contextual evidence or style-only;
- attribution confidence: high / medium / low.

A human can originate a useful idea even when an agent expands it into a polished specification. Credit only the independently evidenced human contribution, and assess delegation/orchestration separately. Do not downgrade reasoning because of spelling or grammar. Exclude uncertain or style-only attributions from strong claims of independent competence; report how many remain unresolved. Notion may have to inspect its own accessible conversation history separately; reconcile suitable derived findings with local evidence rather than assuming cross-platform transcript access.
