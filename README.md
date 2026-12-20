# How we studied AI companionship on Reddit

> **Note on the code**  
> I simplified the original study scripts to make the main steps easier to follow and run. The full scripts are much longer and include additional details about keyword matching and how I applied the inclusion and exclusion criteria. I left out some of those details for brevity. If you need the full original code for any step, please do let me know!

Replication guide for *Relational Continuity, Privacy Boundaries, and Platform Control in Reddit Discussions of AI Companionship*. [Read the paper (PDF)](CHI_AICompanion_RedditStudy.pdf)

## Try it in two commands

Open a terminal in this folder and run with Python 3.10 or newer. The [fictional posts](example/posts.jsonl) and [completed labels](example/labels.csv) let you try the workflow without a GPU, model or extra packages.

```sh
python study.py screen example/posts.jsonl -o review.csv
python study.py analyze review.csv example/labels.csv -o summary.csv
```

Of eight posts, six pass screening, five are relevant and four pass the common filter. Open `summary.csv` to see the counts and percentages. Use fresh output filenames for each run.

## 1. Collect Reddit submissions (§§3.1–3.2)

We searched Reddit for AI companion, girlfriend, boyfriend, friend, relationship and partner terms, including ChatGPT and Claude companions. We removed duplicates, unrelated communities and those with fewer than 100 weekly visitors. We screened 551 communities and selected [57 subreddits](communities.csv) covering 44 companion-oriented communities (Tier 1) and 13 general AI communities (Tier 2). We collected **2,493,611 submissions** through [Arctic Shift](https://arctic-shift.photon-reddit.com/download-tool) from March 14, 2017 through August 20, 2026. Each submission was one observation.

**Plan for storage and processing.** This guide assumes you download submissions directly from [Arctic Shift](https://arctic-shift.photon-reddit.com/download-tool). Our download was about **11 GB**. Collecting every available submission across many communities and years provides broad coverage, but the volume depends on the communities and dates you select. Allow extra disk space for extracted files, screening results and coded data. Try a small date range first to estimate how much disk space, memory and processing time the full collection will require.

**Pull the data with [download.py](download.py).** Run these commands in a private working copy of this folder. Keep downloaded posts and generated files out of GitHub.

```sh
python download.py raw
```

The script pulls submissions from Arctic Shift for the 57 listed communities and saves one JSONL file per community. It keeps only the fields needed for screening. The default dates are March 14, 2017 through August 20, 2026 UTC. Following the collection manifest, ChatGPT, OpenAI, artificial, ArtificialInteligence, grok, Chatbots and chatbot start on November 30, 2022.

For a one-day trial, run `python download.py trial --start 2026-08-01 --end 2026-08-01`. Rerun the same command after an interruption to skip completed communities and restart unfinished ones. Use a new folder when changing dates. Wait for collection to finish before screening.

## 2. Screen posts (§3.3 and Appendix A)

```sh
python study.py screen raw/*.jsonl -o candidates.csv
```

[The screening rules](rules.py) search the combined title and body. Under Appendix A, Tier 1 retains posts with a study keyword. Posts without a keyword qualify if they contain at least five words and have no noise flair. Tier 2 requires both an AI term and a study keyword. The paper reports **432,283 candidates**.

This package keeps the first occurrence of each post ID.

## 3. Validate relevance and coding (§§3.3–3.5)

We kept first-person AI experiences involving relationships, disclosure or platform concerns. We sampled 1,059 candidates roughly evenly across communities. One reviewer labeled them and a second checked the decisions. They resolved disagreements together. We used separate tuning and holdout sets, freezing the prompt before holdout evaluation. The classifier retained **99,319 posts**.

We sampled 547 distinct relevant posts across communities in batches of about 40–50. One researcher coded each batch and another reviewed it. We recorded primary and secondary codes manually and automated only the primary code for each applicable dimension. We added a pattern after five distinct posts supported it, revisited earlier batches and stopped after six consecutive batches (300 posts) produced no new patterns. We used 382 posts for prompt tuning and 165 for held-out evaluation.

| What to decide | Guide | CSV fields |
|---|---|---|
| Does the post qualify? | [Relevance prompt](relevance.txt) | `relevant` = y or n |
| What is the strongest pattern in each applicable dimension? | [Coding prompt and 19 codes](coding.txt) | `rq1_code`, `rq2_code`, `rq3_code` |
| What was shared and how did the poster respond? | [Category names](coding.txt) | `disclosure_type`, `rq2_response_type`, `rq3_response_type` |

**Manual option.** Copy `candidates.csv` to `labels.csv`. Fill in the fields above, keeping IDs unchanged. Leave unsupported codes blank. For example, post a connects memory to the relationship, so its primary relational code is 1.3. For a small pilot, add `--limit 10` to the screening command to sample up to ten candidates per community.

**Local model setup (Appendix C).** We ran Qwen3.8-27B Q3_K_L locally with llama-server. The included client expects a local server on port 8181 with model alias `qwen`. The study used a 5,120-token context and eight concurrent relevance requests or four coding requests. This client sends one request at a time. Both prompts use temperature 0.1 with thinking disabled. Relevance uses 1,000 body characters and coding uses 2,000, with output limits of 300 and 350 tokens respectively. The prompts here come from the original scripts. Their wording differs slightly from Appendix E.

With llama-server installed, substitute the path to your GGUF file and leave this running in a separate terminal.

```sh
llama-server -m model.gguf --alias qwen --host 127.0.0.1 --port 8181 -c 5120 -np 1
```

**Validate each stage before applying it.** Save the held-out candidate rows as `holdout.csv` and the human-approved coding holdout as `eligible.csv`. Make a copy of each with human labels filled in, named `gold.csv` and `gold_eligible.csv` respectively. Preserve all columns and IDs. For the coding holdout, set `relevant` to y throughout.

```sh
python local_model.py relevance holdout.csv predicted.csv
python agreement.py gold.csv predicted.csv relevance_check
python local_model.py coding eligible.csv coded.csv
python agreement.py gold_eligible.csv coded.csv coding_check --stage coding
```

Compare Cohen’s kappa with the paper’s holdout values of .790 for relevance and .710, .711 and .722 for the three primary dimensions. Inspect the per-code metrics and confusion counts, especially for rare codes.

**Apply the frozen prompts.** The combined command screens each candidate and codes only relevant posts. Check for missing or invalid predictions before analysis. Skip this command if you completed the labels manually.

```sh
python local_model.py both candidates.csv labels.csv
```

## 4. Analyze and interpret the results (§3.6)

```sh
python study.py analyze candidates.csv labels.csv -o results.csv
```

Use the full corpus for frequencies, overlap and trends across 2017–2022, 2023–2025 and partial 2026. For community comparisons, we applied the Tier 2 rule to both groups, retaining **13,406 posts** with their existing labels. In the results, `present` uses all posts in the group as its denominator. Individual code percentages use posts coded in that dimension.

For the paper's statistical tests, install SciPy and run

```sh
python -m pip install -r requirements.txt
python inference.py candidates.csv labels.csv study
```

[The analysis script](inference.py) writes `study_tests.csv` and `study_cells.csv`. It includes chi-square tests, Cramér’s V, Benjamini–Hochberg adjustment across 27 tests, sensitivity comparisons and cross-dimensional Monte Carlo tests with 99,999 draws.

The 27 tests cover three dimension-presence comparisons, three primary-code distributions, 19 individual codes and two full-corpus response associations. Cross-dimensional tests are separate. Check the matched sample for 7,397 Tier 1 and 6,009 Tier 2 posts. The two response analyses had 5,815 and 43,026 complete pairs.

Interpret the tables alongside the 547 manually coded posts and notes. We used Communication Privacy Management theory (Table 6) to examine privacy rules, boundary coordination and disruptions. We removed identifying details and paraphrased sensitive excerpts. Findings describe posts, not individual prevalence or causal effects.

This guide covers the main workflow. Collection, human review and interpretation are manual. The scripts omit author concentration and figure generation. The original Reddit data, human labels and model weights are excluded. Exact counts depend on the archive snapshot and coding decisions.
