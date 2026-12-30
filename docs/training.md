# Train the LastTag policy

LastTag ships a ten-weight dispatch policy. It enumerates feasible one- and two-bag routes, scores each route with a learned linear function, and takes its first action. After every scan, drive or handoff, it scores fresh routes from the updated dispatch board. The policy uses the public airport map, current gate assignments, deadlines, time, and custody status. A feasible handoff at the current gate uses the revision visible on that board.

The route features measure expected handoffs, duration, deadline urgency and slack, pairing savings, pickup scans, and a lower bound on when omitted bags could still reach their gates. That last estimate treats each omitted bag independently. The policy never reads the scenario seed, hidden gate changes, or another agent's plans. It can lose a shift when an unseen reroute uses up the margin in its chosen route.

## Reproduce the fit

Run from the repository root with Python 3.12. Both training and inference use the standard library. Training runs in a single process.

```bash
# Print the fit, validation results, and held-out results as JSON.
python -m scripts.train

# Regenerate lasttag/weights.py and evidence/training.json.
python -m scripts.train --write

# Iterate on training with the test cases excluded.
python -m scripts.train --skip-test
```

The cross-entropy method evaluates sampled coefficient vectors on complete episodes. Each of 32 generations evaluates 30 vectors on the same newly sampled batch of 32 scenarios per difficulty. The six highest-return vectors update the mean and standard deviation of the sampling distribution. The final vector is selected on validation by the average of `terminal score / 100 + 0.25 * passed`. The fit starts from a manually chosen linear policy and uses a fixed search seed of `20261230`.

| Difficulty | Training seeds | Validation seeds | Test seeds |
| --- | --- | --- | --- |
| Easy | 1000–1383 | 8000–8191 | 21000–21099 |
| Medium | 2000–2383 | 8300–8491 | 21000–21099 |
| Hard | 3000–3383 | 8600–8791 | 21000–21099 |

The final test set was run after freezing the configuration and coefficients. All ranges include both endpoints. The [machine-readable report](../evidence/training.json) records the coefficients, validation history, and evaluation against two controls. The initialized control uses the same action rules and route features with the initial manual weights. The zero-weight control picks the first feasible route in enumeration order under the same action rules.

## Held-out results

Each cell reports passes out of 100 episodes and mean score out of 100.

| Difficulty | Zero weights | Initialized weights | Trained weights |
| --- | ---: | ---: | ---: |
| Easy | 29 / 60.95 | 100 / 100.00 | 100 / 100.00 |
| Medium | 0 / 50.18 | 100 / 100.00 | 100 / 100.00 |
| Hard | 0 / 50.94 | 90 / 97.02 | 93 / 97.86 |

On validation, hard passes increased from 175 to 183 out of 192. On the test set, the trained policy passed 293 of 300 episodes with mean score 99.29 and zero violations. These measurements cover generated shifts from the same simulator. Judge-injected reroutes and other airports can produce different results.
