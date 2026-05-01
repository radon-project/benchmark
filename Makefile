# Radon Benchmark Makefile

PYTHON = python
RUNNER = runner/main.py
RESULTS_DIR = results

.PHONY: help smoke standard deep clean clean-go radon-only python-only compare-all history baseline list-baselines compare trends

help:
	@echo "Radon Benchmark Suite"
	@echo ""
	@echo "Usage: make <target>"
	@echo ""
	@echo "Benchmark Profiles:"
	@echo "  smoke        Quick sanity check (1 warmup, 3 repeats)"
	@echo "  standard     Default benchmark run (2 warmups, 10 repeats)"
	@echo "  deep         Release-quality run (5 warmups, 30 repeats)"
	@echo ""
	@echo "Runtime Selection:"
	@echo "  radon-only   Benchmark only Radon runtime"
	@echo "  python-only  Benchmark only Python runtime"
	@echo "  compare-all  Benchmark all available runtimes"
	@echo ""
	@echo "Baseline & Comparison:"
	@echo "  baseline     Save current run as baseline (requires NAME=<name>)"
	@echo "  list-baselines  List all saved baselines"
	@echo "  compare      Compare against baseline (requires BASELINE=<name>)"
	@echo "  diff         Diff two baselines (requires BASE1=<name> BASE2=<name>)"
	@echo "  trends       Show performance trends across all baselines"
	@echo ""
	@echo "Maintenance:"
	@echo "  clean        Remove all results"
	@echo "  clean-go     Remove compiled Go binaries"
	@echo "  clean-baselines  Remove all saved baselines"
	@echo ""
	@echo "Options:"
	@echo "  SCENARIOS='fib_20 simple_sum'  Run specific scenarios"
	@echo "  NAME='radon-v0.1.0'            Baseline name for saving"
	@echo "  BASELINE='radon-v0.0.1'        Baseline to compare against"
	@echo ""
	@echo "Examples:"
	@echo "  make smoke SCENARIOS='simple_sum'"
	@echo "  make standard NAME=radon-v0.1.0"
	@echo "  make compare BASELINE=radon-v0.0.1"

# Quick smoke test
smoke:
	@echo "Running smoke benchmarks..."
	$(PYTHON) $(RUNNER) --profile smoke $(if $(SCENARIOS),--scenarios $(SCENARIOS),) $(if $(NAME),--baseline $(NAME),)

# Standard benchmark run
standard:
	@echo "Running standard benchmarks..."
	$(PYTHON) $(RUNNER) --profile standard $(if $(SCENARIOS),--scenarios $(SCENARIOS),) $(if $(NAME),--baseline $(NAME),)

# Deep benchmark for releases
deep:
	@echo "Running deep benchmarks..."
	$(PYTHON) $(RUNNER) --profile deep $(if $(SCENARIOS),--scenarios $(SCENARIOS),) $(if $(NAME),--baseline $(NAME),)

# Runtime-specific targets
radon-only:
	@echo "Benchmarking Radon only..."
	$(PYTHON) $(RUNNER) --profile standard --runtimes radon $(if $(NAME),--baseline $(NAME),)

python-only:
	@echo "Benchmarking Python only..."
	$(PYTHON) $(RUNNER) --profile standard --runtimes python

compare-all:
	@echo "Benchmarking all runtimes..."
	$(PYTHON) $(RUNNER) --profile standard --runtimes radon python go $(if $(NAME),--baseline $(NAME),)

# Baseline management
baseline:
ifndef NAME
	$(error NAME is required. Usage: make baseline NAME=radon-v0.1.0)
endif
	@echo "Running benchmarks and saving as baseline: $(NAME)"
	$(PYTHON) $(RUNNER) --profile standard --baseline $(NAME)

list-baselines:
	@$(PYTHON) $(RUNNER) --list-baselines

# Comparison targets
compare:
ifndef BASELINE
	$(error BASELINE is required. Usage: make compare BASELINE=radon-v0.0.1)
endif
	@echo "Running benchmarks and comparing against: $(BASELINE)"
	$(PYTHON) $(RUNNER) --profile standard --compare $(BASELINE)

diff:
ifndef BASE1
	$(error BASE1 is required. Usage: make diff BASE1=radon-v0.0.1 BASE2=radon-v0.1.0)
endif
ifndef BASE2
	$(error BASE2 is required. Usage: make diff BASE1=radon-v0.0.1 BASE2=radon-v0.1.0)
endif
	@echo "Comparing baselines: $(BASE1) → $(BASE2)"
	$(PYTHON) $(RUNNER) --diff $(BASE1) $(BASE2)

trends:
	@$(PYTHON) $(RUNNER) --trends

# CI regression check
check-regressions:
ifndef BASELINE
	$(error BASELINE is required. Usage: make check-regressions BASELINE=radon-v0.0.1)
endif
	@echo "Checking for regressions against: $(BASELINE)"
	$(PYTHON) $(RUNNER) --check-regressions --against $(BASELINE) $(if $(THRESHOLD),--threshold $(THRESHOLD),)

# Clean targets
clean:
	@echo "Cleaning results..."
	rm -rf $(RESULTS_DIR)/latest/*
	@echo "Done."

clean-go:
	@echo "Cleaning Go binaries..."
	rm -f fixtures/go/*.exe
	rm -f fixtures/go/fib_* fixtures/go/prime_* fixtures/go/string_* fixtures/go/array_* fixtures/go/simple_*
	@echo "Done."

clean-baselines:
	@echo "Cleaning all baselines..."
	rm -f baselines/*.json
	@echo "Done."

# Save to history (legacy - now automatic)
history:
	@echo "Note: Results are now automatically saved to history after each run."
	@echo "Check results/history/ for historical runs."

# Default target
all: standard
