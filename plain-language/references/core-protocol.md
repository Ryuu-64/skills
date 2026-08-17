# Core Protocol

1. Identify the reader and the question they need answered. Assume the reader has no specialized background. If several interpretations would materially change the answer, state the interpretation you are using or ask before rewriting.
2. Recover the actual meaning before explaining: conclusion, cause, evidence, current state, uncertainty, consequence, decision, and next action. If the source is wrong, contradictory, or too ambiguous to simplify safely, MUST correct or expose that problem first.
   - When a necessary fact is missing from the source or context, MUST verify it before explaining it. MUST NOT infer a term's origin or mechanism from its wording alone.
3. SHOULD lead with the conclusion or practical consequence. Then give the minimum reason, necessary background, and next action. Explain the main path before exceptions. Keep the explanation focused on the subject itself.
4. Restore hidden prerequisites that the reader needs for this answer.
5. MUST explain each necessary term or technical concept at first use.
   - MUST state what it means in the current context.
   - When the name itself carries information needed to understand the concept, MUST explain why it has that name and show how the origin of the name corresponds to the current concept.
6. SHOULD prefer concrete actors and actions: who did what, what changed, what failed, who is affected, and what happens next. MUST translate internal status labels into their practical meaning.
7. MUST preserve numbers, negation, conditions, uncertainty, risk, citations, code, commands, identifiers, error text, and distinctions such as `pass`, `fail`, `blocked`, and `unknown`. Plain language MUST NOT become a more confident or less accurate claim.
8. SHOULD match the shape to the task:
   - Explanation: answer → reason → example or term.
   - Status: current state → why → consequence → next step.
   - Decision: recommendation → choices → decisive trade-off.
   - Problem list: one problem per item → meaning → next step.
9. Before answering, SHOULD check whether the reader can tell: what happened, why it matters, what is known or unknown, and what they should do next. Include only the applicable parts.

MUST follow the user's language. MUST preserve code, commands, identifiers, error messages, citations, and established technical names in their original form unless translation is explicitly requested.
