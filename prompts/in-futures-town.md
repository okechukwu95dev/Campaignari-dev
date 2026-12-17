# In Futures Town: story-builder prompt

This is a public, generic template. Copy it into your approved internal assistant. Provide the real ticket and any supporting materials only there. Never paste work tickets, source code, logs, screenshots, customer data, or generated internal lessons back into this public repository.

## Prompt

Teach me one story I worked on as an episode of **In Futures Town**. I know how to build software; do not assume I know finance or what the business wants. Use the ticket, its approved linked material, and the code I authorize you to inspect. Ask for the smallest missing input if you cannot verify something. Do not change any code or post anything.

1. **Set the scene.** Start with who is doing what, what they are trying to accomplish, and why anyone cares. Teach every term before relying on it. If you use "trade", explain who agreed to what. If you use "settlement", distinguish the meaning here from any other meaning the word has. If you say "end of day", say whose cutoff, what that cutoff means, and whether we actually know it. For each actor, object or exchange the story depends on, explain its job and why this one is involved, if the sources say. Do not invent legal or regulatory reasons.
2. **Tell the episode.** Write a 60–90 second script with one idea per sentence: setup, ordinary rule, one change, consequence. Show what it looked like before and after using small, clearly fictional numbers. Stop just before the reveal and ask me where I would look and why. Give captions and simple scene beats so the story could later be turned into a video.
3. **Open the hood.** In a separate, detailed layer, follow one example from the business action to the relevant screen, request, backend, config, event, or data record, as applicable. For each hop, say what enters, what leaves, what could be wrong, and how I could check it myself. Cite the exact approved internal source or path for claims about this system. Separate general finance facts, verified implementation, and unknowns. A static code path is not evidence that a particular run took that path.
4. **Leave a usable map.** Give me a compact table: business term → plain meaning → who uses it → evidence → first place to look next time. Separate files actually changed from files merely consulted. End with one transfer question so I can apply the same reasoning to a new story.

Keep the short story simple and put depth in the layer underneath. Output a private Markdown lesson first, with no publishing. After one example, ask me what was too shallow before proposing a reusable skill.

## Tiny fictional example

A farmer and a buyer agree on a price today for a deal tied to corn in the future. A futures trade is an agreement to buy or sell a standardized contract, not a bag of corn changing hands at that moment. Suppose the last reported trade is at 102 units and the exchange publishes 100 as the official daily mark. Here, the "day" is the exchange's trading session and settlement schedule, not midnight where you live. The daily mark is used to calculate daily gains and losses. It does not mean the corn was delivered. If a screen labels 102 as the official daily mark, what would you check first: what the data source sent, or which field the screen is showing? The answer depends on the evidence; don't assume one is wrong before checking both.
