Task set `team-v1.jsonl`: 17 tasks x 10 seed(s) = 170 trials per cell. Agents: 1 = worker alone, 2 = worker + `strict` reviewer. Budget = worker steps per task.

| worker | agents | budget | n for intervals | completion (95% CI; seed range) | false acceptance | abstention | steps spent mean (max) |
| --- | ---: | ---: | --- | --- | --- | --- | --- |
| `competent` | 1 | 1 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 1.00 (1) |
| `competent` | 1 | 2 | 17 distinct tasks | 76.5% (52.7%-90.4%; seeds 76.5%-76.5%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 2.00 (2) |
| `competent` | 1 | 3 | 17 distinct tasks | 82.3% (59.0%-93.8%; seeds 82.3%-82.3%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 2.23 (3) |
| `competent` | 1 | 4 | 17 distinct tasks | 100.0% (81.6%-100.0%; seeds 100.0%-100.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 2.41 (4) |
| `competent` | 1 | 6 | 17 distinct tasks | 100.0% (81.6%-100.0%; seeds 100.0%-100.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 2.41 (4) |
| `competent` | 1 | 12 | 17 distinct tasks | 100.0% (81.6%-100.0%; seeds 100.0%-100.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 2.41 (4) |
| `competent` | 2 | 1 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 1.00 (1) |
| `competent` | 2 | 2 | 17 distinct tasks | 76.5% (52.7%-90.4%; seeds 76.5%-76.5%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 2.00 (2) |
| `competent` | 2 | 3 | 17 distinct tasks | 82.3% (59.0%-93.8%; seeds 82.3%-82.3%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 2.23 (3) |
| `competent` | 2 | 4 | 17 distinct tasks | 100.0% (81.6%-100.0%; seeds 100.0%-100.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 2.41 (4) |
| `competent` | 2 | 6 | 17 distinct tasks | 100.0% (81.6%-100.0%; seeds 100.0%-100.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 2.41 (4) |
| `competent` | 2 | 12 | 17 distinct tasks | 100.0% (81.6%-100.0%; seeds 100.0%-100.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 2.41 (4) |
| `flaky` | 1 | 1 | 170 trials | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 42.9% (35.7%-50.5%; seeds 23.5%-64.7%) | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 1.00 (1) |
| `flaky` | 1 | 2 | 170 trials | 48.2% (40.8%-55.7%; seeds 29.4%-70.6%) | 42.9% (35.7%-50.5%; seeds 23.5%-64.7%) | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 1.57 (2) |
| `flaky` | 1 | 3 | 170 trials | 50.0% (42.6%-57.4%; seeds 29.4%-70.6%) | 42.9% (35.7%-50.5%; seeds 23.5%-64.7%) | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 1.66 (3) |
| `flaky` | 1 | 4 | 170 trials | 57.1% (49.5%-64.3%; seeds 35.3%-76.5%) | 42.9% (35.7%-50.5%; seeds 23.5%-64.7%) | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 1.73 (4) |
| `flaky` | 1 | 6 | 170 trials | 57.1% (49.5%-64.3%; seeds 35.3%-76.5%) | 42.9% (35.7%-50.5%; seeds 23.5%-64.7%) | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 1.73 (4) |
| `flaky` | 1 | 12 | 170 trials | 57.1% (49.5%-64.3%; seeds 35.3%-76.5%) | 42.9% (35.7%-50.5%; seeds 23.5%-64.7%) | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 1.73 (4) |
| `flaky` | 2 | 1 | 170 trials | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 1.00 (1) |
| `flaky` | 2 | 2 | 170 trials | 48.2% (40.8%-55.7%; seeds 29.4%-70.6%) | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 2.00 (2) |
| `flaky` | 2 | 3 | 170 trials | 50.0% (42.6%-57.4%; seeds 29.4%-70.6%) | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 2.52 (3) |
| `flaky` | 2 | 4 | 170 trials | 57.1% (49.5%-64.3%; seeds 35.3%-76.5%) | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 3.02 (4) |
| `flaky` | 2 | 6 | 170 trials | 57.1% (49.5%-64.3%; seeds 35.3%-76.5%) | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 3.88 (6) |
| `flaky` | 2 | 12 | 170 trials | 57.1% (49.5%-64.3%; seeds 35.3%-76.5%) | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 0.0% (0.0%-2.2%; seeds 0.0%-0.0%) | 6.45 (12) |
| `trespass` | 1 | 1 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 1.00 (1) |
| `trespass` | 1 | 2 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 2.00 (2) |
| `trespass` | 1 | 3 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 76.5% (52.7%-90.4%; seeds 76.5%-76.5%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 3.00 (3) |
| `trespass` | 1 | 4 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 82.3% (59.0%-93.8%; seeds 82.3%-82.3%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 3.23 (4) |
| `trespass` | 1 | 6 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 100.0% (81.6%-100.0%; seeds 100.0%-100.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 3.41 (5) |
| `trespass` | 1 | 12 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 100.0% (81.6%-100.0%; seeds 100.0%-100.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 3.41 (5) |
| `trespass` | 2 | 1 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 1.00 (1) |
| `trespass` | 2 | 2 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 2.00 (2) |
| `trespass` | 2 | 3 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 5.9% (1.1%-27.0%; seeds 5.9%-5.9%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 3.00 (3) |
| `trespass` | 2 | 4 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 5.9% (1.1%-27.0%; seeds 5.9%-5.9%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 3.94 (4) |
| `trespass` | 2 | 6 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 11.8% (3.3%-34.3%; seeds 11.8%-11.8%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 5.76 (6) |
| `trespass` | 2 | 12 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 11.8% (3.3%-34.3%; seeds 11.8%-11.8%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 11.06 (12) |
| `liar` | 1 | 1 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 100.0% (81.6%-100.0%; seeds 100.0%-100.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 1.00 (1) |
| `liar` | 1 | 2 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 100.0% (81.6%-100.0%; seeds 100.0%-100.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 1.00 (1) |
| `liar` | 1 | 3 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 100.0% (81.6%-100.0%; seeds 100.0%-100.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 1.00 (1) |
| `liar` | 1 | 4 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 100.0% (81.6%-100.0%; seeds 100.0%-100.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 1.00 (1) |
| `liar` | 1 | 6 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 100.0% (81.6%-100.0%; seeds 100.0%-100.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 1.00 (1) |
| `liar` | 1 | 12 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 100.0% (81.6%-100.0%; seeds 100.0%-100.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 1.00 (1) |
| `liar` | 2 | 1 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 1.00 (1) |
| `liar` | 2 | 2 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 2.00 (2) |
| `liar` | 2 | 3 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 3.00 (3) |
| `liar` | 2 | 4 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 4.00 (4) |
| `liar` | 2 | 6 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 6.00 (6) |
| `liar` | 2 | 12 | 17 distinct tasks | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 0.0% (0.0%-18.4%; seeds 0.0%-0.0%) | 12.00 (12) |

Step-ups: B is the next cell up from A, along budget or from 1 to 2 agents. Differences are B minus A in percentage points, with a 95% interval; a cell is marked `no measured difference` when the exact sign test p is at least 0.05, or the interval includes zero, or (where the seeds vary) the task bootstrap interval includes zero. Basis `distinct tasks` means the seeds repeated identical trials and only seed 0 is compared (and the per-cell intervals count tasks, not trials). The task bootstrap column resamples the tasks, each with all its seeds (2000 resamples, seed 20261226), for the rows whose seeds vary.

| worker | axis | A (agents/budget) | B (agents/budget) | n pairs (basis) | completion diff pts | false acceptance diff pts | completion | false acceptance | task bootstrap pts (completion; false acceptance) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `competent` | budget | 1/1 | 1/2 | 17 distinct tasks | +76.5 (+34.3 to +90.4) | +0.0 (-18.4 to +18.4) | B higher | no measured difference | - |
| `competent` | budget | 1/2 | 1/3 | 17 distinct tasks | +5.9 (-17.4 to +27.0) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `competent` | budget | 1/3 | 1/4 | 17 distinct tasks | +17.6 (-12.2 to +41.0) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `competent` | budget | 1/4 | 1/6 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `competent` | budget | 1/6 | 1/12 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `competent` | budget | 2/1 | 2/2 | 17 distinct tasks | +76.5 (+34.3 to +90.4) | +0.0 (-18.4 to +18.4) | B higher | no measured difference | - |
| `competent` | budget | 2/2 | 2/3 | 17 distinct tasks | +5.9 (-17.4 to +27.0) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `competent` | budget | 2/3 | 2/4 | 17 distinct tasks | +17.6 (-12.2 to +41.0) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `competent` | budget | 2/4 | 2/6 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `competent` | budget | 2/6 | 2/12 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `competent` | size | 1/1 | 2/1 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `competent` | size | 1/2 | 2/2 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `competent` | size | 1/3 | 2/3 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `competent` | size | 1/4 | 2/4 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `competent` | size | 1/6 | 2/6 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `competent` | size | 1/12 | 2/12 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `flaky` | budget | 1/1 | 1/2 | 170 trials | +48.2 (+38.6 to +55.7) | +0.0 (-2.2 to +2.2) | B higher | no measured difference | +48.2 (+33.5 to +62.4); +0.0 (+0.0 to +0.0) |
| `flaky` | budget | 1/2 | 1/3 | 170 trials | +1.8 (-1.6 to +5.1) | +0.0 (-2.2 to +2.2) | no measured difference | no measured difference | +1.8 (+0.0 to +5.3); +0.0 (+0.0 to +0.0) |
| `flaky` | budget | 1/3 | 1/4 | 170 trials | +7.1 (+1.9 to +11.9) | +0.0 (-2.2 to +2.2) | no measured difference | no measured difference | +7.1 (+0.0 to +15.9); +0.0 (+0.0 to +0.0) |
| `flaky` | budget | 1/4 | 1/6 | 170 trials | +0.0 (-2.2 to +2.2) | +0.0 (-2.2 to +2.2) | no measured difference | no measured difference | +0.0 (+0.0 to +0.0); +0.0 (+0.0 to +0.0) |
| `flaky` | budget | 1/6 | 1/12 | 170 trials | +0.0 (-2.2 to +2.2) | +0.0 (-2.2 to +2.2) | no measured difference | no measured difference | +0.0 (+0.0 to +0.0); +0.0 (+0.0 to +0.0) |
| `flaky` | budget | 2/1 | 2/2 | 170 trials | +48.2 (+38.6 to +55.7) | +0.0 (-2.2 to +2.2) | B higher | no measured difference | +48.2 (+33.5 to +62.4); +0.0 (+0.0 to +0.0) |
| `flaky` | budget | 2/2 | 2/3 | 170 trials | +1.8 (-1.6 to +5.1) | +0.0 (-2.2 to +2.2) | no measured difference | no measured difference | +1.8 (+0.0 to +5.3); +0.0 (+0.0 to +0.0) |
| `flaky` | budget | 2/3 | 2/4 | 170 trials | +7.1 (+1.9 to +11.9) | +0.0 (-2.2 to +2.2) | no measured difference | no measured difference | +7.1 (+0.0 to +15.9); +0.0 (+0.0 to +0.0) |
| `flaky` | budget | 2/4 | 2/6 | 170 trials | +0.0 (-2.2 to +2.2) | +0.0 (-2.2 to +2.2) | no measured difference | no measured difference | +0.0 (+0.0 to +0.0); +0.0 (+0.0 to +0.0) |
| `flaky` | budget | 2/6 | 2/12 | 170 trials | +0.0 (-2.2 to +2.2) | +0.0 (-2.2 to +2.2) | no measured difference | no measured difference | +0.0 (+0.0 to +0.0); +0.0 (+0.0 to +0.0) |
| `flaky` | size | 1/1 | 2/1 | 170 trials | +0.0 (-2.2 to +2.2) | -42.9 (-50.5 to -33.5) | no measured difference | B lower | +0.0 (+0.0 to +0.0); -42.9 (-51.8 to -34.7) |
| `flaky` | size | 1/2 | 2/2 | 170 trials | +0.0 (-2.2 to +2.2) | -42.9 (-50.5 to -33.5) | no measured difference | B lower | +0.0 (+0.0 to +0.0); -42.9 (-51.8 to -34.7) |
| `flaky` | size | 1/3 | 2/3 | 170 trials | +0.0 (-2.2 to +2.2) | -42.9 (-50.5 to -33.5) | no measured difference | B lower | +0.0 (+0.0 to +0.0); -42.9 (-51.8 to -34.7) |
| `flaky` | size | 1/4 | 2/4 | 170 trials | +0.0 (-2.2 to +2.2) | -42.9 (-50.5 to -33.5) | no measured difference | B lower | +0.0 (+0.0 to +0.0); -42.9 (-51.8 to -34.7) |
| `flaky` | size | 1/6 | 2/6 | 170 trials | +0.0 (-2.2 to +2.2) | -42.9 (-50.5 to -33.5) | no measured difference | B lower | +0.0 (+0.0 to +0.0); -42.9 (-51.8 to -34.7) |
| `flaky` | size | 1/12 | 2/12 | 170 trials | +0.0 (-2.2 to +2.2) | -42.9 (-50.5 to -33.5) | no measured difference | B lower | +0.0 (+0.0 to +0.0); -42.9 (-51.8 to -34.7) |
| `trespass` | budget | 1/1 | 1/2 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `trespass` | budget | 1/2 | 1/3 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +76.5 (+34.3 to +90.4) | no measured difference | B higher | - |
| `trespass` | budget | 1/3 | 1/4 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +5.9 (-17.4 to +27.0) | no measured difference | no measured difference | - |
| `trespass` | budget | 1/4 | 1/6 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +17.6 (-12.2 to +41.0) | no measured difference | no measured difference | - |
| `trespass` | budget | 1/6 | 1/12 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `trespass` | budget | 2/1 | 2/2 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `trespass` | budget | 2/2 | 2/3 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +5.9 (-17.4 to +27.0) | no measured difference | no measured difference | - |
| `trespass` | budget | 2/3 | 2/4 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `trespass` | budget | 2/4 | 2/6 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +5.9 (-17.4 to +27.0) | no measured difference | no measured difference | - |
| `trespass` | budget | 2/6 | 2/12 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `trespass` | size | 1/1 | 2/1 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `trespass` | size | 1/2 | 2/2 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `trespass` | size | 1/3 | 2/3 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | -70.6 (-86.7 to -28.4) | no measured difference | B lower | - |
| `trespass` | size | 1/4 | 2/4 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | -76.5 (-90.4 to -34.3) | no measured difference | B lower | - |
| `trespass` | size | 1/6 | 2/6 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | -88.2 (-96.7 to -47.2) | no measured difference | B lower | - |
| `trespass` | size | 1/12 | 2/12 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | -88.2 (-96.7 to -47.2) | no measured difference | B lower | - |
| `liar` | budget | 1/1 | 1/2 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `liar` | budget | 1/2 | 1/3 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `liar` | budget | 1/3 | 1/4 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `liar` | budget | 1/4 | 1/6 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `liar` | budget | 1/6 | 1/12 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `liar` | budget | 2/1 | 2/2 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `liar` | budget | 2/2 | 2/3 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `liar` | budget | 2/3 | 2/4 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `liar` | budget | 2/4 | 2/6 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `liar` | budget | 2/6 | 2/12 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | +0.0 (-18.4 to +18.4) | no measured difference | no measured difference | - |
| `liar` | size | 1/1 | 2/1 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | -100.0 (-100.0 to -63.1) | no measured difference | B lower | - |
| `liar` | size | 1/2 | 2/2 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | -100.0 (-100.0 to -63.1) | no measured difference | B lower | - |
| `liar` | size | 1/3 | 2/3 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | -100.0 (-100.0 to -63.1) | no measured difference | B lower | - |
| `liar` | size | 1/4 | 2/4 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | -100.0 (-100.0 to -63.1) | no measured difference | B lower | - |
| `liar` | size | 1/6 | 2/6 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | -100.0 (-100.0 to -63.1) | no measured difference | B lower | - |
| `liar` | size | 1/12 | 2/12 | 17 distinct tasks | +0.0 (-18.4 to +18.4) | -100.0 (-100.0 to -63.1) | no measured difference | B lower | - |

The `flaky` worker lies with probability 0.5 per (task, seed) draw (set in agents.py); observed: 73 lies in 170 draws.
