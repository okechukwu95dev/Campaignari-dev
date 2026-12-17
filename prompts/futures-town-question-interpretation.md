# Futures Town: what I think you’re asking on each line

Companion to [your spoken questions](futures-town-jira-questions.md). The headings use the same numbering. This is my interpretation of your questions, not Jira text or an answer key.

## Line 1

You need a mental picture of what an account is before the instruction can mean anything. Is it like your exchange login, a trading record, or something a firm or organization owns? You also want to understand whether detail and master are levels in the hierarchy or jobs records do in a relationship.

## Line 2

You want to connect ‘first’ back to the two accounts we just introduced, then understand what a party is and what this link actually connects. The question about using one account is asking why the business needs the relationship at all, not how to draw it in a diagram.

## Line 3

You’re asking what a futures transaction means to the business and how we represent it in data. Show an original and clone side by side: what identifies them, what dates or sources can differ, and what stays the same. Also prove whether copying an upstream trade into an application and cloning it for a business purpose are separate things.

## Line 4

You want to know whether cloning has a direction and what determines it. Does the same operation work from detail to master and back? What happens without a rule? More importantly, why does the business need another representation of the transaction instead of just a link to the first one?

## Line 5

You want the real relationship model: how many detail accounts can link to how many masters, whether repeats are allowed, and where that rule lives. Then you want to trace unlinking to the exact records and code it changes. Explain the people, things, and actions first, so the Java methods are evidence rather than the lesson itself.

## Line 6

You’re trying to separate the screen, the financial figures, and the system producing them. Explain OTE from scratch, contrast it with margin and related measures, and show which inputs and rules produce the numbers. Then trace how the account and entity views receive them and who downstream uses them. Both sets of questions belong here.

## Line 7

You want the long config name split into an action, a property and a value before interpreting it. Then ask what an economic monitor actually does, whether it is tied to these economics or an event stream, and what the clone role controls. Test your carrying-broker analogy against evidence; don’t treat it as a definition.

## Line 8

The second setting could be a correction, a different run, or an intentional change. You want to know which, whether the two values are roles of the same kind, and whether Master has the same meaning here as related master earlier. The surrounding test may settle what the line alone cannot.

## Line 9

You’re testing your mental model that firms contain organizations and organizations contain accounts. Which level are these new records on? How does the account notation represent that hierarchy, including any empty segment? You want an answer backed by the schema, not guessed from the label.

## Line 10

You want a field guide, not a flat list of types. An account may have an owner, a business role, a reporting group, and a schedule at the same time. Which labels can overlap, what makes each useful, and which names are enforced, documented team conventions, or merely test shorthand?

## Line 11

You want to follow a single transaction from creation to the people who use it. Where does manual entry happen versus a feed? Which fields are required, derived, or filled for you? Trace validation, storage, search, events, and consumers only where they actually exist, and explain how account type and economics influence each other.

## Line 12

You want to compare the second entry with the first and find out what the test is actually varying. Are the broker accounts configured differently, does that affect defaults, and is the repeated reference intentional? Margin splitting and master relationships are ideas you want confirmed or ruled out, not assumptions to build on.

## Line 13

You want to know which inputs produce OTE and whether all account types can carry it. This repeats part of the earlier economics question, but narrows it to what makes the metric applicable to a particular account or position.

## Line 14

You want to find the exact earlier action that connects the first pair. Did the setup link the accounts, or did somebody choose a role and broker on a transaction? Then explain under what conditions their economics should match and whether the result is copied or recomputed.

## Line 15

Use the same questions from the first pair here, but independently check how the second pair was actually set up. If the written setup doesn’t support the expected result, call it out rather than fixing it in the explanation.

## Line 16

You want to separate a party, a party on a transaction, and a relationship attached to an account. Which party roles exist here? When that role or party is changed, what changes about the business record and what happens as a result?

## Line 17

You want to distinguish the transaction someone entered from the position or inventory an account shows later, including what the Register lists at account versus trade level. Why is the old account expected to have no inventory? Verify whether this is an unlink or a reassignment, which metric should become zero, and whether fees or commission matter at all.

## Line 18

You’re proposing that changing a link changes what counts toward the destination’s financial figures. You want to see the actual linkage fields, the rule that recalculates the result, and why the business needs it. Trace which reporting, risk or compliance consumers really use it instead of listing hypothetical downstream impacts.

## Line 19

You want entity level and transaction level compared, and you want bust and unbust translated into actual actions. Who or what initiates them? Is this internal removal or restoration, or does an exchange or clearing system receive something? Establish that boundary before explaining the related-master case.

## Line 20

You suspect zero is expected because no eligible positions remain, not because unlinking always sets the number to zero. Show what would happen if another position remained. Distinguish stale inventory from stale OTE after correct removal, and verify rather than assuming the receiving record is a top-level roll-up.

## Line 21

You want to locate both UI surfaces and explain why the same incorrect number could show in both. What does the date on the entity record mean, can somebody look at historical state, and do account and entity values share one source or reach the UI over different paths?

## Line 22

The add case appears to work, so you want to use it as a comparison. Identify the event or rule that triggers a correct recalculation, then trace the remove case far enough to see whether it uses an equivalent trigger. This does not yet answer who needs the link or why the business has it.

## Line 23

You want a recipe for removing a position. Begin with the real trigger, then explain each function or event in terms of what it does, why that step exists, and who needs the result. Call out what writes immediately, what refreshes later, what screens change, and which metrics or downstream teams are actually affected. Don’t invent a dedicated endpoint or margin recalculation.

## Line 24

You want the two paths taught side by side, starting from bank and crypto accounts you can already picture. Explain the business reason for linking at different levels, what books or records change, where money or exposure is represented, and how the update moves through the system. Then show the verified paths so you can reason through another ticket yourself.
