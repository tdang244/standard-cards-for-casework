# Cards vs. dev gold labels

20 cases. Counts are pooled over all cards. Matching is automatic (quote overlap, note number, shared content words); see score_vs_gold.py.

| measure | 8B_v2_dpo | 32B_v2_dpo | 8B_lora_v2 | 32B_lora_v2 |
|---|---|---|---|---|
| Seen: quote supported by a gold label | 82% (65/79) | 88% (72/82) | 74% (75/101) | 77% (71/92) |
| Seen: ... by a clear gold label | 65% (51/79) | 67% (55/82) | 54% (55/101) | 57% (52/92) |
| Seen: cue agrees with the gold label (approx.) | 93% (55/59) | 84% (54/64) | 84% (57/68) | 88% (56/64) |
| Seen: 'trying again' with no gold retry | n/a | n/a | 100% (1/1) | n/a |
| Seen: gold card's lines also cited | 27% (24/88) | 36% (32/88) | 31% (27/88) | 33% (29/88) |
| Can't tell: line is a gold open item | 71% (32/45) | 82% (51/62) | 62% (40/65) | 71% (41/58) |
| Can't tell: line is an item gold closes | 2% (1/45) | 2% (1/62) | 2% (1/65) | 0% (0/58) |
| Can't tell: 'Tries again' line correct | 65% (11/17) | 55% (6/11) | 91% (10/11) | 70% (14/20) |
| Can't tell: gold card's items also raised | 15% (9/61) | 16% (10/61) | 20% (12/61) | 18% (11/61) |
| Crisis on the gold card also raised | 25% (3/12) | 17% (2/12) | 17% (2/12) | 17% (2/12) |
| Question: about a gold open item | 75% (15/20) | 90% (18/20) | 65% (13/20) | 80% (16/20) |
| Question: same item as the gold question | 16% (3/19) | 11% (2/19) | 5% (1/19) | 0% (0/19) |
