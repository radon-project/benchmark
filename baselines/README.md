# Baselines Directory

This directory stores saved benchmark baselines for version comparison.

## File Format

Each baseline is stored as a JSON file named `<baseline-name>.json`:

```json
{
  "baseline_name": "radon-v0.1.0",
  "created_at": "2026-05-01T12:00:00",
  "runtimes": {
    "radon": { "version": "0.1.0", "git_commit": "abc1234" },
    "python": { "version": "3.13.12" },
    "go": { "version": "1.25.3" }
  },
  "scenarios": {
    "simple_sum": {
      "radon": { "mean_ms": 500.0, "stddev_ms": 50.0 },
      "python": { "mean_ms": 100.0, "stddev_ms": 10.0 },
      "go": { "mean_ms": 20.0, "stddev_ms": 2.0 }
    }
  },
  "ratios": {
    "radon_vs_python": 5.0,
    "go_vs_python": 0.2
  }
}
```

## Usage

```bash
# Save current run as baseline
python runner/main.py --profile standard --baseline radon-v0.1.0

# List all baselines
python runner/main.py --list-baselines

# Compare against a baseline
python runner/main.py --profile standard --compare radon-v0.0.1

# Diff two baselines
python runner/main.py --diff radon-v0.0.1 radon-v0.1.0

# Delete a baseline
python runner/main.py --delete-baseline radon-v0.0.1
```
