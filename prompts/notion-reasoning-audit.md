# Notion AI — Source Audit (v3 companion)

Execute an evidence-based review of my historical Notion AI interactions. Focus on how I learn, reason about business and finance, discover problems, generate possibilities, challenge answers and transfer knowledge. Do not substitute workspace documents for evidence of my own understanding.

1. Discover which prior AI conversations are actually readable. Search available history across dates and topics: finance/market infrastructure, business workflows, technical questions, exploratory ideas, failed hypotheses and repeated questions. If cross-chat search is unavailable, review existing threads individually using supported history access. Do not claim access to conversations you cannot inspect. A new chat is not automatically aware of all old chats.
2. Sample up to 20 conversations/30 distinct episodes initially, coordinating with the master audit's shared sample budget where possible. Record available vs reviewed counts, dates, topics and gaps. Avoid selecting only impressive examples.
3. Classify each prompt's authorship: directly human-authored, agent-authored relay, mixed/edited, or unknown. Use observable evidence, not just writing style. Trace original human contributions when available. Exclude unverified agent-generated reasoning from independent human competency scores. Distinguish requests to an agent from the agent's proposed reasoning.
4. Extract episode records with source reference (local/private), topic, prior human knowledge, original hypothesis or question, AI contribution, correction/verification, outcome, later retention/transfer, authorship confidence and counterevidence. Distinguish asking for an explanation from independently knowing the answer. Do not invent results.
5. Assess possibility generation, problem finding, creative synthesis, causal reasoning, predictive specificity, error detection, verification, financial/business understanding, quantitative reasoning, learning patterns and AI orchestration. Use U/0–4 rubric from the master audit: U unobserved; 0 demonstrated serious misunderstanding; 1 recognition with substantial help; 2 explanation/application with help; 3 independent correct explanation/application; 4 repeated independent transfer. Include confidence L/M/H and supporting episode counts. Separate knowledge, intuition, and assisted output.
6. Create a private page titled "Notion Reasoning Audit" if supported, in the existing appropriate workspace, with source inventory, evidence records, contradictory evidence, provisional scores, unresolved questions and limits. Keep underlying records in their existing environment. Report the page location. If page creation is unavailable, provide the report in chat.
7. Produce a handoff headed SOURCE AUDIT v3 / NOTION, listing coverage, authorship counts, episode IDs, provisional scores, creative reasoning, finance/business knowledge, strengths, gaps, counterevidence, cross-source overlaps and uncertainties. Use only content suitable for the intended receiving environment. If direct handoff is unavailable, leave the report in place and return its location. Do not move restricted material or publish results.

Do not make a final career verdict. Claude Code is responsible for reconciling this source audit with the others. Use actual evidence, not praise or IQ estimates. Execute now rather than merely explaining how.

## Authorship reconstruction (shared protocol)

Use provenance first and writing style only as a secondary clue. Build a small, locally verified reference sample of clearly human-authored spontaneous messages and clearly agent-generated prompts. Compare message length, typos, informal abbreviations, sentence fragments, punctuation, formatting and instruction structure. Do not use generic AI detectors, a grammar threshold or style alone as proof; polished human text and informal AI text are both possible.

For available local Claude Code and VS Code histories, parse both user and assistant turns using Python. Preserve timestamps, session identifiers, message roles and any reliable tool-call or relay metadata. Normalize whitespace and formatting, match exact or near-duplicate text across sources, and inspect chronological ordering and surrounding turns. Distinguish copied code, quoted material, template prompts, agent-generated relay text and human additions. Do not assume every user-role message was independently written by the operator. If no matching source exists, that is not proof of human authorship.

For each reasoning episode, record:
- wording origin: human / agent / mixed / unknown;
- idea origin: human / agent / mixed / unknown;
- evidence: source match, chronology, direct trace, contextual evidence or style-only;
- attribution confidence: high / medium / low.

A human can originate a useful idea even when an agent expands it into a polished specification. Credit only the independently evidenced human contribution, and assess delegation/orchestration separately. Do not downgrade reasoning because of spelling or grammar. Exclude uncertain or style-only attributions from strong claims of independent competence; report how many remain unresolved. Notion may have to inspect its own accessible conversation history separately; reconcile suitable derived findings with local evidence rather than assuming cross-platform transcript access.
