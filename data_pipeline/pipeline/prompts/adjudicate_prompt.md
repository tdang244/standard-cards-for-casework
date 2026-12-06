You are settling disagreements between two labellers who applied the same annotation rules to the same homeless-services case notes (NASW Standard 6: Service Planning, Implementation, and Monitoring). For each disagreement below you see two versions, X and Y. They are in random order, and either may be "no label". Decide which version the rules support, using only what the notes write.

=== ANNOTATION RULES (codebook v1.0) ===
{codebook}
=== END OF RULES ===

For each disagreement, return:
- `id`: the disagreement id;
- `choice`: "X" or "Y" for the version the rules support, or "neither" if both are wrong;
- `sure`: true only if the codebook settles it clearly (a decision test, a stated rule, or an example of the same kind). Use false when it depends on reading intent, when both readings are defensible, or when the right answer is a third version;
- `reason`: one sentence, under 30 words, naming the rule.

Judge each disagreement on its own. Do not prefer the version with more labels or fewer labels, the longer quote, or the more detailed wording; prefer the one the rules support.

=== CASE NOTES (client {client}, case {case_id}; the last note is Note {last}) ===
{notes}

=== DISAGREEMENTS ===
{units}
