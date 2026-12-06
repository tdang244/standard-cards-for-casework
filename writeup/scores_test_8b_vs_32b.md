# Cards vs. test gold labels

40 cases. Counts are pooled over all cards. Matching is automatic (quote overlap, note number, shared content words); see score_vs_gold.py.

| measure | 8B_prompted | 8B_lora_v2 | 8B_v2_dpo | 8B_extract | 32B_prompted | 32B_lora_v2 | 32B_v2_dpo | 32B_extract |
|---|---|---|---|---|---|---|---|---|
| Seen: quote supported by a gold label | 71% (138/194) | 73% (147/201) | 75% (118/158) | 74% (97/131) | 74% (157/213) | 74% (134/182) | 79% (127/161) | 79% (119/150) |
| Seen: ... by a clear gold label | 49% (95/194) | 49% (99/201) | 52% (82/158) | 49% (64/131) | 55% (118/213) | 55% (100/182) | 65% (104/161) | 59% (89/150) |
| Seen: cue agrees with the gold label (approx.) | 66% (91/138) | 78% (99/127) | 85% (79/93) | 90% (76/84) | 69% (108/157) | 87% (103/118) | 91% (104/114) | 96% (94/98) |
| Seen: 'trying again' with no gold retry | 100% (3/3) | 78% (7/9) | 83% (5/6) | n/a | 75% (6/8) | 75% (3/4) | 75% (3/4) | 0% (0/1) |
| Seen: gold card's lines also cited | 29% (50/175) | 33% (57/175) | 24% (42/175) | 23% (41/175) | 31% (55/175) | 31% (54/175) | 30% (53/175) | 34% (60/175) |
| Can't tell: line is a gold open item | 67% (99/147) | 56% (72/129) | 75% (63/84) | 79% (49/62) | 85% (144/169) | 78% (87/112) | 77% (93/121) | 77% (63/82) |
| Can't tell: line is an item gold closes | 3% (4/147) | 0% (0/129) | 0% (0/84) | 2% (1/62) | 1% (1/169) | 1% (1/112) | 1% (1/121) | 2% (2/82) |
| Can't tell: 'Tries again' line correct | n/a | 58% (11/19) | 64% (21/33) | 68% (27/40) | 94% (16/17) | 61% (22/36) | 65% (11/17) | 78% (28/36) |
| Can't tell: gold card's items also raised | 32% (42/132) | 20% (26/132) | 19% (25/132) | 20% (27/132) | 37% (49/132) | 27% (36/132) | 30% (39/132) | 29% (38/132) |
| Crisis on the gold card also raised | 17% (4/23) | 26% (6/23) | 26% (6/23) | 26% (6/23) | 17% (4/23) | 17% (4/23) | 43% (10/23) | 43% (10/23) |
| Question: about a gold open item | 60% (24/40) | 58% (23/40) | 72% (29/40) | 85% (34/40) | 38% (15/40) | 78% (31/40) | 88% (35/40) | 75% (30/40) |
| Question: same item as the gold question | 9% (3/34) | 6% (2/34) | 6% (2/34) | 41% (14/34) | 6% (2/34) | 18% (6/34) | 24% (8/34) | 18% (6/34) |
