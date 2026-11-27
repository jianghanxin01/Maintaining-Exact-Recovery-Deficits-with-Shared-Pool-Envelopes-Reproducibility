# Maintaining Exact Recovery Deficits in Shared Backup Pools

This repository accompanies *Maintaining Exact Recovery Deficits in Shared Backup Pools*.
The original C++17 benchmark package was created under the earlier manuscript title,
*Maintaining Exact Recovery Deficits with Shared-Pool Envelopes*. It contains the
controller implementations, benchmark inputs, saved measurements and analysis tools.
The Python checks below reproduce the reserve-sizing results in the revised paper.

Authors: **Zehui Shao, Hanxin Jiang, Zhihua Chen, Jiafu Wan, Enqiang Zhu**.  
Corresponding author: **Enqiang Zhu**, <zhuenqiang@gzhu.edu.cn>.

## Reproduce the reserve-sizing results (v1.1.0)

Use Python 3 from the repository root. The scripts use only the standard library.
The 20 original workload files needed for this analysis are included in
`verification/workloads/`. The reserve checks run independently of the full benchmark ZIP.

```powershell
python check_capacity_response.py
python verification/reserve_audit.py
python verification/reserve_audit.py --workloads verification/workloads
```

| Check | Expected result |
| --- | --- |
| Capacity-response formula versus maximum matching on individual slots | 497,664 exact comparisons pass. |
| Decisions from the compact terminal states | The computed rows agree with all 20 rows in `verification/reserve_results.csv`. The verifier performs 15,626 fresh maximum-flow checks. |
| Replay from the original workload files | All 50 updates per workload are replayed. The file hashes and reconstructed states match `verification/reserve_states.json`, and the same per-seed results are obtained. |

Each row corresponds to one configuration with 16 alternative single-domain outages.
Of 320 configuration–outage pairs, 318 initially had a positive deficit. A reserve
outside all modeled domains could cover all outages for all 192 tested
configuration–mask pairs. At existing sites, 16 of 2,137 configuration–mask–owner
candidates could do so, in two configurations. Machine attributes and task predicates
supply eligibility; recovery demands and pool ownership are simulated.

### Input provenance

The inputs are the 20 `observed_p1024_fill100_` workloads for seeds 0 through 19
from `reproducibility/results/formal/observed_round0/workloads/` in the original
[benchmark package at v1.0.2](https://github.com/jianghanxin01/Maintaining-Exact-Recovery-Deficits-with-Shared-Pool-Envelopes-Reproducibility/blob/v1.0.2/Reproduction%20Package.zip).
Their SHA-256 values match the corresponding entries in its `ARTIFACT_SHA256.csv`.
To check against your own extracted copy of the original package, give its
`observed_round0/workloads` directory to `--workloads`. Use `--csv output.csv`
to export a new results table. The source URLs and attribution for Google ClusterData
are in [SOURCES.json](verification/SOURCES.json) and [ATTRIBUTION.txt](verification/ATTRIBUTION.txt).

## Download the original C++ benchmark package

The [project repository](https://github.com/jianghanxin01/Maintaining-Exact-Recovery-Deficits-with-Shared-Pool-Envelopes-Reproducibility)
stores `Reproduction Package.zip` with Git LFS. If you already have the full
ZIP, skip to the extraction step below.

Install [Git](https://git-scm.com/downloads) and [Git LFS](https://git-lfs.com/).
In PowerShell, open the directory where you want to save the download and run:

```powershell
git lfs install
git clone https://github.com/jianghanxin01/Maintaining-Exact-Recovery-Deficits-with-Shared-Pool-Envelopes-Reproducibility.git artifact-download
cd artifact-download
git lfs pull
```

If you already cloned the repository, run `git lfs install` and `git lfs pull`
inside that clone. If the large-file transfer stops, rerun `git lfs pull` there.
A small file beginning with `version https://git-lfs.github.com/spec/v1` is a
pointer. The pull downloads the ZIP it refers to.

### Extract and check the files

From the directory containing `Reproduction Package.zip`, run the commands below.
If you already extracted the package, run the last command in the folder
containing `verify_artifact.ps1`.

```powershell
Expand-Archive -LiteralPath '.\Reproduction Package.zip' -DestinationPath '.\artifact'
Set-Location '.\artifact\reproducibility'
.\verify_artifact.ps1
```

The script checks the SHA-256 digest of every file listed in `ARTIFACT_SHA256.csv`.
On success it reports `Verified 1371 published payload files.`

## Inspect the data and results

| Directory in the extracted package | Contents |
| --- | --- |
| `data/` | Four compressed Google ClusterData trace inputs, derived inputs, and two small examples. Source URLs and checksums are in `data/SOURCES.json`. Attribution and CC BY 4.0 terms for the Google data are in `data/ATTRIBUTION.txt`. |
| `results/formal/` | Saved benchmark runs and the workloads used in each round. |
| `results/summary_E/` and `results/summary_G/` | Reference summary CSVs, including seed medians and paired ratios. Open these directly to inspect the measured results. |
| `results/stability/` and `results/diagnostics/` | Timing stability checks and diagnostic outputs. |
| `cpp/` | Algorithms, workload generators, validators, tests, and statistics programs. |

## Quick check on Windows

Open PowerShell in an x64 MSVC developer environment with CMake and CTest available.
Run these commands from the extracted `reproducibility` directory. The trace
inputs can remain compressed for this check.

```powershell
cmake -S . -B build -G "NMake Makefiles" -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure
$bin = if (Test-Path 'build/Release/recovery_bench.exe') { 'build/Release' } else { 'build' }
& "$bin/recovery_bench.exe" bench --filter shared_w2_h4 --seeds 1 --repeats 1 --round 0 --out reproduced/smoke
& "$bin/summarize.exe" --out reproduced/smoke_summary --reference G reproduced/smoke/runs.csv
& "$bin/recovery_bench.exe" validate --input data/envelope_example.txt --method G
```

Expect 7/7 tests to pass, nine timed runs for one workload in the smoke
report, and `PASS 11 checks` for the example. Use fresh output directories
when repeating a run.

## Recompute summaries from saved measurements

After building the programs, run:

```powershell
.\summarize_formal.ps1
.\run_stability.ps1 -Mode summary -ResultsDir results/stability -OutDir reproduced/stability_summary
.\summarize_stability_reference.ps1
```

Compare the CSVs in `reproduced/summaries/summary_E/` and
`reproduced/summaries/summary_G/` with the corresponding directories in
`results/`. For example, the following check on the E summary should return
`True`:

```powershell
(Get-FileHash reproduced/summaries/summary_E/summary.csv).Hash -eq (Get-FileHash results/summary_E/summary.csv).Hash
```

## Rerun the primary experiments

```powershell
.\unpack_data.ps1
.\run_formal.ps1
.\summarize_formal.ps1 -InputsDir reproduced/formal -OutDir reproduced/formal_summaries
```

Expanding the trace inputs uses about 1.27 GB of additional disk space.
The primary runs took about 51 minutes on the authors' test machine, excluding
preparation. New results are written under `reproduced/`.

The authors' code is provided without a standalone software license.
