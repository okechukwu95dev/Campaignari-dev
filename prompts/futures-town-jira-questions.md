# In Futures Town: line-by-line learner questions

The numbers identify reading stops, not ticket line numbers. Match them to the source ticket inside the approved work environment. Some stops cover more than one sentence. This public worksheet contains only generalized learner questions. Do not add ticket text, concrete account identifiers, internal names, work links, or answers based on private sources here.

## 01 · What is an account?
- What is an account in the first place? Is it anything like my login and balance at a crypto exchange, or is it a different institutional record? Where does the analogy stop working?
- Is the account owned by a firm, associated with an organization, or treated as an entity of its own? Can the word "account" refer to the firm or organization itself here?
- Where should I picture it in the hierarchy? What makes an account a detail account? What makes another a master account? Is master a level, type, role, or something else?
- Which of those meanings come from the finance business, and which are choices made by the software?

## 02 · What is a party relationship?
- Did the preceding step create two detail accounts? Which one does "first" refer to?
- What is a party in plain English? What does a party relationship connect in this workflow?
- What other relationship categories exist? What is special about this one and why is it needed here?
- Are accounts required to be associated with parties? Why not put everything in one account? Carry forward the account and entity definitions from stop 01.

## 03 · What does it mean to clone a transaction?
- What is a futures transaction as a business event? What is a transaction object as a stored record?
- What does the verb "clone" mean here? Can you show a few fictional original-and-clone examples side by side?
- Which properties identify the clone and connect it to the original? Which can change or must stay the same, including dates, source, account, and record identity? Prove this from a schema, code, or test.
- Is a local copy of an upstream trade the same sort of copy as a business clone, or are they separate ideas? Why is the clone created?
- Which futures fields does the system actually use? Which originate in an upstream feed, file transfer, other service, or manual entry? If a message topic is involved, trace what supplies it and what it contains rather than guessing.

## 04 · Why clone, and in which direction?
- Carry forward the preceding questions about what the original and cloned records contain.
- Can a transaction be cloned from detail to master, master to detail, or both? Which rules select direction and eligibility? What happens if no rule is configured?
- What does the business gain from cloning? Why create a new representation instead of just linking to the original?

## 05 · What changes when I remove a relationship?
- Can several detail accounts link to one master? Can one link to several masters? Are duplicates allowed or blocked? Where is that enforced?
- Is the relationship stored on an account, in a separate record, or somewhere else? What changes in each object when the link is removed?
- What actually performs the update: a setter, a service function, a repository operation, an event handler, or another mechanism? Which business rules and clone or duplicate checks apply?
- Which files tell the story? Explain the nouns and verbs in plain English first, then map them to verified types and functions. Go line by line only where it helps.

## 06 · What are account economics and OTE?
- What does "entity economics" mean for an account? Is it a calculation, a group of values, a stored record, a UI projection, or some combination? What is calculated, at what level, and for whom?
- What is OTE? What nouns and verbs would you use to explain it to someone who studied basic economics but has never traded futures? Is the metric or label futures-specific? Do other assets have an equivalent?
- How does OTE differ from realized profit and loss, margin, fees, and other figures displayed alongside it? Where do formulas and conditional rules come from? Which inputs are calculated internally versus supplied externally?
- If margin or an exchange-specific source might be involved, what evidence confirms or rules it out? Who actually uses the resulting values downstream, and why?
- Where is the account screen? Does it show these values in a header, column, filter, separate view, or dialog? Is there a per-asset view? What hydrates each surface? Where do the values live in records and events?

## 07 · How should I read a long configuration identifier?
- Which word is the action, which phrase is a single property name, and which part is its value? Are we looking at one account description or separate concepts?
- Is there really an object called an economic monitor transaction, or am I splitting the identifier incorrectly? What does the component measure, and is it connected to the economics from stop 06?
- Is there a separate topic or event stream? What does the configuration control about cloning? Which role or event determines when a transaction is cloned?
- Is my mental model of a carrying broker representing positions or balances for another broker or clearing arrangement correct? How is that different from a roll-up or omnibus account, and from actual clearing or reporting? Use a fictional example.
- What kinds of futures accounts exist? When does the business need to create each kind, and which categories are special to the application?

## 08 · Why does the same property get another value?
- Is the second setting intentional, a correction, a separate test run, or a typo? Which source resolves that?
- Are the two values distinct roles? Do they describe a party on a transaction, an account, or a relationship? Does the master role here mean the same thing as the related master account earlier?

## 09 · What level of entity is being created?
- Am I creating accounts under a firm, organizations under that firm, or something else? Is my firm → organization → account mental model correct?
- What does each segment in the account notation mean? If a segment appears empty, is that meaningful? Where does the organization fit? Verify against the schema.

## 10 · How do we categorize accounts?
- Do naming prefixes tell us the real account type, reflect a team convention, or merely name test data? Where, if anywhere, is that documented or enforced?
- Can one account belong to several categories at once? Separate legal or entity hierarchy, account type, relationship role, and operational groupings used for reporting, cash movement, or end-of-day schedules.
- Compare carrying broker, master, related master and roll-up. Which are industry concepts, which are system labels, and which may overlap?

## 11 · What happens when someone keys a transaction?
- Does economics live on the account, in a separate record, or in a derived view? Do economics determine account type, or do type, configuration and relationships determine which economics you see?
- Can a user toggle an account type or add a relationship that changes its role? What settings and features distinguish the roles we have discussed?
- What does "key a transaction" mean in this case? Where would Operations do it manually, and how is that different from a transaction arriving via a feed?
- What inputs are required, optional, derived, or auto-filled? Where do the defaults come from? How do selections or account setup change them?
- Walk the data from entry and hydration through validation, database, search index, event publication, and downstream consumption, but only include steps you can establish. Who uses the result, when, and for what?

## 12 · What differs between the two broker accounts?
- Carry forward the entry, default values, and downstream questions. Is a repeated broker reference intentional or a test typo? What was the intended starting state?
- Are the accounts configured identically or differently? Can they belong to different organizations? Which values prefill differently and how can I prove it?
- Are these accounts actually related to each other? Can a carrying broker also hold a master or related-master role? What happens to the economics at each level?
- Can the system allocate exposure or margin by percentages across accounts? Who sets that, and is it relevant here or a separate feature?

## 13 · Which accounts show OTE?
- What are the actual inputs to OTE, not just its acronym? Reuse the earlier formula questions.
- Can any account carry or display it, or does it require a certain role, position, or account type?

## 14 · Why should the first pair match?
- Where was the receiving account created, and which earlier action actually links the first pair? Is it an account relationship or a role/value on a particular transaction?
- Which values or positions flow across the connection, in which direction, and under what conditions would their economics match? Are the values copied, recomputed, or independently sourced?

## 15 · Does that reasoning apply to the second pair?
- Repeat the preceding questions for the second pair. Verify its own setup and expected result rather than assuming it matches the first. If the setup and expectation conflict, flag the conflict.

## 16 · What is a transaction party?
- What is a party, what is a transaction party, and how are both different from an account-level party relationship?
- What party roles are supported here? When someone assigns or changes a transaction party, what changes in business terms, in stored data, and in downstream behavior?

## 17 · What does inventory mean here?
- What is inventory, and how does it differ from a transaction or position? What do the Register-style views for transactions, exceptions and inventory represent? Are they scoped by account, trade, or both?
- Why should the previous receiving account stop having inventory after the change? Is this an account unlink or a transaction-party reassignment? What actually stops counting?
- Which economics should recalculate, and why is zero expected? Is it only OTE, or are fees, commissions and expenses involved? Prove or rule out each.
- Is this actually a master/sub-account hierarchy, or did I carry the wrong analogy over from the first test?

## 18 · Why should the new receiving account reflect both transactions?
- Verify the mental model: changing a relationship changes which records count, which can trigger recalculation. Which operations are genuinely links or unlinks, and which are updates at transaction level?
- Which fields or relationship records prove the connection? Where are the rules implemented, and when were they introduced if approved history establishes that?
- Why does the business need this rule in futures? Does it have to work this way? What do reporting, risk, compliance or other confirmed consumers actually do with the result?
- Explain the business reason in plain English first, then show the evidence in code. Distinguish real consumers from plausible ones.

## 19 · What is an entity-level change, and what is a bust?
- What relationship levels exist, and what features separate them? How do levels differ from types and roles?
- What do bust and unbust mean in this specific application? Who or what initiates each, and for what reasons?
- Is this an internal removal or restoration, an exchange notification, a clearing change, or something else? Which is actually demonstrated here?
- What exactly is "related master" in this context, and which piece of economics should recalculate after the position changes?

## 20 · When should OTE actually become zero?
- Does it go to zero because all positions stopped counting, or because of some special rule? What if one position remains or another position was entered independently?
- Trace the example from entry to original and clone to removal. Is the displayed inventory wrong, is inventory right and the calculated number stale, or are both wrong?
- Is the receiving account a top-level roll-up or simply playing a role on a transaction? Verify rather than assume.

## 21 · What do the UI and the current-date record show?
- Where are the exact UI surfaces, and what is each showing? Why is a figure in the account header rather than only in a dialog?
- Are the account and entity values the same stored result, different projections, or separately derived? What feeds each? Are there separate topics or a join, and where does the code prove that?
- What does a current-date record mean here: calendar date, business date, settlement date, or another key? Can the user look up a past state?
- Where do the two paths converge or diverge, and why could both display the same incorrect number? Point to the backend and frontend places to inspect.

## 22 · Why does the add path work?
- What makes adding a link or position trigger the correct recalculation? Which handler or event proves it?
- Which parts of the earlier questions about relationship types, business need, and downstream effects does this answer, and which stay open? Compare addition and removal without assuming they are symmetric.

## 23 · Follow the removal verb all the way through
- Who or what removes positions: an Operations action, new trade, backend rule, relationship update, or something else? Which applies here? What other verbs act on the same records?
- What is the actual entry point? Do not assume there is a dedicated endpoint. Starting there, walk each function or event in order: what it does, why it exists, what it changes, and who needs the result.
- Distinguish account and position events. Does removal recalculate OTE, margin, risk, compliance or reports? Which consumers do something, and which do not?
- Explain the timing: database write, search indexing, event publication and frontend refresh, including delays or async behavior. Which screens change? What evidence shows all of that and what is unknown?
- Explain the sequence like a recipe, one action and one reason at a time, then give the real source references.

## 24 · Why have two kinds of clones at all?
- Compare an entity-level relationship with a transaction-level relationship. Why would the business need both, what triggers each, and why is each organized at that level?
- Start from the bank or crypto account I understand. Explain which books or records change behind the scenes, where money or exposure is reflected, and how updates travel through the system. Point out exactly where the everyday analogy breaks.
- Put the two paths side by side. Where do they share behavior, where do they diverge, and what should I inspect myself to prove it?
