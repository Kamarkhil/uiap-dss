# UIAP-DSS Group 9 | Temporal Room Status Prediction

Group 9's Hidden Markov Model (HMM) estimates the current status of a room from noisy reports and predicts its status one timeslot ahead. It is the temporal prediction component of Agent B.

## Run on Windows

Open PowerShell in this folder. Use Python 3.11 or newer. If your installation does not expose the `py` launcher, use `python` in the first command.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
.\.venv\Scripts\python.exe main.py --request examples/predict_status.json
.\.venv\Scripts\python.exe main.py --evaluate
.\.venv\Scripts\python.exe -m pytest -q
```

On macOS/Linux, create the environment with `python3 -m venv .venv` and use `.venv/bin/python` for the remaining commands. Once dependencies are installed, the demo, tests, data generation and evaluation run offline. To regenerate the bundled sequence, run `main.py --generate` with the same interpreter.

## Workflow to learn and demonstrate

1. Read the prior, transition matrix and emission matrix in `data/group09_hmm.json`. Each row sums to one.
2. Run the example. It processes a free report, a busy report and a fault report for R101. Inspect `filtered_probabilities` for the final observed slot and `next_state_probabilities` for the following one.
3. Copy the request and change its observation list to `[]`. Predict from the initial distribution and check the resulting 54.35% availability. Then try three consecutive fault reports and watch the unavailability belief increase.
4. Break one transition row so it sums to more than one. Confirm `invalid_input` with a matrix validation message.
5. Run pytest and the baseline evaluation. Explain why the evaluation predicts each held-out state before reading that slot's report.
6. Show where Group 1 dispatches the request and where Group 10 reads availability. Use the technical report for a worked calculation and suggested demo timing.

## Integration contract

Group 1 dispatches `predict_status` to `modules.group09_temporal.run(input_data)`. The envelope contains `request_id`, `task`, `payload` and `context`. The payload requires `room_id`, `observations` (oldest to newest, consecutive equal-length slots for one room), and `transition_model` (3-by-3 nested JSON array). See the example for the complete request.

Matrix rows identify the state you start in and columns identify the destination state, both in this order: Available, Occupied, Unavailable. For emissions, the columns are ReportedFree, ReportedBusy and FaultReported. The model file supplies the prior, emission probabilities, version, and the reference transition matrix used by the demo and data generator. The request supplies the transition matrix actually used for each prediction. The result version identifies the bundled prior and emission configuration.

Check the response status before using the result. Group 10 reads `response["result"]["next_state_probabilities"]["Available"]` for the matching room and following timeslot. Keep Group 8's evidence-conditioned estimate and Group 9's temporal forecast separately labeled. Any fusion requires an agreed probabilistic model. The local compatibility test simulates the Group 10 field read. Full Scenario B requires the central repository, shared data and actual modules.

## Baseline evaluation

The seeded sequence contains 240 consecutive R101 slots. Use the first 120 hidden labels to pick a constant majority-state baseline. Compare that baseline with one-slot-ahead HMM predictions over the final 120 slots.

| Model | Accuracy | Mean multiclass Brier score (lower is better) |
| --- | ---: | ---: |
| HMM | 73.33% (88/120) | 0.4129 |
| Always Available | 25.83% (31/120) | 1.4833 |

The fixed HMM uses the same model family and parameters that generate the synthetic sequence. This controlled comparison verifies behavior under the stated assumptions. Real-room forecasting performance requires separate data and evaluation.

## GitHub handoff

For the class's shared repository, start a `group09-temporal` branch from its latest agreed main branch. Copy the Group 9 module, HMM model, observations or an agreed shared-data equivalent, tests and reports. Review the demo and example alongside Group 1 before adding them. The local `main.py` is a demo. The tests that import its helpers should be adapted to the agreed demo location before running in the merged project. Coordinate any changes to shared entry points, datasets, and dependency lists with the integration team.

For a standalone Group 9 repository, create an empty GitHub repository first. Run the following from this project folder and use your repository URL.

```powershell
git init -b main
git add .
git diff --cached --stat
git commit -m "Implement Group 9 temporal room prediction"
git remote add origin https://github.com/YOUR-ACCOUNT/YOUR-REPOSITORY.git
git push -u origin main
```

The project folder already includes a Git ignore file for local environments and caches. Complete the contribution statement with actual work before submitting.
