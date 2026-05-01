# Trends Directory

This directory stores aggregated trend data for tracking performance over time.

## Files

### radon_history.json

Tracks Radon's performance across versions:

```json
{
  "target_runtime": "radon",
  "reference_runtime": "python",
  "versions": ["0.0.1", "0.1.0", "0.2.0"],
  "ratios": [6.0, 5.0, 4.5],
  "improvement_percent": 25.0
}
```

### gap_to_python.json

Tracks how Radon's gap to Python closes over time:

```json
{
  "versions": ["0.0.1", "0.1.0", "0.2.0"],
  "gaps": [6.0, 5.0, 4.5],
  "improvement_percent": 25.0
}
```

## Usage

```bash
# Generate/update trends from all baselines
python runner/main.py --trends

# Export trends to custom file
python runner/main.py --trends --export my-trends.json
```
