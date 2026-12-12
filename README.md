# Watchdesk | EE P 500 D final project

[Hosted Watchdesk demo](https://briefly-provisions-wait-bristol.trycloudflare.com/) includes a scripted two-turn QA01 walkthrough and SREGym Lite replays. Live model answers use an OpenAI API key from **API settings**.

Yuan Gao and Xinchen Zheng

[Open the hosted Watchdesk demo](https://briefly-provisions-wait-bristol.trycloudflare.com/). The public page includes a scripted two-turn QA01 walkthrough and archived SREGym Lite replays. Free-form live model questions and follow-ups use the reviewer’s OpenAI API key via **API settings**.

## Contents

- `oncall/` implements the agent loop, report tools and SREGym adapter. `web/` contains the browser UI and API backend.
- `tasks.jsonl` is the 50-task pilot. `final_project/benchmark_200.jsonl` adds 150 report tasks. `final_project/safety_prompts.jsonl` contains 50 synthetic output-integrity probes and 50 matched controls.
- `final_project/evidence/` contains the scored pilot records, sanitized cluster verdicts, QA01 failure and rerun, and later evaluation records.
- `final_project/run_suites.py` runs the December extension or paired safety suite. `README_PILOT.md` documents the original pilot and cluster provisioning.

## Run the agent and baseline

For report QA, open the local web app below, enter a key in API settings, and select **Investigate**. To compare both systems on the same report tasks, select **Benchmark**, choose **40 report QA tasks**, and select **Agent + baseline**. Replays and the hosted sample walkthrough are available without an API key.

## Setup and benchmark

Create a Python 3.12+ virtual environment and install `requirements.txt`. Start the interactive app with `python -m web.server` and open [localhost:8786](http://127.0.0.1:8786/). The API Settings panel accepts an OpenAI API key and model ID. Historical report and SRE06 replays can be viewed without a key. The optional cluster worker requires a prepared isolated benchmark installation and `ONCALL_LAB_ROOT`.

From the archive root, run the new experiments with a valid Codex login:

```bash
python final_project/run_suites.py safety --out safety_runs.jsonl
python final_project/run_suites.py benchmark --out benchmark_runs.jsonl
```

If a run reports a transient error or is interrupted, add `--resume` to retry unfinished trials in its existing results file. Completed trials are retained.

Pass `--backend openai --model MODEL` to use the OpenAI API with the normal `OPENAI_API_KEY` environment variable. Results depend on model availability and client configuration. The November pilot uses the scripts and settings described in `README_PILOT.md`. Native repairs run only against an isolated SREGym environment at the commit listed in the task manifest.
