"""Main entry point for running benchmarks."""
import argparse
import json
import shutil
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from runner.orchestrator import Orchestrator
from runner.reporter import Reporter
from runner.comparator import (
    Comparator, Thresholds, results_to_baseline_format,
    VersionComparison, MatrixComparison
)


def cmd_run_benchmark(args, benchmark_dir: Path, config_dir: Path, 
                      fixtures_dir: Path) -> dict:
    """Run benchmarks and optionally save as baseline."""
    output_dir = Path(args.output_dir) if args.output_dir else benchmark_dir / "results" / "latest"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Run benchmarks
    print(f"Running benchmarks with profile: {args.profile}")
    print("=" * 50)
    
    orchestrator = Orchestrator(config_dir, fixtures_dir)
    results = orchestrator.run(
        profile_name=args.profile,
        runtimes=args.runtimes,
        scenarios=args.scenarios
    )
    
    # Generate reports
    print("\n" + "=" * 50)
    print("Generating reports...")
    
    # Load comparison data if comparing
    comparison_data = None
    if args.compare:
        baselines_dir = benchmark_dir / "baselines"
        thresholds = Thresholds.from_file(config_dir / "thresholds.json")
        comparator = Comparator(baselines_dir, thresholds)
        
        baseline = comparator.load_baseline(args.compare)
        if baseline:
            current_baseline = results_to_baseline_format(results)
            comparison_data = {
                "version_comparison": comparator.compare_versions(
                    current_baseline, baseline, "radon"
                ),
                "baseline_name": args.compare,
            }
            print(f"\n📊 Comparing against baseline: {args.compare}")
        else:
            print(f"⚠️ Warning: Baseline '{args.compare}' not found")
    
    reporter = Reporter(results, output_dir, comparison_data=comparison_data)
    reporter.write_json()
    reporter.write_markdown()
    
    # Generate chart images
    chart_paths = reporter.write_charts()
    
    if not args.no_html:
        reporter.write_html()
    
    # Auto-save to history
    history_dir = benchmark_dir / "results" / "history" / results["run_id"]
    history_dir.mkdir(parents=True, exist_ok=True)
    for f in output_dir.iterdir():
        if f.is_file() and f.name != ".gitkeep":
            shutil.copy2(f, history_dir / f.name)
    
    # Update history index.json
    history_index_path = benchmark_dir / "results" / "history" / "index.json"
    try:
        if history_index_path.exists():
            with open(history_index_path) as f:
                history_index = json.load(f)
        else:
            history_index = {"entries": []}
        
        # Add new entry (avoid duplicates)
        new_entry = {
            "id": results["run_id"],
            "label": f"{results['profile'].capitalize()} benchmark run",
            "radon_version": results["host"].get("radon_version", "-"),
            "python_version": results["host"].get("python_version", "-").split(".")[0] + "." + results["host"].get("python_version", "-").split(".")[1] if results["host"].get("python_version") else "-",
            "go_version": results["host"].get("go_version", "-"),
            "scenarios": len(set(c["scenario_id"] for c in results["cases"]))
        }
        
        # Remove existing entry with same id if present
        history_index["entries"] = [e for e in history_index["entries"] if e["id"] != new_entry["id"]]
        history_index["entries"].append(new_entry)
        
        with open(history_index_path, "w") as f:
            json.dump(history_index, f, indent=2)
    except Exception as e:
        print(f"Warning: Could not update history index: {e}")
    
    # Save as baseline if requested
    if args.baseline:
        baselines_dir = benchmark_dir / "baselines"
        baselines_dir.mkdir(parents=True, exist_ok=True)
        
        baseline_data = results_to_baseline_format(results)
        baseline_data["baseline_name"] = args.baseline
        
        baseline_path = baselines_dir / f"{args.baseline}.json"
        with open(baseline_path, "w") as f:
            json.dump(baseline_data, f, indent=2)
        
        print(f"\n✅ Baseline saved: {baseline_path}")
    
    # Print comparison summary
    if comparison_data:
        vc = comparison_data["version_comparison"]
        print(f"\n{'='*50}")
        print(f"📊 Version Comparison: {vc.baseline_version} → {vc.current_version}")
        print(f"{'='*50}")
        
        if vc.overall_change_percent < 0:
            print(f"✅ Overall: {abs(vc.overall_change_percent):.1f}% faster")
        else:
            print(f"⚠️ Overall: {vc.overall_change_percent:.1f}% slower")
        
        print(f"\n  Regressions: {len(vc.regressions)}")
        print(f"  Warnings: {len(vc.warnings)}")
        print(f"  Improvements: {len(vc.improvements)}")
        print(f"  Stable: {len(vc.stable)}")
        
        if vc.regressions:
            print("\n🔴 Regressions:")
            for r in vc.regressions:
                print(f"   • {r.scenario_id}: {r.change_percent:+.1f}%")
    
    print(f"\nResults saved to: {output_dir}")
    print(f"  - results.json (raw data)")
    print(f"  - summary.md (markdown report)")
    if chart_paths:
        print(f"  - chart_execution_time.png")
        print(f"  - chart_performance_ratio.png")
        print(f"  - chart_overview.png")
    if not args.no_html:
        print(f"  - report.html (interactive report)")
    print(f"\nHistory saved to: {history_dir}")
    
    return results


def cmd_list_baselines(benchmark_dir: Path, config_dir: Path):
    """List all saved baselines."""
    baselines_dir = benchmark_dir / "baselines"
    thresholds = Thresholds.from_file(config_dir / "thresholds.json")
    comparator = Comparator(baselines_dir, thresholds)
    
    baselines = comparator.list_baselines()
    
    if not baselines:
        print("No baselines saved yet.")
        print(f"Save a baseline with: python runner/main.py --baseline <name>")
        return
    
    print(f"\n📦 Saved Baselines ({len(baselines)} total)")
    print("=" * 60)
    
    for bl in baselines:
        runtimes_str = ", ".join(bl.get("runtimes", []))
        commit = bl.get("git_commit", "")[:8] if bl.get("git_commit") else "-"
        print(f"\n  📌 {bl['name']}")
        print(f"     Created: {bl.get('created_at', 'unknown')[:19]}")
        print(f"     Runtimes: {runtimes_str}")
        print(f"     Scenarios: {bl.get('scenario_count', 0)}")
        print(f"     Git: {commit}")


def cmd_delete_baseline(args, benchmark_dir: Path):
    """Delete a baseline."""
    baselines_dir = benchmark_dir / "baselines"
    baseline_path = baselines_dir / f"{args.delete_baseline}.json"
    
    if not baseline_path.exists():
        print(f"❌ Baseline '{args.delete_baseline}' not found")
        return
    
    baseline_path.unlink()
    print(f"✅ Deleted baseline: {args.delete_baseline}")


def cmd_diff(args, benchmark_dir: Path, config_dir: Path):
    """Compare two saved baselines without running new benchmarks."""
    baselines_dir = benchmark_dir / "baselines"
    thresholds = Thresholds.from_file(config_dir / "thresholds.json")
    comparator = Comparator(baselines_dir, thresholds)
    
    baseline1 = comparator.load_baseline(args.diff[0])
    baseline2 = comparator.load_baseline(args.diff[1])
    
    if not baseline1:
        print(f"❌ Baseline '{args.diff[0]}' not found")
        return
    if not baseline2:
        print(f"❌ Baseline '{args.diff[1]}' not found")
        return
    
    # Compare for each runtime
    all_runtimes = set(baseline1.get("runtimes", {}).keys()) | \
                   set(baseline2.get("runtimes", {}).keys())
    
    print(f"\n📊 Diff: {args.diff[0]} → {args.diff[1]}")
    print("=" * 60)
    
    for runtime in sorted(all_runtimes):
        comparison = comparator.compare_versions(baseline2, baseline1, runtime)
        if not comparison.scenarios:
            continue
        
        print(f"\n  {runtime.upper()}: {comparison.baseline_version} → {comparison.current_version}")
        
        if comparison.overall_change_percent < 0:
            print(f"    ✅ Overall: {abs(comparison.overall_change_percent):.1f}% faster")
        else:
            print(f"    ⚠️ Overall: {comparison.overall_change_percent:.1f}% slower")
        
        print(f"\n    {'Scenario':<20} {'Before':>10} {'After':>10} {'Change':>10} {'Status':>12}")
        print(f"    {'-'*20} {'-'*10} {'-'*10} {'-'*10} {'-'*12}")
        
        status_icons = {
            "improved": "✅ Faster",
            "stable": "⚡ Stable",
            "warning": "⚠️ Watch",
            "regression": "🔴 Slower",
        }
        
        for sc in comparison.scenarios:
            icon = status_icons.get(sc.status.value, "❓")
            print(f"    {sc.scenario_id:<20} {sc.baseline_mean_ms:>8.1f}ms {sc.current_mean_ms:>8.1f}ms {sc.change_percent:>+9.1f}% {icon:>12}")


def cmd_matrix(args, benchmark_dir: Path, config_dir: Path, output_dir: Path):
    """Generate multi-version matrix comparison."""
    baselines_dir = benchmark_dir / "baselines"
    thresholds = Thresholds.from_file(config_dir / "thresholds.json")
    comparator = Comparator(baselines_dir, thresholds)
    
    matrix = comparator.compare_matrix(args.matrix)
    
    print(f"\n📊 Performance Matrix ({len(args.matrix)} versions)")
    print("=" * 70)
    
    # Print gap trends
    if matrix.gap_trends:
        for runtime, trend in matrix.gap_trends.items():
            if trend.ratios:
                print(f"\n  📈 {runtime.upper()} Gap to {trend.reference_runtime}:")
                for i, (version, ratio) in enumerate(zip(trend.versions, trend.ratios)):
                    arrow = ""
                    if i > 0:
                        prev_ratio = trend.ratios[i-1]
                        if ratio < prev_ratio:
                            arrow = " ↓"
                        elif ratio > prev_ratio:
                            arrow = " ↑"
                    print(f"      {version}: {ratio:.2f}x{arrow}")
                
                improvement = trend.improvement_percent()
                if improvement > 0:
                    print(f"    🎯 Gap closed by {improvement:.1f}%")
    
    # Save matrix JSON
    output_dir.mkdir(parents=True, exist_ok=True)
    matrix_path = output_dir / "matrix_comparison.json"
    with open(matrix_path, "w") as f:
        json.dump(matrix.to_dict(), f, indent=2)
    print(f"\n✅ Matrix saved to: {matrix_path}")


def cmd_trends(args, benchmark_dir: Path, config_dir: Path):
    """Show performance trends over saved baselines."""
    baselines_dir = benchmark_dir / "baselines"
    trends_dir = benchmark_dir / "trends"
    thresholds = Thresholds.from_file(config_dir / "thresholds.json")
    comparator = Comparator(baselines_dir, thresholds)
    
    baselines = comparator.list_baselines()
    if not baselines:
        print("No baselines saved yet. Cannot show trends.")
        return
    
    baseline_names = [bl["name"] for bl in baselines]
    matrix = comparator.compare_matrix(baseline_names)
    
    print(f"\n📈 Performance Trends ({len(baselines)} versions)")
    print("=" * 60)
    
    # Print gap trends
    for runtime, trend in matrix.gap_trends.items():
        if len(trend.ratios) < 2:
            continue
        
        print(f"\n  {runtime.upper()} vs {trend.reference_runtime}:")
        print(f"    First: {trend.ratios[0]:.2f}x slower")
        print(f"    Latest: {trend.ratios[-1]:.2f}x slower")
        
        improvement = trend.improvement_percent()
        if improvement > 0:
            print(f"    ✅ Gap closed by {improvement:.1f}%!")
        elif improvement < 0:
            print(f"    ⚠️ Gap widened by {abs(improvement):.1f}%")
        else:
            print(f"    ⚡ No significant change")
    
    # Save trends data
    if args.export:
        export_path = Path(args.export)
        with open(export_path, "w") as f:
            json.dump({
                "baselines": baseline_names,
                "gap_trends": {k: v.to_dict() for k, v in matrix.gap_trends.items()},
            }, f, indent=2)
        print(f"\n✅ Trends exported to: {export_path}")
    
    # Update trends directory
    trends_dir.mkdir(parents=True, exist_ok=True)
    
    # Save radon history
    radon_trend = matrix.gap_trends.get("radon")
    if radon_trend:
        radon_history_path = trends_dir / "radon_history.json"
        with open(radon_history_path, "w") as f:
            json.dump(radon_trend.to_dict(), f, indent=2)
        
        gap_to_python_path = trends_dir / "gap_to_python.json"
        with open(gap_to_python_path, "w") as f:
            json.dump({
                "versions": radon_trend.versions,
                "gaps": radon_trend.ratios,
                "improvement_percent": radon_trend.improvement_percent(),
            }, f, indent=2)


def cmd_check_regressions(args, benchmark_dir: Path, config_dir: Path):
    """Check if latest run has regressions (for CI)."""
    baselines_dir = benchmark_dir / "baselines"
    thresholds = Thresholds.from_file(config_dir / "thresholds.json")
    
    # Override threshold if specified
    if args.threshold:
        thresholds.warning_threshold = args.threshold
    
    comparator = Comparator(baselines_dir, thresholds)
    
    # Load latest results
    results_path = benchmark_dir / "results" / "latest" / "results.json"
    if not results_path.exists():
        print("❌ No results found. Run benchmarks first.")
        sys.exit(1)
    
    with open(results_path) as f:
        results = json.load(f)
    
    current = results_to_baseline_format(results)
    
    # Compare against specified baseline or most recent
    baseline_name = args.against if hasattr(args, 'against') and args.against else None
    if not baseline_name:
        baselines = comparator.list_baselines()
        if baselines:
            baseline_name = baselines[0]["name"]
    
    if not baseline_name:
        print("❌ No baseline to compare against.")
        sys.exit(1)
    
    baseline = comparator.load_baseline(baseline_name)
    if not baseline:
        print(f"❌ Baseline '{baseline_name}' not found")
        sys.exit(1)
    
    comparison = comparator.compare_versions(current, baseline, "radon")
    passed, messages = comparator.check_regressions(comparison)
    
    for msg in messages:
        print(msg)
    
    if passed:
        print(f"\n✅ No regressions detected (threshold: {thresholds.warning_threshold}%)")
        sys.exit(0)
    else:
        print(f"\n❌ Regressions detected (threshold: {thresholds.warning_threshold}%)")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Radon Benchmark Runner with Regression Testing",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run benchmarks
  python runner/main.py --profile standard --runtimes radon python go

  # Save as baseline
  python runner/main.py --profile standard --baseline radon-v0.1.0

  # Compare against baseline
  python runner/main.py --profile standard --compare radon-v0.0.1

  # Diff two baselines
  python runner/main.py --diff radon-v0.0.1 radon-v0.1.0

  # Show trends
  python runner/main.py --trends
"""
    )
    
    # Benchmark execution options
    parser.add_argument(
        "--profile", "-p",
        default="standard",
        choices=["smoke", "standard", "deep"],
        help="Benchmark profile (default: standard)"
    )
    parser.add_argument(
        "--runtimes", "-r",
        nargs="+",
        default=None,
        help="Runtimes to benchmark (default: all available)"
    )
    parser.add_argument(
        "--scenarios", "-s",
        nargs="+",
        default=None,
        help="Scenarios to run (default: all)"
    )
    parser.add_argument(
        "--output-dir", "-o",
        default=None,
        help="Output directory for results (default: results/latest)"
    )
    parser.add_argument(
        "--no-html",
        action="store_true",
        help="Skip HTML report generation"
    )
    
    # Baseline management
    parser.add_argument(
        "--baseline", "-b",
        metavar="NAME",
        help="Save current run as named baseline"
    )
    parser.add_argument(
        "--list-baselines",
        action="store_true",
        help="List all saved baselines"
    )
    parser.add_argument(
        "--delete-baseline",
        metavar="NAME",
        help="Delete a saved baseline"
    )
    
    # Comparison options
    parser.add_argument(
        "--compare", "-c",
        metavar="BASELINE",
        help="Compare current run against a saved baseline"
    )
    parser.add_argument(
        "--diff",
        nargs=2,
        metavar=("BASELINE1", "BASELINE2"),
        help="Compare two saved baselines without running benchmarks"
    )
    parser.add_argument(
        "--matrix",
        nargs="+",
        metavar="BASELINE",
        help="Generate multi-version matrix comparison"
    )
    
    # Trend analysis
    parser.add_argument(
        "--trends",
        action="store_true",
        help="Show performance trends across all baselines"
    )
    parser.add_argument(
        "--export",
        metavar="FILE",
        help="Export trend data to JSON file (use with --trends)"
    )
    
    # CI integration
    parser.add_argument(
        "--check-regressions",
        action="store_true",
        help="Check for regressions (for CI). Exit code 1 if regression found."
    )
    parser.add_argument(
        "--threshold",
        type=float,
        help="Regression threshold percentage (default: 15)"
    )
    parser.add_argument(
        "--against",
        metavar="BASELINE",
        help="Baseline to check regressions against (use with --check-regressions)"
    )
    
    args = parser.parse_args()
    
    # Set up paths
    benchmark_dir = Path(__file__).parent.parent
    config_dir = benchmark_dir / "config"
    fixtures_dir = benchmark_dir / "fixtures"
    output_dir = Path(args.output_dir) if args.output_dir else benchmark_dir / "results" / "latest"
    
    # Handle different commands
    if args.list_baselines:
        cmd_list_baselines(benchmark_dir, config_dir)
    elif args.delete_baseline:
        cmd_delete_baseline(args, benchmark_dir)
    elif args.diff:
        cmd_diff(args, benchmark_dir, config_dir)
    elif args.matrix:
        cmd_matrix(args, benchmark_dir, config_dir, output_dir)
    elif args.trends:
        cmd_trends(args, benchmark_dir, config_dir)
    elif args.check_regressions:
        cmd_check_regressions(args, benchmark_dir, config_dir)
    else:
        # Default: run benchmarks
        cmd_run_benchmark(args, benchmark_dir, config_dir, fixtures_dir)


if __name__ == "__main__":
    main()
