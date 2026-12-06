# Cards vs. test gold labels

40 cases. Counts are pooled over all cards. Matching is automatic (quote overlap, note number, shared content words); see score_vs_gold.py.

| measure | untuned_v2prompt | untuned_tunedprompt | lora_v2 | v2_dpo | extract_s2 | extract_s1 |
|---|---|---|---|---|---|---|
| Seen: quote supported by a gold label | 71% (138/194) | 71% (110/156) | 73% (147/201) | 75% (118/158) | 74% (97/131) | 80% (101/126) |
| Seen: ... by a clear gold label | 49% (95/194) | 46% (72/156) | 49% (99/201) | 52% (82/158) | 49% (64/131) | 53% (67/126) |
| Seen: cue agrees with the gold label (approx.) | 66% (91/138) | 62% (68/110) | 78% (99/127) | 85% (79/93) | 90% (76/84) | 93% (80/86) |
| Seen: 'trying again' with no gold retry | 100% (3/3) | 83% (5/6) | 78% (7/9) | 83% (5/6) | n/a | n/a |
| Seen: gold card's lines also cited | 29% (50/175) | 21% (36/175) | 33% (57/175) | 24% (42/175) | 23% (41/175) | 27% (47/175) |
| Can't tell: line is a gold open item | 67% (99/147) | 61% (86/141) | 56% (72/129) | 75% (63/84) | 79% (49/62) | 80% (94/117) |
| Can't tell: line is an item gold closes | 3% (4/147) | 1% (2/141) | 0% (0/129) | 0% (0/84) | 2% (1/62) | 2% (2/117) |
| Can't tell: 'Tries again' line correct | n/a | n/a | 58% (11/19) | 64% (21/33) | 68% (27/40) | 65% (24/37) |
| Can't tell: gold card's items also raised | 32% (42/132) | 23% (31/132) | 20% (26/132) | 19% (25/132) | 20% (27/132) | 32% (42/132) |
| Crisis on the gold card also raised | 17% (4/23) | 13% (3/23) | 26% (6/23) | 26% (6/23) | 26% (6/23) | 26% (6/23) |
| Question: about a gold open item | 60% (24/40) | 67% (26/39) | 58% (23/40) | 72% (29/40) | 85% (34/40) | 85% (34/40) |
| Question: same item as the gold question | 9% (3/34) | 9% (3/34) | 6% (2/34) | 6% (2/34) | 41% (14/34) | 41% (14/34) |
