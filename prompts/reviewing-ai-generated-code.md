# Find an example of reviewing AI-generated code

Review only the work history I’m authorized to access in this session. Find one real, documented instance where an AI coding suggestion looked correct but wasn’t, and I caught the problem myself through a test, code review, or direct observation. Prefer an example that shows what the suggestion missed, how I proved it wrong, and what I changed. A small, concrete example is better than an impressive but vague one.

Return only a sanitized two- or three-sentence summary in this chat. Omit internal names, code, links, identifiers, customer information, and unverified metrics. Do not send or publish any findings. If you can’t verify a specific example, say so rather than reconstructing one.

## Example of the right level of detail (hypothetical)

An AI-generated Playwright test passed because it checked that a row existed, not that its value had updated. The reviewer reproduced the stale-data case and changed the test to assert the new value.

Use this only as a model for length and specificity. Find a real example; don’t present this one as something that happened.
