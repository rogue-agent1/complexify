# complexify

Python code complexity analyzer. Zero dependencies.

## Usage

```bash
# Analyze a file or directory
python3 complexify.py ./src

# Show only complex functions (CC >= 10)
python3 complexify.py ./src --threshold 10

# Top 10 most complex
python3 complexify.py ./src --top 10 --sort complexity

# Sort by cognitive complexity
python3 complexify.py ./src --sort cognitive

# JSON output
python3 complexify.py ./src --json
```

## Metrics

- **Cyclomatic Complexity (CC)** — number of independent paths through code
- **Cognitive Complexity** — like CC but penalizes nesting depth
- **Function Length** — lines of code
- **Max Nesting Depth** — deepest nesting level
- **Grade** — A (≤5), B (≤10), C (≤20), D (≤50), F (>50)

## Philosophy

One file. Zero deps. Does one thing well.
