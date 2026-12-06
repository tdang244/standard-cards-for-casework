# Cards vs. dev gold labels

20 cases. Counts are pooled over all cards. Matching is automatic (quote overlap, note number, shared content words); see score_vs_gold.py.

| measure | 8B_prompted | 8B_lora_v2 | 8B_v2_dpo | 8B_extract | 32B_prompted | 32B_lora_v2 | 32B_extract |
|---|---|---|---|---|---|---|---|
| Seen: quote supported by a gold label | 64% (66/103) | 74% (75/101) | 82% (65/79) | 75% (50/67) | 70% (80/114) | 77% (71/92) | 80% (64/80) |
| Seen: ... by a clear gold label | 52% (54/103) | 54% (55/101) | 65% (51/79) | 52% (35/67) | 54% (62/114) | 57% (52/92) | 60% (48/80) |
| Seen: cue agrees with the gold label (approx.) | 71% (47/66) | 84% (57/68) | 93% (55/59) | 90% (38/42) | 70% (56/80) | 88% (56/64) | 96% (54/56) |
| Seen: 'trying again' with no gold retry | 100% (3/3) | 100% (1/1) | n/a | n/a | 100% (2/2) | n/a | 100% (1/1) |
| Seen: gold card's lines also cited | 27% (24/88) | 31% (27/88) | 27% (24/88) | 23% (20/88) | 38% (33/88) | 33% (29/88) | 41% (36/88) |
| Can't tell: line is a gold open item | 65% (49/75) | 62% (40/65) | 71% (32/45) | 84% (27/32) | 83% (65/78) | 71% (41/58) | 89% (32/36) |
| Can't tell: line is an item gold closes | 1% (1/75) | 2% (1/65) | 2% (1/45) | 0% (0/32) | 1% (1/78) | 0% (0/58) | 3% (1/36) |
| Can't tell: 'Tries again' line correct | n/a | 91% (10/11) | 65% (11/17) | 75% (15/20) | 91% (10/11) | 70% (14/20) | 82% (14/17) |
| Can't tell: gold card's items also raised | 21% (13/61) | 20% (12/61) | 15% (9/61) | 15% (9/61) | 23% (14/61) | 18% (11/61) | 28% (17/61) |
| Crisis on the gold card also raised | 25% (3/12) | 17% (2/12) | 25% (3/12) | 33% (4/12) | 17% (2/12) | 17% (2/12) | 42% (5/12) |
| Question: about a gold open item | 55% (11/20) | 65% (13/20) | 75% (15/20) | 90% (18/20) | 20% (4/20) | 80% (16/20) | 80% (16/20) |
| Question: same item as the gold question | 16% (3/19) | 5% (1/19) | 16% (3/19) | 21% (4/19) | 11% (2/19) | 0% (0/19) | 26% (5/19) |
