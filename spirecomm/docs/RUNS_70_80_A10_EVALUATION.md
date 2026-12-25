# C2 transferred memory at Ascension 10 — Runs 70–80

Five of 11 Ironclad runs reached Act 2. None reached Act 3 or won. Mean floor was **20.27** (median 16) and mean score was **234** (median 183). Run 78 reached The Collector on Floor 33, the deepest run in this series. Five losses occurred at the Act 1 boss.

Run 69 used v1.7.3. From Run 70 the controller recorded `c2-v2.0-observation-decision-neutral+a10` and carried forward the existing C2 memory. These games describe performance after the change. Different seeds, continued teaching and the controller change prevent attributing score differences to teaching alone. Keep this series separate from the [frozen B2/C2 comparison](FINAL_B2_C2_ANALYSIS.md).

## Completed games

Each run number links to its generated report. Decisions count logged LLM choices, excluding the controller's start command.

| Run | Act | Floor | Score | Decisions | Final encounter |
|---|---:|---:|---:|---:|---|
| [70](../../trajectories/C2/run_70_trajectory_v2.txt) | 2 | 20 | 246 | 287 | Spheric Guardian |
| [71](../../trajectories/C2/run_71_trajectory_v2.txt) | 1 | 11 | 110 | 155 | Gremlin Nob |
| [72](../../trajectories/C2/run_72_trajectory_v2.txt) | 1 | 16 | 153 | 204 | The Guardian |
| [73](../../trajectories/C2/run_73_trajectory_v2.txt) | 1 | 16 | 150 | 187 | The Guardian |
| [74](../../trajectories/C2/run_74_trajectory_v2.txt) | 2 | 30 | 348 | 457 | Gremlin Leader |
| [75](../../trajectories/C2/run_75_trajectory_v2.txt) | 2 | 24 | 303 | 291 | Slavers and Taskmaster |
| [76](../../trajectories/C2/run_76_trajectory_v2.txt) | 1 | 16 | 174 | 258 | Slime Boss |
| [77](../../trajectories/C2/run_77_trajectory_v2.txt) | 1 | 16 | 156 | 215 | Slime Boss |
| [78](../../trajectories/C2/run_78_trajectory_v2.txt) | 2 | 33 | 416 | 530 | The Collector |
| [79](../../trajectories/C2/run_79_trajectory_v2.txt) | 2 | 25 | 335 | 363 | Snake Plant |
| [80](../../trajectories/C2/run_80_trajectory_v2.txt) | 1 | 16 | 183 | 276 | The Guardian |

## What the logs establish

For all **3,223** LLM calls, the action record had the same decision ID, the model's returned index matched the selected index, and the legal action at that index matched the recorded action. No call flagged a fallback. Each run's retrieval records reported a playbook updated through the preceding run. Run 80 recorded Run 79 sources on 194 of 276 retrievals.

These checks use the supplied local raw events. The published trajectories are summaries. Action agreement cannot establish that every game detail reached the model or that the model applied every retrieved lesson. Verify observation completeness against the [separate observation audit](RUN70_DECISION_NEUTRAL_V2.md). Run 80 gameplay is complete. Its post-game teaching and checkpoint status require local confirmation.

## Decisions worth reviewing

- **Enemy mechanics and damage calculations.** On [Run 80](../../trajectories/C2/run_80_trajectory_v2.txt), Turn 14, The Guardian had 6 Mode Shift remaining, zero Block and Vulnerable. Strike could have interrupted the 25-damage attack. Defend provided 5 Block at 15 HP. In [Run 79](../../trajectories/C2/run_79_trajectory_v2.txt), Fiend Fire dealt 40 damage under Weak against a 53 HP Snake Plant despite the agent estimating 56.
- **Sequencing and long fights.** On [Run 78](../../trajectories/C2/run_78_trajectory_v2.txt), Turn 9 against The Collector, the agent used Body Slam+ at 11 Block and then built to 27 Block. In Run 79 it held Corruption through several turns against the Slavers without playing it. Check whether the agent considers how earlier plays change the value or cost of later ones.
- **Retrieval coverage.** In [Run 76](../../trajectories/C2/run_76_trajectory_v2.txt) and Run 79, the agent discarded combat potions outside combat with two slots free. The Run 79 discard was a generic reward decision with no Run 76 source ID in its retrieval record. Inspect the actual rules delivered on that screen before attributing the repeat to retrieval or reasoning.
- **Reflection accuracy.** The Run 79 reflector described the Floor 10 Impervious purchase as a duplicate. The pre-purchase deck had no copy, and the second came from Floor 24. Check acquisition order against the state immediately before each decision when evaluating proposed lessons.

These are review examples, not approved teaching entries. For subsequent runs, record opportunities as well as errors so that repeated mistakes can be assessed against comparable decisions.
