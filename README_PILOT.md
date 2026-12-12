# EE P 500D on-call agent

Model: **gpt-5.6-luna**, low reasoning effort. The default backend is the official OpenAI Codex Python SDK, which reuses the existing Codex ChatGPT login. The optional `openai` backend uses the standard OpenAI Responses SDK with an API key. A ChatGPT login token is never treated as a Platform API key.

## Assignment, verified from slides 55–56

Due November 17, 2026, 11:59 PM, teams of two. Submit 50 tasks with known answers/rubrics (at least 3 edge cases, 2 unanswerable), one script running agent and non-agentic baseline, a side-by-side results table, and one failure-analysis paragraph. Report accuracy, average turns, average/p95 latency and average tokens. Agent: 3 trials per task, pass@3, pass^3, and flipping tasks. Baseline: one run per task. Total: 200 evaluated runs. There is no required model size or multi-model comparison. The slide footer's “20” contradicts its explicit numbered “50”; we follow 50.

Source is preserved in `sources/week6.pdf`. Our 40 report-QA + 10 native SREGym split is a project choice, not an additional instructor requirement.

## Quick start

```sh
uv venv .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -m oncall qa --report data/example_report.txt --question 'Which release triggered the incident?'
.venv/bin/python -m oncall qa --report data/example_report.txt --question 'Which release triggered the incident?' --baseline
```

`qa` retrieves reports with list/search/read tools and can make multiple decisions. `--baseline` puts the same report directly in context and permits one model call with no tool use. All model decisions, tool inputs/outputs, latency and measured token counts are saved in the returned JSON. Model/tool failures and budget exhaustion are recorded rather than replaced by fabricated answers.

For ordinary API access: `OPENAI_API_KEY=... .venv/bin/python -m oncall --backend openai --model MODEL qa ...`. Do not put credentials in a command history; set the variable securely in your environment. Never commit authentication files.

## Evaluation

`tasks.jsonl` has 40 clearly labeled synthetic incident report QA tasks (4 edge cases and 2 unanswerable) and 10 pinned original SREGym Lite task manifests. Human dataset review is still recommended. Exact answers follow slide 56's reference-containment rule with word boundaries; short-answer format is specified. Unanswerable answers receive the four-criterion rubric judge using `scripts/judge_unanswerable.py`.

```sh
.venv/bin/python eval.py --validate
# One script supports both suites via the adapter. Native runs need the prepared host.
ONCALL_SSH_HOST=USER@CLOUDLAB_HOST .venv/bin/python eval.py \
  --agent .venv/bin/python -m oncall adapter \
  --baseline .venv/bin/python -m oncall adapter \
  --timeout 7500 --out results/full_luna
```

For faster QA-only evaluation, run the loopback model relay and then `run_qa.py` (four workers, 160 runs). Latency includes queueing/SDK overhead under that concurrency. Resume requires the same model, code and dataset. Output directories separate experiments. Older non-Luna smoke/partial data are not part of final scores.

```sh
.venv/bin/python -m oncall.relay --token-file .runtime/relay.token --model gpt-5.6-luna
.venv/bin/python run_qa.py --out results/qa_luna_v3
# Start a second relay on port 18762 for rubric/oracle judging.
.venv/bin/python -m oncall.relay --port 18762 --token-file .runtime/relay.token --model gpt-5.6-luna
.venv/bin/python scripts/judge_unanswerable.py results/qa_luna_v3/trials.jsonl --out results/qa_luna_v3/final_trials.jsonl
.venv/bin/python scripts/render_results.py results/qa_luna_v3/final_trials.jsonl
```

## SREGym Lite

Upstream version: `3c117f91cb9d4eb073faed9bc138b0e5d761e2a1`. Selected faults preserve official definitions; their presumed difficulty is based on mechanisms, not a measured official ranking. Source files and gold faults are never passed to the model.

`oncall.sregym_driver` is registered with the upstream runner, which owns deployment, fault injection, environment reset, diagnosis and mitigation grading, and cleanup. The agent uses the runner's filtered kubeconfig, constrained kubectl arguments, the conductor's status endpoint and stage submissions. An accepted HTTP submission is NOT counted as success: `scripts/native_once.py` reads the official diagnosis and mitigation oracle fields from the completed results CSV. Both must pass.

Native baseline uses one fixed cluster snapshot and one model-generated diagnosis/repair plan; its repairs execute without feedback or additional model calls. Agent and baseline use the same model and independent reset environments. This is a custom constrained SRE agent, not the upstream Codex CLI agent or a leaderboard-equivalent configuration. No model shell, arbitrary host file access or inherited MCP tools are used.

Direct attachment to an already injected benchmark:

```sh
.venv/bin/python -m oncall sregym --url http://localhost:8000 --kubeconfig /path/to/runner-provided-agent-kubeconfig
```

CloudLab experiment root: `/mnt/ssd/watchdesk`; dedicated cluster name: `eep500d`. Scripts under `scripts/` prepare the dependencies, registrations and native runner. Remote model calls use loopback-bound SSH reverse tunnels to the local relay; Codex auth.json stays local. A separate randomly generated relay access token is stored mode 0600. Both the local relay and SSH tunnel must remain running. The official judge rubric is preserved through an OpenAI-compatible bridge to Luna; same-family judge bias is a limitation, and no human calibration is claimed.

## Validation and status

Tests cover report retrieval, baseline isolation, tool errors, budget exhaustion, cluster/namespace confinement, submission-vs-success semantics and answer grading boundaries. Run `.venv/bin/python -m pytest -q` after installing pytest.

Check measured JSONL files and generated report for current completion; setup/smoke success is not a benchmark score. Incomplete evaluations are explicitly labeled partial. Never mix model versions or count infrastructure errors as successful trials.

Report QA requires a successful report read or a nonempty search result before finalization. Repeated premature answers consume the fixed eight-step budget. Exhaustion is a scored failure with its trace, turns, tokens and latency retained. QA v1 and the aborted v2 are development artifacts; v3 is the final QA evaluation. Native task policy is unchanged across these report-only changes.

After preparing both hosts and starting the two authenticated loopback relays and SSH tunnels, ` .venv/bin/python campaign.py --host1 USER@HOST1 --host2 USER@HOST2 ` runs both suites and both systems, then applies the unanswerable rubric judge and produces `report/results.txt`. It resumes only existing identical experiment directories; do not launch it concurrently with separate runners. `--collect-only` watches existing runners and performs grading/reporting when all 200 scored runs exist. The original `eval.py` is also a generic single-script adapter evaluator.

Metrics: turns are agent/baseline model decisions. QA latency includes the complete local request; native latency measures agent execution, excluding deployment and teardown but including any synchronous oracle calls inside its execution. Judge tokens are stored separately and excluded from agent token totals. Numerical answers accept equivalent digit and English-word forms; this correction is applied uniformly to all final QA outputs and original pass/fail values remain in `raw_passed`.

## Parallel CloudLab campaign

The final native schedule uses four independent, identical four-node KIND clusters: `eep500d` and `eep500d-fast` on each host. Primary runners handle sre01–03 and sre06–08; additional runners handle sre04–05 and sre09–10. The additional experiment root is `/mnt/ssd/watchdesk-fast`, with API/MCP/proxy ports 8100/10054/17443. Separate kubeconfigs, working directories, caches and results prevent trial overlap. Both roots share the model relay. Shared host/model contention means latency is operational timing, not a controlled hardware benchmark.

For a fresh primary installation, clone `https://github.com/SREGym/SREGym.git` to the primary root's `SREGym` directory, check out commit `3c117f91cb9d4eb073faed9bc138b0e5d761e2a1`, update recursive submodules, then use `scripts/setup_cloudlab.sh`. Copy this agent package and the runner helpers into the experiment root and run `configure_remote.py` there. `scripts/setup_extra_cluster.sh` creates the additional isolated cluster from that prepared primary installation. It never copies Codex authentication; only the dedicated relay token is shared between the two experiment roots.

Native jobs persist request/result/exit files remotely and a local job identifier under each result directory's `remote_jobs`. Resume the same output directory to reconnect to an existing attempt. A new experiment must use new output directories. Do not delete a job identifier or retry an interrupted trial until its remote status is checked. SSH address overrides preserve host-key checking against the original hostname.
