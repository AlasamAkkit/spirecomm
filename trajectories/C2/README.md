# C2 trajectory archive

This directory consolidates the complete generated `run_NN_trajectory_v2.txt` reports for completed C2 runs (Ironclad). It is a publication copy, not the agent's live working directory. The reports include the recorded outcome, build, strategic decisions, combat summary, final combat details and data limitations. They are not the exhaustive raw action/state logs.

## Coverage through Run 80

The archive contains one report per run, 01–80. Runs 64–69 complete the historical series. Runs 70–80 cover the [first 11 decision-neutral games](../../spirecomm/docs/RUNS_70_80_A10_EVALUATION.md). The filename suffix `trajectory_v2` identifies the report format and predates controller v2. Gameplay completion alone does not establish review finalization.

## Initial backfill

Runs 01–35 were copied without modification from `spirecomm/runs/C2_continual_through_run35_pre_v1_3_1/condition_c2_outputs/`; Run 38 was copied from `spirecomm/runs/C2_through_run38_pre_A10/`. Their Git blob IDs are unchanged. The initial backfill did not include later runs. A subsequent game-machine upload completed the archive through Run 63. Existing frozen snapshots remain intact.

## Add completed runs from the local checkout

Run these PowerShell commands from the repository root after a run has finished and its trajectory report has been generated:

```powershell
git pull --ff-only origin master

Get-ChildItem .\reflection\condition_c2_outputs\ -File |
  Where-Object { $_.Name -match '^run_\d+_trajectory_v2\.txt$' } |
  ForEach-Object {
    $destination = Join-Path .\trajectories\C2 $_.Name
    if (-not (Test-Path -LiteralPath $destination)) {
      Copy-Item -LiteralPath $_.FullName -Destination $destination
    }
  }

git add -- trajectories/C2/
git diff --cached --stat
# Inspect the staged reports for completeness and private information before publishing.
git commit -m "data(c2): archive completed trajectory reports"
git push origin master
```

Existing archive files are intentionally not overwritten. If a local report differs from its archived version, inspect both and explicitly approve any replacement. Check the archive for missing run numbers instead of assuming a continuous sequence.

Keep the original generated reports in `reflection/condition_c2_outputs/`. Raw JSON/JSONL events, state dumps, prompts, feedback reviews, memory, playbooks, secrets and checkpoints are not part of this archive. Do not copy them here. This workflow does not launch the game or change any controller or learning state.
