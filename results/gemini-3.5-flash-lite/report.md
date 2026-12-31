**Solved 7 of 10 finished runs (70%).**

| Bug | Title | Level | Result | Visible tests | Held-out tests | Steps | Requests | Input tokens | Output tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | Page count is one too high for full pages | normal | solved | pass | pass | 5 | 5 | 3,923 | 261 |
| 02 | Only the last part of a duration counts | normal | solved | pass | pass | 5 | 5 | 3,930 | 166 |
| 03 | Shopping carts share their items | normal | solved | pass | pass | 5 | 5 | 4,061 | 169 |
| 04 | Cache evicts entries that were just used | normal | not solved | pass | fail | 5 | 5 | 4,506 | 212 |
| 05 | Merging ranges loses part of a long range | normal | solved | pass | pass | 5 | 5 | 4,054 | 224 |
| 06 | Splitting a bill loses cents | normal | solved | pass | pass | 6 | 6 | 5,601 | 741 |
| 07 | One client's settings leak into the next | hard | not solved | pass | fail | 7 | 7 | 7,210 | 444 |
| 08 | Build plan lists steps in the wrong order | hard | solved | pass | pass | 12 | 12 | 18,726 | 974 |
| 09 | A rejected order still uses up stock | hard | not solved | pass | fail | 13 | 13 | 23,982 | 866 |
| 10 | Calculator groups repeated operators wrongly | hard | solved | pass | pass | 8 | 8 | 11,197 | 348 |

Usage in finished runs: 71 requests, 87,190 input tokens, 4,405 output tokens.

Setup: `gemini-3.5-flash-lite`, at most 20 steps per run, run on 2026-12-31 at commit 1028c54.
