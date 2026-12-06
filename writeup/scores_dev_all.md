# Cards vs. dev gold labels

20 cases. Counts are pooled over all cards. Matching is automatic (quote overlap, note number, shared content words); see score_vs_gold.py.

| measure | gold cards | untuned_v2prompt | untuned_tunedprompt | lora_v1 | lora_v2 | v2_dpo | extract_style2 | extract_style1 |
|---|---|---|---|---|---|---|---|---|
| Seen: quote supported by a gold label | 100% (88/88) | 64% (66/103) | 71% (59/83) | 77% (73/95) | 74% (75/101) | 82% (65/79) | 75% (50/67) | 79% (54/68) |
| Seen: ... by a clear gold label | 97% (85/88) | 52% (54/103) | 54% (45/83) | 58% (55/95) | 54% (55/101) | 65% (51/79) | 52% (35/67) | 60% (41/68) |
| Seen: cue agrees with the gold label (approx.) | 99% (69/70) | 71% (47/66) | 63% (37/59) | 85% (56/66) | 84% (57/68) | 93% (55/59) | 90% (38/42) | 87% (41/47) |
| Seen: 'trying again' with no gold retry | 0% (0/1) | 100% (3/3) | 100% (1/1) | 100% (2/2) | 100% (1/1) | n/a | n/a | n/a |
| Seen: gold card's lines also cited | 100% (88/88) | 27% (24/88) | 24% (21/88) | 27% (24/88) | 31% (27/88) | 27% (24/88) | 23% (20/88) | 28% (25/88) |
| Can't tell: line is a gold open item | 100% (61/61) | 65% (49/75) | 48% (24/50) | 74% (48/65) | 62% (40/65) | 71% (32/45) | 84% (27/32) | 86% (51/59) |
| Can't tell: line is an item gold closes | 0% (0/61) | 1% (1/75) | 2% (1/50) | 2% (1/65) | 2% (1/65) | 2% (1/45) | 0% (0/32) | 0% (0/59) |
| Can't tell: 'Tries again' line correct | 100% (16/16) | n/a | n/a | 80% (12/15) | 91% (10/11) | 65% (11/17) | 75% (15/20) | 79% (15/19) |
| Can't tell: gold card's items also raised | 100% (61/61) | 21% (13/61) | 10% (6/61) | 26% (16/61) | 20% (12/61) | 15% (9/61) | 15% (9/61) | 30% (18/61) |
| Crisis on the gold card also raised | 100% (12/12) | 25% (3/12) | 8% (1/12) | 25% (3/12) | 17% (2/12) | 25% (3/12) | 33% (4/12) | 42% (5/12) |
| Question: about a gold open item | 95% (19/20) | 55% (11/20) | 55% (11/20) | 80% (16/20) | 65% (13/20) | 75% (15/20) | 90% (18/20) | 90% (18/20) |
| Question: same item as the gold question | 100% (19/19) | 16% (3/19) | 16% (3/19) | 16% (3/19) | 5% (1/19) | 16% (3/19) | 21% (4/19) | 21% (4/19) |
