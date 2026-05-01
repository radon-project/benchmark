"""Report generation for benchmark results."""
import json
from pathlib import Path
from typing import Dict, List, Optional


class Reporter:
    """Generates benchmark reports in multiple formats."""
    
    def __init__(self, results: dict, output_dir: Path, comparison_data: Optional[dict] = None):
        self.results = results
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.comparison_data = comparison_data  # Contains version_comparison, baseline_name
    
    def write_json(self) -> Path:
        """Write raw JSON results."""
        output_path = self.output_dir / "results.json"
        with open(output_path, "w") as f:
            json.dump(self.results, f, indent=2)
        return output_path
    
    def write_charts(self) -> List[Path]:
        """Generate chart images using matplotlib."""
        try:
            import matplotlib.pyplot as plt
            import matplotlib
            matplotlib.use('Agg')  # Non-interactive backend
        except ImportError:
            print("Warning: matplotlib not installed. Skipping chart generation.")
            print("Install with: pip install matplotlib")
            return []
        
        output_paths = []
        cases = self.results.get("cases", [])
        
        # Group by scenario
        by_scenario: Dict[str, Dict[str, dict]] = {}
        for case in cases:
            sid = case["scenario_id"]
            if sid not in by_scenario:
                by_scenario[sid] = {}
            by_scenario[sid][case["runtime"]] = case
        
        scenarios = list(by_scenario.keys())
        runtimes = list(set(c["runtime"] for c in cases if c.get("success")))
        
        colors = {
            "radon": "#ff6384",
            "python": "#36a2eb",
            "go": "#4bc0c0",
        }
        
        # Chart 1: Execution Time Bar Chart
        fig, ax = plt.subplots(figsize=(12, 6))
        fig.patch.set_facecolor('#1a1a2e')
        ax.set_facecolor('#1a1a2e')
        
        x = range(len(scenarios))
        width = 0.25
        multiplier = 0
        
        for runtime in runtimes:
            means = []
            errors = []
            for scenario in scenarios:
                case = by_scenario[scenario].get(runtime, {})
                if case.get("success"):
                    means.append(case.get("mean_ms", 0))
                    errors.append(case.get("stddev_ms", 0))
                else:
                    means.append(0)
                    errors.append(0)
            
            offset = width * multiplier
            bars = ax.bar([i + offset for i in x], means, width, 
                         label=runtime.capitalize(),
                         color=colors.get(runtime, "#888888"),
                         yerr=errors, capsize=3)
            multiplier += 1
        
        ax.set_xlabel('Scenario', color='white', fontsize=12)
        ax.set_ylabel('Time (ms)', color='white', fontsize=12)
        ax.set_title('Benchmark Results: Execution Time by Scenario', 
                    color='white', fontsize=14, fontweight='bold')
        ax.set_xticks([i + width * (len(runtimes) - 1) / 2 for i in x])
        ax.set_xticklabels(scenarios, rotation=15, ha='right', color='white')
        ax.tick_params(colors='white')
        ax.legend(facecolor='#2a2a4e', edgecolor='white', labelcolor='white')
        ax.spines['bottom'].set_color('white')
        ax.spines['left'].set_color('white')
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.grid(axis='y', alpha=0.3, color='white')
        
        plt.tight_layout()
        time_chart_path = self.output_dir / "chart_execution_time.png"
        plt.savefig(time_chart_path, dpi=150, facecolor='#1a1a2e', edgecolor='none')
        plt.close()
        output_paths.append(time_chart_path)
        
        # Chart 2: Performance Ratio Chart
        comparisons = self.results.get("comparisons", [])
        if comparisons:
            fig, ax = plt.subplots(figsize=(10, 6))
            fig.patch.set_facecolor('#1a1a2e')
            ax.set_facecolor('#1a1a2e')
            
            # Group by target runtime
            comp_by_target: Dict[str, List[tuple]] = {}
            for comp in comparisons:
                target = comp["target"]
                if target not in comp_by_target:
                    comp_by_target[target] = []
                comp_by_target[target].append((comp["scenario_id"], comp["ratio"]))
            
            x = range(len(scenarios))
            width = 0.35
            multiplier = 0
            
            for target, data in comp_by_target.items():
                scenario_ratios = {s: r for s, r in data}
                ratios = [scenario_ratios.get(s, 0) for s in scenarios]
                
                offset = width * multiplier
                bars = ax.bar([i + offset for i in x], ratios, width,
                             label=f'{target.capitalize()} vs Python',
                             color=colors.get(target, "#888888"))
                
                # Add value labels on bars
                for bar, ratio in zip(bars, ratios):
                    if ratio > 0:
                        ax.annotate(f'{ratio:.1f}x',
                                   xy=(bar.get_x() + bar.get_width() / 2, bar.get_height()),
                                   xytext=(0, 3), textcoords="offset points",
                                   ha='center', va='bottom', color='white', fontsize=9)
                multiplier += 1
            
            ax.axhline(y=1, color='#4bc0c0', linestyle='--', alpha=0.7, label='Baseline (1x)')
            ax.set_xlabel('Scenario', color='white', fontsize=12)
            ax.set_ylabel('Ratio (vs Python baseline)', color='white', fontsize=12)
            ax.set_title('Performance Ratio: Higher = Slower than Python', 
                        color='white', fontsize=14, fontweight='bold')
            ax.set_xticks([i + width * (len(comp_by_target) - 1) / 2 for i in x])
            ax.set_xticklabels(scenarios, rotation=15, ha='right', color='white')
            ax.tick_params(colors='white')
            ax.legend(facecolor='#2a2a4e', edgecolor='white', labelcolor='white')
            ax.spines['bottom'].set_color('white')
            ax.spines['left'].set_color('white')
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            ax.grid(axis='y', alpha=0.3, color='white')
            
            plt.tight_layout()
            ratio_chart_path = self.output_dir / "chart_performance_ratio.png"
            plt.savefig(ratio_chart_path, dpi=150, facecolor='#1a1a2e', edgecolor='none')
            plt.close()
            output_paths.append(ratio_chart_path)
        
        # Chart 3: Summary Pie/Donut for overall performance
        if comparisons:
            fig, ax = plt.subplots(figsize=(8, 8))
            fig.patch.set_facecolor('#1a1a2e')
            ax.set_facecolor('#1a1a2e')
            
            # Calculate average ratio per runtime
            runtime_avg = {}
            for comp in comparisons:
                target = comp["target"]
                if target not in runtime_avg:
                    runtime_avg[target] = []
                runtime_avg[target].append(comp["ratio"])
            
            labels = []
            sizes = []
            chart_colors = []
            
            # Python baseline = 1
            labels.append('Python (baseline)')
            sizes.append(1)
            chart_colors.append(colors.get('python', '#36a2eb'))
            
            for target, ratios in runtime_avg.items():
                avg = sum(ratios) / len(ratios)
                labels.append(f'{target.capitalize()} ({avg:.1f}x)')
                sizes.append(avg)
                chart_colors.append(colors.get(target, '#888888'))
            
            wedges, texts, autotexts = ax.pie(sizes, labels=labels, autopct='',
                                              colors=chart_colors, startangle=90,
                                              wedgeprops=dict(width=0.5))
            
            for text in texts:
                text.set_color('white')
            
            ax.set_title('Average Performance Overhead\n(relative execution time)', 
                        color='white', fontsize=14, fontweight='bold')
            
            plt.tight_layout()
            overview_chart_path = self.output_dir / "chart_overview.png"
            plt.savefig(overview_chart_path, dpi=150, facecolor='#1a1a2e', edgecolor='none')
            plt.close()
            output_paths.append(overview_chart_path)
        
        return output_paths
    
    def write_markdown(self) -> Path:
        """Write markdown summary report."""
        output_path = self.output_dir / "summary.md"
        
        lines = [
            "# Radon Benchmark Results",
            "",
            f"**Run ID:** {self.results['run_id']}",
            f"**Profile:** {self.results['profile']}",
            f"**Date:** {self.results['started_at'][:10]}",
            "",
            "## Host Information",
            "",
        ]
        
        host = self.results.get("host", {})
        lines.extend([
            f"- **OS:** {host.get('os', 'unknown')}",
            f"- **CPU:** {host.get('cpu', 'unknown')} ({host.get('cpu_count', '?')} cores)",
            f"- **Python:** {host.get('python_version', 'unknown')}",
            f"- **Git Commit:** {host.get('git_commit', 'unknown')}",
            "",
        ])
        
        # Results table
        lines.extend([
            "## Results by Scenario",
            "",
            "| Scenario | Runtime | Mean (ms) | Median (ms) | Std Dev | Min | Max | Valid |",
            "|----------|---------|-----------|-------------|---------|-----|-----|-------|",
        ])
        
        for case in self.results.get("cases", []):
            valid = "✓" if case.get("output_valid", True) and case.get("success", False) else "✗"
            if case.get("success", False):
                lines.append(
                    f"| {case['scenario_id']} | {case['runtime']} | "
                    f"{case['mean_ms']:.2f} | {case['median_ms']:.2f} | "
                    f"{case['stddev_ms']:.2f} | {case['min_ms']:.2f} | "
                    f"{case['max_ms']:.2f} | {valid} |"
                )
            else:
                error = case.get("error", "Unknown error")[:30]
                lines.append(
                    f"| {case['scenario_id']} | {case['runtime']} | "
                    f"FAILED | - | - | - | - | ✗ |"
                )
        
        # Comparisons table
        comparisons = self.results.get("comparisons", [])
        if comparisons:
            lines.extend([
                "",
                "## Performance Comparisons",
                "",
                f"*Baseline: Python*",
                "",
                "| Scenario | Target | Ratio | Interpretation | Caveats |",
                "|----------|--------|-------|----------------|---------|",
            ])
            
            for comp in comparisons:
                ratio = comp["ratio"]
                if ratio > 1:
                    interp = f"{ratio:.2f}x slower"
                elif ratio < 1:
                    interp = f"{1/ratio:.2f}x faster"
                else:
                    interp = "same"
                
                caveats = ", ".join(comp.get("caveats", [])) or "-"
                lines.append(
                    f"| {comp['scenario_id']} | {comp['target']} | "
                    f"{ratio:.2f}x | {interp} | {caveats} |"
                )
        
        # Version Comparison Section (if comparing against baseline)
        if self.comparison_data:
            vc = self.comparison_data.get("version_comparison")
            if vc:
                lines.extend([
                    "",
                    "## Version Comparison",
                    "",
                    f"**Comparing:** {vc.baseline_version} → {vc.current_version}",
                    f"**Baseline:** {self.comparison_data.get('baseline_name', 'unknown')}",
                    "",
                ])
                
                # Overall summary
                if vc.overall_change_percent < 0:
                    overall_status = f"✅ **{abs(vc.overall_change_percent):.1f}% faster overall**"
                else:
                    overall_status = f"⚠️ **{vc.overall_change_percent:.1f}% slower overall**"
                
                lines.extend([
                    overall_status,
                    "",
                    f"- Regressions: {len(vc.regressions)}",
                    f"- Warnings: {len(vc.warnings)}",
                    f"- Improvements: {len(vc.improvements)}",
                    f"- Stable: {len(vc.stable)}",
                    "",
                    "| Scenario | Before | After | Change | Status |",
                    "|----------|--------|-------|--------|--------|",
                ])
                
                status_icons = {
                    "improved": "✅ Faster",
                    "stable": "⚡ Stable",
                    "warning": "⚠️ Watch",
                    "regression": "🔴 Slower",
                }
                
                for sc in vc.scenarios:
                    status_str = status_icons.get(sc.status.value, "❓")
                    lines.append(
                        f"| {sc.scenario_id} | {sc.baseline_mean_ms:.1f}ms | "
                        f"{sc.current_mean_ms:.1f}ms | {sc.change_percent:+.1f}% | {status_str} |"
                    )
        
        lines.extend([
            "",
            "---",
            f"*Generated by Radon Benchmark Suite*",
        ])
        
        with open(output_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        
        return output_path
    
    def write_html(self) -> Path:
        """Write HTML report with interactive charts and theme support."""
        output_path = self.output_dir / "report.html"
        
        # Prepare chart data
        cases = self.results.get("cases", [])
        
        # Group by scenario
        by_scenario: Dict[str, Dict[str, dict]] = {}
        for case in cases:
            sid = case["scenario_id"]
            if sid not in by_scenario:
                by_scenario[sid] = {}
            by_scenario[sid][case["runtime"]] = case
        
        scenarios = list(by_scenario.keys())
        runtimes = list(set(c["runtime"] for c in cases))
        
        # Build chart datasets
        chart_data = []
        colors = {
            "radon": "rgba(255, 107, 107, 0.85)",
            "python": "rgba(78, 205, 196, 0.85)",
            "go": "rgba(69, 183, 209, 0.85)",
        }
        
        for runtime in runtimes:
            data = []
            for scenario in scenarios:
                case = by_scenario[scenario].get(runtime, {})
                data.append(case.get("mean_ms", 0) if case.get("success") else 0)
            
            chart_data.append({
                "label": runtime.capitalize(),
                "data": data,
                "backgroundColor": colors.get(runtime, "rgba(128, 128, 128, 0.8)"),
                "borderRadius": 6,
            })
        
        # Comparison chart data
        comparisons = self.results.get("comparisons", [])
        comp_scenarios = list(set(c["scenario_id"] for c in comparisons))
        comp_by_target: Dict[str, List[float]] = {}
        
        for comp in comparisons:
            target = comp["target"]
            if target not in comp_by_target:
                comp_by_target[target] = [0] * len(comp_scenarios)
            idx = comp_scenarios.index(comp["scenario_id"])
            comp_by_target[target][idx] = comp["ratio"]
        
        # Calculate summary stats
        successful_cases = [c for c in cases if c.get("success")]
        total_tests = len(cases)
        passed_tests = len(successful_cases)
        
        # Extract values for use in f-string
        git_commit = self.results.get('host', {}).get('git_commit', 'N/A')
        results_json = json.dumps(self.results, indent=2)
        
        html = f'''<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Radon Benchmark Results - {self.results['run_id']}</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        :root {{
            --bg-primary: #0d1117;
            --bg-secondary: #161b22;
            --bg-tertiary: #21262d;
            --bg-card: rgba(22, 27, 34, 0.8);
            --text-primary: #f0f6fc;
            --text-secondary: #8b949e;
            --text-muted: #6e7681;
            --accent-primary: #58a6ff;
            --accent-success: #3fb950;
            --accent-warning: #d29922;
            --accent-danger: #f85149;
            --accent-radon: #ff6b6b;
            --accent-python: #4ecdc4;
            --accent-go: #45b7d1;
            --border-color: rgba(240, 246, 252, 0.1);
            --shadow-sm: 0 1px 2px rgba(0, 0, 0, 0.3);
            --shadow-md: 0 4px 12px rgba(0, 0, 0, 0.4);
            --shadow-lg: 0 8px 24px rgba(0, 0, 0, 0.5);
            --gradient-primary: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            --gradient-accent: linear-gradient(135deg, #ff6b6b 0%, #4ecdc4 100%);
        }}
        
        [data-theme="light"] {{
            --bg-primary: #ffffff;
            --bg-secondary: #f6f8fa;
            --bg-tertiary: #eaeef2;
            --bg-card: rgba(255, 255, 255, 0.9);
            --text-primary: #1f2328;
            --text-secondary: #57606a;
            --text-muted: #8b949e;
            --border-color: rgba(31, 35, 40, 0.15);
            --shadow-sm: 0 1px 2px rgba(0, 0, 0, 0.1);
            --shadow-md: 0 4px 12px rgba(0, 0, 0, 0.1);
            --shadow-lg: 0 8px 24px rgba(0, 0, 0, 0.15);
        }}
        
        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }}
        
        body {{
            font-family: 'Space Grotesk', -apple-system, BlinkMacSystemFont, sans-serif;
            background: var(--bg-primary);
            color: var(--text-primary);
            min-height: 100vh;
            line-height: 1.6;
            transition: background 0.3s ease, color 0.3s ease;
        }}
        
        /* Animated background */
        .bg-pattern {{
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background: 
                radial-gradient(circle at 20% 80%, rgba(255, 107, 107, 0.05) 0%, transparent 50%),
                radial-gradient(circle at 80% 20%, rgba(78, 205, 196, 0.05) 0%, transparent 50%),
                radial-gradient(circle at 40% 40%, rgba(69, 183, 209, 0.03) 0%, transparent 50%);
            pointer-events: none;
            z-index: 0;
        }}
        
        .container {{
            max-width: 1400px;
            margin: 0 auto;
            padding: 2rem;
            position: relative;
            z-index: 1;
        }}
        
        /* Header */
        .header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 2rem;
            flex-wrap: wrap;
            gap: 1rem;
        }}
        
        .header-left h1 {{
            font-size: 2rem;
            font-weight: 700;
            background: var(--gradient-accent);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
            margin-bottom: 0.25rem;
        }}
        
        .header-left .subtitle {{
            color: var(--text-secondary);
            font-size: 0.9rem;
            font-family: 'JetBrains Mono', monospace;
        }}
        
        .header-actions {{
            display: flex;
            gap: 0.75rem;
            align-items: center;
        }}
        
        .btn {{
            display: inline-flex;
            align-items: center;
            gap: 0.5rem;
            padding: 0.5rem 1rem;
            border-radius: 8px;
            font-size: 0.875rem;
            font-weight: 500;
            cursor: pointer;
            transition: all 0.2s ease;
            border: 1px solid var(--border-color);
            background: var(--bg-secondary);
            color: var(--text-primary);
        }}
        
        .btn:hover {{
            background: var(--bg-tertiary);
            transform: translateY(-1px);
            box-shadow: var(--shadow-sm);
        }}
        
        .btn-primary {{
            background: var(--accent-primary);
            border-color: var(--accent-primary);
            color: white;
        }}
        
        .btn-primary:hover {{
            background: #4393e4;
        }}
        
        .theme-toggle {{
            width: 40px;
            height: 40px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.2rem;
            padding: 0;
        }}
        
        /* Stats Grid */
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 1rem;
            margin-bottom: 2rem;
        }}
        
        .stat-card {{
            background: var(--bg-card);
            backdrop-filter: blur(10px);
            border: 1px solid var(--border-color);
            border-radius: 12px;
            padding: 1.25rem;
            transition: all 0.3s ease;
        }}
        
        .stat-card:hover {{
            transform: translateY(-2px);
            box-shadow: var(--shadow-md);
            border-color: var(--accent-primary);
        }}
        
        .stat-card .label {{
            font-size: 0.75rem;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            color: var(--text-muted);
            margin-bottom: 0.5rem;
        }}
        
        .stat-card .value {{
            font-size: 1.5rem;
            font-weight: 600;
            color: var(--text-primary);
            font-family: 'JetBrains Mono', monospace;
        }}
        
        .stat-card .value.accent-radon {{ color: var(--accent-radon); }}
        .stat-card .value.accent-python {{ color: var(--accent-python); }}
        .stat-card .value.accent-go {{ color: var(--accent-go); }}
        .stat-card .value.accent-success {{ color: var(--accent-success); }}
        
        .stat-card .subtext {{
            font-size: 0.8rem;
            color: var(--text-secondary);
            margin-top: 0.25rem;
        }}
        
        /* Navigation Tabs */
        .nav-tabs {{
            display: flex;
            gap: 0.5rem;
            margin-bottom: 1.5rem;
            background: var(--bg-secondary);
            padding: 0.5rem;
            border-radius: 12px;
            overflow-x: auto;
        }}
        
        .nav-tab {{
            padding: 0.75rem 1.25rem;
            border-radius: 8px;
            font-size: 0.875rem;
            font-weight: 500;
            cursor: pointer;
            transition: all 0.2s ease;
            white-space: nowrap;
            background: transparent;
            border: none;
            color: var(--text-secondary);
        }}
        
        .nav-tab:hover {{
            background: var(--bg-tertiary);
            color: var(--text-primary);
        }}
        
        .nav-tab.active {{
            background: var(--accent-primary);
            color: white;
        }}
        
        /* Sections */
        .section {{
            background: var(--bg-card);
            backdrop-filter: blur(10px);
            border: 1px solid var(--border-color);
            border-radius: 16px;
            padding: 1.5rem;
            margin-bottom: 1.5rem;
            transition: all 0.3s ease;
        }}
        
        .section:hover {{
            box-shadow: var(--shadow-md);
        }}
        
        .section-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 1rem;
        }}
        
        .section-title {{
            font-size: 1.1rem;
            font-weight: 600;
            color: var(--text-primary);
            display: flex;
            align-items: center;
            gap: 0.5rem;
        }}
        
        .section-title .icon {{
            font-size: 1.2rem;
        }}
        
        /* System Info Grid */
        .system-grid {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 1.5rem;
        }}
        
        .system-section {{
            background: var(--bg-tertiary);
            border-radius: 10px;
            padding: 1rem;
        }}
        
        .system-section h4 {{
            color: var(--accent-primary);
            margin: 0 0 0.75rem 0;
            font-size: 0.8rem;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            border-bottom: 1px solid var(--border-color);
            padding-bottom: 0.5rem;
            display: flex;
            align-items: center;
            gap: 0.5rem;
        }}
        
        .system-item {{
            display: flex;
            justify-content: space-between;
            padding: 0.35rem 0;
            border-bottom: 1px solid var(--border-color);
        }}
        
        .system-item:last-child {{
            border-bottom: none;
        }}
        
        .system-label {{
            color: var(--text-muted);
            font-size: 0.8rem;
        }}
        
        .system-value {{
            color: var(--text-primary);
            font-size: 0.8rem;
            font-weight: 500;
            font-family: 'JetBrains Mono', monospace;
        }}
        
        /* Runtime Cards */
        .runtime-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 1rem;
        }}
        
        .runtime-card {{
            background: var(--bg-tertiary);
            border-radius: 10px;
            padding: 1rem;
            display: flex;
            align-items: center;
            gap: 1rem;
            transition: all 0.2s ease;
        }}
        
        .runtime-card:hover {{
            transform: scale(1.02);
        }}
        
        .runtime-card.radon {{ border-left: 3px solid var(--accent-radon); }}
        .runtime-card.python {{ border-left: 3px solid var(--accent-python); }}
        .runtime-card.go {{ border-left: 3px solid var(--accent-go); }}
        
        .runtime-icon {{
            font-size: 2rem;
        }}
        
        .runtime-info .name {{
            font-weight: 600;
            font-size: 0.95rem;
        }}
        
        .runtime-info .version {{
            font-size: 0.8rem;
            color: var(--text-secondary);
            font-family: 'JetBrains Mono', monospace;
        }}
        
        /* Chart Container */
        .chart-container {{
            position: relative;
            height: 350px;
            margin-top: 1rem;
        }}
        
        /* Overview Stats */
        .overview-stats {{
            display: flex;
            flex-direction: column;
            gap: 1rem;
        }}
        
        .overview-stat {{
            background: var(--bg-tertiary);
            border-radius: 10px;
            padding: 1rem 1.25rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        
        .overview-stat .runtime {{
            display: flex;
            align-items: center;
            gap: 0.75rem;
        }}
        
        .overview-stat .runtime-icon {{
            font-size: 1.5rem;
        }}
        
        .overview-stat .runtime-details {{
            display: flex;
            flex-direction: column;
            gap: 0.2rem;
        }}
        
        .overview-stat .runtime-name {{
            font-weight: 600;
            font-size: 1rem;
        }}
        
        .overview-stat .comparison {{
            font-size: 0.75rem;
            font-weight: 500;
        }}
        
        .overview-stat .comparison.slower {{
            color: var(--accent-danger);
        }}
        
        .overview-stat .comparison.faster {{
            color: var(--accent-success);
        }}
        
        .overview-stat .comparison.baseline {{
            color: var(--text-muted);
        }}
        
        .overview-stat .avg-time {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 1.1rem;
            font-weight: 600;
        }}
        
        .overview-stat.radon {{ border-left: 3px solid var(--accent-radon); }}
        .overview-stat.python {{ border-left: 3px solid var(--accent-python); }}
        .overview-stat.go {{ border-left: 3px solid var(--accent-go); }}
        
        .overview-stat.radon .avg-time {{ color: var(--accent-radon); }}
        .overview-stat.python .avg-time {{ color: var(--accent-python); }}
        .overview-stat.go .avg-time {{ color: var(--accent-go); }}
        
        @media (max-width: 768px) {{
            .overview-stats {{
                margin-top: 1.5rem;
            }}
        }}
        
        /* Table Styles */
        .table-wrapper {{
            overflow-x: auto;
            margin-top: 1rem;
        }}
        
        table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 0.875rem;
        }}
        
        th, td {{
            padding: 0.75rem 1rem;
            text-align: left;
            border-bottom: 1px solid var(--border-color);
        }}
        
        th {{
            background: var(--bg-tertiary);
            font-weight: 600;
            color: var(--text-secondary);
            text-transform: uppercase;
            font-size: 0.75rem;
            letter-spacing: 0.5px;
        }}
        
        tr:hover {{
            background: var(--bg-tertiary);
        }}
        
        .status-badge {{
            display: inline-flex;
            align-items: center;
            gap: 0.25rem;
            padding: 0.25rem 0.5rem;
            border-radius: 4px;
            font-size: 0.75rem;
            font-weight: 500;
        }}
        
        .status-badge.success {{
            background: rgba(63, 185, 80, 0.15);
            color: var(--accent-success);
        }}
        
        .status-badge.failure {{
            background: rgba(248, 81, 73, 0.15);
            color: var(--accent-danger);
        }}
        
        .ratio-badge {{
            display: inline-flex;
            align-items: center;
            padding: 0.25rem 0.5rem;
            border-radius: 4px;
            font-size: 0.85rem;
            font-weight: 600;
            font-family: 'JetBrains Mono', monospace;
        }}
        
        .ratio-badge.faster {{
            background: rgba(63, 185, 80, 0.15);
            color: var(--accent-success);
        }}
        
        .ratio-badge.slower {{
            background: rgba(248, 81, 73, 0.15);
            color: var(--accent-danger);
        }}
        
        .caveat-tag {{
            font-size: 0.7rem;
            background: rgba(210, 153, 34, 0.2);
            color: var(--accent-warning);
            padding: 0.15rem 0.4rem;
            border-radius: 3px;
            margin-left: 0.25rem;
        }}
        
        /* Footer */
        .footer {{
            text-align: center;
            padding: 2rem;
            color: var(--text-muted);
            font-size: 0.8rem;
        }}
        
        .footer a {{
            color: var(--accent-primary);
            text-decoration: none;
        }}
        
        /* Responsive */
        @media (max-width: 900px) {{
            .system-grid {{
                grid-template-columns: 1fr;
            }}
            .stats-grid {{
                grid-template-columns: repeat(2, 1fr);
            }}
            .header {{
                flex-direction: column;
                align-items: flex-start;
            }}
        }}
        
        @media (max-width: 600px) {{
            .container {{
                padding: 1rem;
            }}
            .stats-grid {{
                grid-template-columns: 1fr;
            }}
        }}
        
        /* Animations */
        @keyframes fadeIn {{
            from {{ opacity: 0; transform: translateY(10px); }}
            to {{ opacity: 1; transform: translateY(0); }}
        }}
        
        .section {{
            animation: fadeIn 0.4s ease-out;
        }}
        
        .section:nth-child(1) {{ animation-delay: 0.05s; }}
        .section:nth-child(2) {{ animation-delay: 0.1s; }}
        .section:nth-child(3) {{ animation-delay: 0.15s; }}
        .section:nth-child(4) {{ animation-delay: 0.2s; }}
        .section:nth-child(5) {{ animation-delay: 0.25s; }}
        
        /* Tooltip */
        [data-tooltip] {{
            position: relative;
            cursor: help;
        }}
        
        [data-tooltip]:hover::after {{
            content: attr(data-tooltip);
            position: absolute;
            bottom: 100%;
            left: 50%;
            transform: translateX(-50%);
            padding: 0.5rem 0.75rem;
            background: var(--bg-primary);
            border: 1px solid var(--border-color);
            border-radius: 6px;
            font-size: 0.75rem;
            white-space: nowrap;
            z-index: 100;
            box-shadow: var(--shadow-md);
        }}
    </style>
</head>
<body>
    <div class="bg-pattern"></div>
    <div class="container">
        <header class="header">
            <div class="header-left">
                <h1>Radon Benchmark Results</h1>
                <p class="subtitle">{self.results['run_id']} | Profile: {self.results['profile']}</p>
            </div>
            <div class="header-actions">
                <button class="btn" onclick="exportJSON()">
                    <span>📄</span> Export JSON
                </button>
                <button class="btn theme-toggle" onclick="toggleTheme()" title="Toggle theme">
                    <span id="theme-icon">🌙</span>
                </button>
            </div>
        </header>
        
        <div class="stats-grid">
            <div class="stat-card">
                <div class="label">Started</div>
                <div class="value">{self._format_timestamp(self.results.get('started_at', ''))}</div>
            </div>
            <div class="stat-card">
                <div class="label">Duration</div>
                <div class="value accent-primary">{self._calc_duration()}</div>
            </div>
            <div class="stat-card">
                <div class="label">Tests Passed</div>
                <div class="value accent-success">{passed_tests}/{total_tests}</div>
            </div>
            <div class="stat-card">
                <div class="label">Scenarios</div>
                <div class="value">{len(scenarios)}</div>
            </div>
            <div class="stat-card">
                <div class="label">Git Commit</div>
                <div class="value" style="font-size: 1rem;">{git_commit}</div>
            </div>
        </div>
        
        <div class="section">
            <div class="section-header">
                <h2 class="section-title"><span class="icon">💻</span> System Information</h2>
            </div>
            {self._generate_system_info()}
        </div>
        
        <div class="section">
            <div class="section-header">
                <h2 class="section-title"><span class="icon">⚡</span> Runtimes Tested</h2>
            </div>
            <div class="runtime-grid">
                {self._generate_runtime_cards()}
            </div>
        </div>
        
        <div class="section">
            <div class="section-header">
                <h2 class="section-title"><span class="icon">📊</span> Execution Time Comparison</h2>
            </div>
            <div class="chart-container">
                <canvas id="timeChart"></canvas>
            </div>
        </div>
        
        <div class="section">
            <div class="section-header">
                <h2 class="section-title"><span class="icon">📈</span> Performance Ratio vs Python</h2>
            </div>
            <div class="chart-container">
                <canvas id="ratioChart"></canvas>
            </div>
            <p style="color: var(--text-muted); font-size: 0.8rem; margin-top: 1rem; text-align: center;">
                Ratio &gt; 1 means slower than Python. Lower is better for performance.
            </p>
        </div>
        
        <div class="section">
            <div class="section-header">
                <h2 class="section-title"><span class="icon">🎯</span> Average Performance Overview</h2>
            </div>
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 2rem; align-items: center;">
                <div class="chart-container" style="height: 300px;">
                    <canvas id="overviewChart"></canvas>
                </div>
                <div class="overview-stats">
                    {self._generate_overview_stats()}
                </div>
            </div>
        </div>
        
        <div class="section">
            <div class="section-header">
                <h2 class="section-title"><span class="icon">📋</span> Detailed Results</h2>
            </div>
            <div class="table-wrapper">
                <table>
                    <thead>
                        <tr>
                            <th>Scenario</th>
                            <th>Runtime</th>
                            <th>Mean (ms)</th>
                            <th>Std Dev</th>
                            <th>Min</th>
                            <th>Max</th>
                            <th>Status</th>
                        </tr>
                    </thead>
                    <tbody>
                        {"".join(self._generate_table_rows())}
                    </tbody>
                </table>
            </div>
        </div>
        
        <div class="section">
            <div class="section-header">
                <h2 class="section-title"><span class="icon">🔍</span> Comparison Summary</h2>
            </div>
            <div class="table-wrapper">
                <table>
                    <thead>
                        <tr>
                            <th>Scenario</th>
                            <th>Runtime</th>
                            <th>vs Python</th>
                            <th>Interpretation</th>
                            <th>Caveats</th>
                        </tr>
                    </thead>
                    <tbody>
                        {"".join(self._generate_comparison_rows())}
                    </tbody>
                </table>
            </div>
        </div>
        
        {self._generate_version_comparison_section()}
        
        <footer class="footer">
            <p>Generated by <a href="https://radon-project.github.io/" target="_blank">Radon Benchmark Suite</a></p>
            <p style="margin-top: 0.5rem;">Run ID: {self.results['run_id']} | {self._format_timestamp(self.results.get('finished_at', ''))}</p>
        </footer>
    </div>
    
    <script>
        // Theme handling
        function toggleTheme() {{
            const html = document.documentElement;
            const currentTheme = html.getAttribute('data-theme');
            const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
            html.setAttribute('data-theme', newTheme);
            localStorage.setItem('radon-theme', newTheme);
            document.getElementById('theme-icon').textContent = newTheme === 'dark' ? '🌙' : '☀️';
            updateChartTheme(newTheme);
        }}
        
        // Load saved theme
        const savedTheme = localStorage.getItem('radon-theme') || 'dark';
        document.documentElement.setAttribute('data-theme', savedTheme);
        document.getElementById('theme-icon').textContent = savedTheme === 'dark' ? '🌙' : '☀️';
        
        // Export JSON
        function exportJSON() {{
            const data = {results_json};
            const blob = new Blob([JSON.stringify(data, null, 2)], {{ type: 'application/json' }});
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'benchmark-{self.results["run_id"]}.json';
            a.click();
            URL.revokeObjectURL(url);
        }}
        
        // Chart theme colors
        function getChartColors(theme) {{
            return {{
                text: theme === 'dark' ? '#f0f6fc' : '#1f2328',
                grid: theme === 'dark' ? 'rgba(240, 246, 252, 0.1)' : 'rgba(31, 35, 40, 0.1)',
                muted: theme === 'dark' ? '#8b949e' : '#57606a'
            }};
        }}
        
        let timeChart, ratioChart;
        
        function updateChartTheme(theme) {{
            const colors = getChartColors(theme);
            [timeChart, ratioChart].forEach(chart => {{
                if (chart) {{
                    chart.options.plugins.legend.labels.color = colors.text;
                    chart.options.scales.x.ticks.color = colors.muted;
                    chart.options.scales.x.grid.color = colors.grid;
                    chart.options.scales.y.ticks.color = colors.muted;
                    chart.options.scales.y.grid.color = colors.grid;
                    chart.options.scales.y.title.color = colors.muted;
                    chart.update();
                }}
            }});
        }}
        
        // Initialize charts
        const theme = document.documentElement.getAttribute('data-theme');
        const chartColors = getChartColors(theme);
        
        timeChart = new Chart(document.getElementById('timeChart'), {{
            type: 'bar',
            data: {{
                labels: {json.dumps(scenarios)},
                datasets: {json.dumps(chart_data)}
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                interaction: {{
                    intersect: false,
                    mode: 'index'
                }},
                plugins: {{
                    legend: {{
                        labels: {{ 
                            color: chartColors.text,
                            usePointStyle: true,
                            padding: 20
                        }}
                    }},
                    tooltip: {{
                        backgroundColor: 'rgba(0, 0, 0, 0.8)',
                        padding: 12,
                        cornerRadius: 8,
                        titleFont: {{ size: 14, weight: 'bold' }},
                        bodyFont: {{ size: 13 }},
                        callbacks: {{
                            label: function(context) {{
                                return context.dataset.label + ': ' + context.raw.toFixed(2) + ' ms';
                            }}
                        }}
                    }}
                }},
                scales: {{
                    x: {{
                        ticks: {{ color: chartColors.muted }},
                        grid: {{ color: chartColors.grid }}
                    }},
                    y: {{
                        ticks: {{ color: chartColors.muted }},
                        grid: {{ color: chartColors.grid }},
                        title: {{
                            display: true,
                            text: 'Time (ms)',
                            color: chartColors.muted
                        }}
                    }}
                }}
            }}
        }});
        
        // Ratio chart
        const ratioDatasets = [];
        const compColors = {{
            'radon': 'rgba(255, 107, 107, 0.85)',
            'go': 'rgba(69, 183, 209, 0.85)'
        }};
        
        {self._generate_ratio_datasets(comp_scenarios, comp_by_target)}
        
        ratioChart = new Chart(document.getElementById('ratioChart'), {{
            type: 'bar',
            data: {{
                labels: {json.dumps(comp_scenarios)},
                datasets: ratioDatasets
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                interaction: {{
                    intersect: false,
                    mode: 'index'
                }},
                plugins: {{
                    legend: {{
                        labels: {{ 
                            color: chartColors.text,
                            usePointStyle: true,
                            padding: 20
                        }}
                    }},
                    tooltip: {{
                        backgroundColor: 'rgba(0, 0, 0, 0.8)',
                        padding: 12,
                        cornerRadius: 8,
                        callbacks: {{
                            label: function(context) {{
                                const ratio = context.raw;
                                const label = ratio > 1 ? ratio.toFixed(2) + 'x slower' : (1/ratio).toFixed(2) + 'x faster';
                                return context.dataset.label + ': ' + label;
                            }}
                        }}
                    }}
                }},
                scales: {{
                    x: {{
                        ticks: {{ color: chartColors.muted }},
                        grid: {{ color: chartColors.grid }}
                    }},
                    y: {{
                        ticks: {{ color: chartColors.muted }},
                        grid: {{ color: chartColors.grid }},
                        title: {{
                            display: true,
                            text: 'Ratio (vs Python)',
                            color: chartColors.muted
                        }}
                    }}
                }}
            }}
        }});
        
        // Overview doughnut chart
        {self._generate_overview_chart_data()}
        
        const overviewChart = new Chart(document.getElementById('overviewChart'), {{
            type: 'doughnut',
            data: {{
                labels: overviewLabels,
                datasets: [{{
                    data: overviewData,
                    backgroundColor: overviewColors,
                    borderColor: 'var(--bg-primary)',
                    borderWidth: 3,
                    hoverOffset: 8
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                cutout: '60%',
                plugins: {{
                    legend: {{
                        position: 'bottom',
                        labels: {{
                            color: chartColors.text,
                            usePointStyle: true,
                            padding: 20,
                            font: {{ size: 12 }}
                        }}
                    }},
                    tooltip: {{
                        backgroundColor: 'rgba(0, 0, 0, 0.8)',
                        padding: 12,
                        cornerRadius: 8,
                        callbacks: {{
                            label: function(context) {{
                                return context.label + ': ' + context.raw.toFixed(2) + ' ms avg';
                            }}
                        }}
                    }}
                }}
            }}
        }});
    </script>
</body>
</html>'''
        
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html)
        
        return output_path
    
    def _generate_table_rows(self) -> List[str]:
        """Generate HTML table rows for detailed results."""
        rows = []
        for case in self.results.get("cases", []):
            status_class = "success" if case.get("success") else "failure"
            status_text = "✓ Pass" if case.get("success") else f"✗ {case.get('error', 'Failed')[:20]}"
            
            # Runtime badge color
            runtime_color = {
                'radon': 'var(--accent-radon)',
                'python': 'var(--accent-python)',
                'go': 'var(--accent-go)'
            }.get(case['runtime'], 'var(--text-secondary)')
            
            if case.get("success"):
                rows.append(f'''
                    <tr>
                        <td style="font-family: 'JetBrains Mono', monospace;">{case['scenario_id']}</td>
                        <td><span style="color: {runtime_color}; font-weight: 500;">{case['runtime'].capitalize()}</span></td>
                        <td style="font-family: 'JetBrains Mono', monospace;">{case['mean_ms']:.2f}</td>
                        <td style="font-family: 'JetBrains Mono', monospace; color: var(--text-muted);">{case['stddev_ms']:.2f}</td>
                        <td style="font-family: 'JetBrains Mono', monospace; color: var(--text-muted);">{case['min_ms']:.2f}</td>
                        <td style="font-family: 'JetBrains Mono', monospace; color: var(--text-muted);">{case['max_ms']:.2f}</td>
                        <td><span class="status-badge {status_class}">{status_text}</span></td>
                    </tr>
                ''')
            else:
                rows.append(f'''
                    <tr>
                        <td style="font-family: 'JetBrains Mono', monospace;">{case['scenario_id']}</td>
                        <td><span style="color: {runtime_color}; font-weight: 500;">{case['runtime'].capitalize()}</span></td>
                        <td colspan="4" style="color: var(--text-muted);">—</td>
                        <td><span class="status-badge {status_class}">{status_text}</span></td>
                    </tr>
                ''')
        return rows
    
    def _generate_comparison_rows(self) -> List[str]:
        """Generate HTML table rows for comparisons."""
        rows = []
        for comp in self.results.get("comparisons", []):
            ratio = comp["ratio"]
            ratio_class = "slower" if ratio > 1 else "faster"
            
            if ratio > 1:
                interp = f"{ratio:.2f}x slower than Python"
                interp_icon = "🐢"
            elif ratio < 1:
                interp = f"{1/ratio:.2f}x faster than Python"
                interp_icon = "🚀"
            else:
                interp = "Same as Python"
                interp_icon = "➡️"
            
            # Runtime badge color
            runtime_color = {
                'radon': 'var(--accent-radon)',
                'go': 'var(--accent-go)'
            }.get(comp['target'], 'var(--text-secondary)')
            
            caveats_html = " ".join(
                f'<span class="caveat-tag">{c}</span>' 
                for c in comp.get("caveats", [])
            ) or "<span style='color: var(--text-muted);'>—</span>"
            
            rows.append(f'''
                <tr>
                    <td style="font-family: 'JetBrains Mono', monospace;">{comp['scenario_id']}</td>
                    <td><span style="color: {runtime_color}; font-weight: 500;">{comp['target'].capitalize()}</span></td>
                    <td><span class="ratio-badge {ratio_class}">{ratio:.2f}x</span></td>
                    <td>{interp_icon} {interp}</td>
                    <td>{caveats_html}</td>
                </tr>
            ''')
        return rows
    
    def _generate_ratio_datasets(self, scenarios: List[str], 
                                  by_target: Dict[str, List[float]]) -> str:
        """Generate JavaScript for ratio chart datasets."""
        colors = {
            "python": "rgba(78, 205, 196, 0.8)",
            "radon": "rgba(255, 99, 132, 0.8)",
            "go": "rgba(75, 192, 192, 0.8)",
        }
        
        lines = []
        
        # Add Python baseline (always 1.0)
        python_baseline = [1.0] * len(scenarios)
        lines.append(f'''
                ratioDatasets.push({{
                    label: 'Python (baseline)',
                    data: {json.dumps(python_baseline)},
                    backgroundColor: '{colors["python"]}',
                    borderWidth: 2,
                    borderColor: 'rgba(78, 205, 196, 1)'
                }});''')
        
        # Add other runtimes (exclude Go - it's a compiled language, not a fair comparison)
        for target, ratios in by_target.items():
            if target == "go":
                continue  # Skip Go in ratio chart
            color = colors.get(target, "rgba(128, 128, 128, 0.8)")
            lines.append(f'''
                ratioDatasets.push({{
                    label: '{target.capitalize()}',
                    data: {json.dumps(ratios)},
                    backgroundColor: '{color}'
                }});
            ''')
        
        return "\n".join(lines)
    
    def _format_timestamp(self, iso_str: str) -> str:
        """Format ISO timestamp to human-readable format."""
        if not iso_str:
            return "Unknown"
        try:
            from datetime import datetime
            dt = datetime.fromisoformat(iso_str)
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        except:
            return iso_str[:19] if len(iso_str) >= 19 else iso_str
    
    def _calc_duration(self) -> str:
        """Calculate duration between started_at and finished_at."""
        try:
            from datetime import datetime
            started = datetime.fromisoformat(self.results.get('started_at', ''))
            finished = datetime.fromisoformat(self.results.get('finished_at', ''))
            delta = finished - started
            total_seconds = int(delta.total_seconds())
            
            if total_seconds < 60:
                return f"{total_seconds}s"
            elif total_seconds < 3600:
                mins = total_seconds // 60
                secs = total_seconds % 60
                return f"{mins}m {secs}s"
            else:
                hours = total_seconds // 3600
                mins = (total_seconds % 3600) // 60
                return f"{hours}h {mins}m"
        except:
            return "Unknown"
    
    def _generate_runtime_cards(self) -> str:
        """Generate HTML cards for each runtime with version info."""
        host = self.results.get('host', {})
        
        runtime_info = {
            'radon': {
                'name': 'Radon',
                'version': host.get('radon_version', 'Unknown'),
                'color': '#ff6384',
                'icon': '⚡'
            },
            'python': {
                'name': 'Python',
                'version': host.get('python_version', 'Unknown'),
                'color': '#36a2eb',
                'icon': '🐍'
            },
            'go': {
                'name': 'Go',
                'version': host.get('go_version', 'Unknown'),
                'color': '#4bc0c0',
                'icon': '🔷'
            }
        }
        
        # Get runtimes actually used in this benchmark
        cases = self.results.get("cases", [])
        used_runtimes = list(set(c["runtime"] for c in cases))
        
        cards = []
        for runtime in used_runtimes:
            info = runtime_info.get(runtime, {
                'name': runtime.capitalize(),
                'version': 'Unknown',
                'color': '#888',
                'icon': '📦'
            })
            cards.append(f'''
                <div class="runtime-card {runtime}">
                    <div class="runtime-icon">{info['icon']}</div>
                    <div class="runtime-info">
                        <div class="name">{info['name']}</div>
                        <div class="version">v{info['version']}</div>
                    </div>
                </div>
            ''')
        
        return "\n".join(cards)

    def _generate_system_info(self) -> str:
        """Generate HTML for system information section."""
        host = self.results.get('host', {})
        
        # Format CPU frequency
        cpu_freq = ""
        if host.get('cpu_freq_max_mhz'):
            freq_ghz = host['cpu_freq_max_mhz'] / 1000
            cpu_freq = f"{freq_ghz:.2f} GHz"
        
        # Format cache sizes
        l2_cache = ""
        if host.get('cpu_l2_cache_kb'):
            l2_cache = f"{host['cpu_l2_cache_kb']} KB"
        l3_cache = ""
        if host.get('cpu_l3_cache_kb'):
            l3_mb = host['cpu_l3_cache_kb'] / 1024
            l3_cache = f"{l3_mb:.0f} MB"
        
        # Format memory with type and speed
        mem_details = ""
        if host.get('memory_type') or host.get('memory_speed_mhz'):
            parts = []
            if host.get('memory_type'):
                parts.append(host['memory_type'])
            if host.get('memory_speed_mhz'):
                parts.append(f"{host['memory_speed_mhz']} MHz")
            mem_details = " ".join(parts)
        
        # Define system info items in order - split into categories
        cpu_items = [
            ('CPU', host.get('cpu_name', host.get('cpu', 'Unknown'))),
            ('Physical Cores', str(host.get('cpu_physical_cores', '?'))),
            ('Logical Cores', str(host.get('cpu_logical_cores', host.get('cpu_count', '?')))),
            ('Max Frequency', cpu_freq),
            ('L2 Cache', l2_cache),
            ('L3 Cache', l3_cache),
        ]
        
        mem_items = [
            ('Total Memory', f"{host.get('memory_total_gb', '?')} GB" if host.get('memory_total_gb') else ''),
            ('Used Memory', f"{host.get('memory_used_gb', '?')} GB ({host.get('memory_percent', '?')}%)" if host.get('memory_used_gb') else ''),
            ('Available Memory', f"{host.get('memory_available_gb', '?')} GB" if host.get('memory_available_gb') else ''),
            ('Memory Type', mem_details),
        ]
        
        system_items = [
            ('Operating System', host.get('os', 'Unknown')),
            ('OS Version', host.get('os_version', '')),
            ('Architecture', host.get('architecture', 'Unknown')),
            ('Hostname', host.get('hostname', 'Unknown')),
            ('Python', f"{host.get('python_version', '?')} ({host.get('python_implementation', '')})"),
        ]
        
        # Filter out empty items
        cpu_items = [(l, v) for l, v in cpu_items if v and v not in ('?', '')]
        mem_items = [(l, v) for l, v in mem_items if v and v not in ('?', '', '? GB')]
        system_items = [(l, v) for l, v in system_items if v and v not in ('?', '')]
        
        def make_section(title: str, icon: str, items: list) -> str:
            if not items:
                return ''
            html = f'<div class="system-section"><h4>{icon} {title}</h4>'
            for label, value in items:
                html += f'''
                    <div class="system-item">
                        <span class="system-label">{label}</span>
                        <span class="system-value">{value}</span>
                    </div>
                '''
            html += '</div>'
            return html
        
        return f'''
            <div class="system-grid">
                {make_section("Processor", "🔲", cpu_items)}
                {make_section("Memory", "💾", mem_items)}
                {make_section("System", "🖥️", system_items)}
            </div>
        '''

    def _generate_overview_stats(self) -> str:
        """Generate HTML for overview stats showing average times per runtime."""
        cases = self.results.get('cases', [])
        
        # Calculate average time per runtime
        runtime_times: Dict[str, List[float]] = {}
        for case in cases:
            if case.get('success'):
                runtime = case['runtime']
                if runtime not in runtime_times:
                    runtime_times[runtime] = []
                runtime_times[runtime].append(case['mean_ms'])
        
        runtime_info = {
            'radon': {'name': 'Radon', 'icon': '⚡'},
            'python': {'name': 'Python', 'icon': '🐍'},
            'go': {'name': 'Go', 'icon': '🔷'},
        }
        
        # Calculate averages
        runtime_avgs = {}
        for runtime, times in runtime_times.items():
            runtime_avgs[runtime] = sum(times) / len(times)
        
        # Get Python baseline for comparison
        python_avg = runtime_avgs.get('python', None)
        
        html = ''
        # Sort by average time (slowest first for visual impact)
        sorted_runtimes = sorted(
            runtime_times.items(), 
            key=lambda x: sum(x[1])/len(x[1]), 
            reverse=True
        )
        
        for runtime, times in sorted_runtimes:
            avg_time = runtime_avgs[runtime]
            info = runtime_info.get(runtime, {'name': runtime.capitalize(), 'icon': '📦'})
            
            # Calculate comparison to Python
            comparison_html = ''
            if python_avg and runtime != 'python':
                ratio = avg_time / python_avg
                if ratio > 1:
                    comparison_html = f'<span class="comparison slower">{ratio:.1f}x slower than Python</span>'
                elif ratio < 1:
                    comparison_html = f'<span class="comparison faster">{1/ratio:.1f}x faster than Python</span>'
                else:
                    comparison_html = '<span class="comparison">Same as Python</span>'
            elif runtime == 'python':
                comparison_html = '<span class="comparison baseline">Baseline</span>'
            
            html += f'''
                <div class="overview-stat {runtime}">
                    <div class="runtime">
                        <span class="runtime-icon">{info['icon']}</span>
                        <div class="runtime-details">
                            <span class="runtime-name">{info['name']}</span>
                            {comparison_html}
                        </div>
                    </div>
                    <span class="avg-time">{avg_time:.2f} ms</span>
                </div>
            '''
        
        return html

    def _generate_overview_chart_data(self) -> str:
        """Generate JavaScript data for overview doughnut chart."""
        cases = self.results.get('cases', [])
        
        # Calculate average time per runtime
        runtime_times: Dict[str, List[float]] = {}
        for case in cases:
            if case.get('success'):
                runtime = case['runtime']
                if runtime not in runtime_times:
                    runtime_times[runtime] = []
                runtime_times[runtime].append(case['mean_ms'])
        
        runtime_info = {
            'radon': {'name': 'Radon', 'color': 'rgba(255, 107, 107, 0.85)'},
            'python': {'name': 'Python', 'color': 'rgba(78, 205, 196, 0.85)'},
            'go': {'name': 'Go', 'color': 'rgba(69, 183, 209, 0.85)'},
        }
        
        labels = []
        data = []
        colors = []
        
        for runtime, times in runtime_times.items():
            avg_time = sum(times) / len(times)
            info = runtime_info.get(runtime, {'name': runtime.capitalize(), 'color': 'rgba(128, 128, 128, 0.85)'})
            labels.append(info['name'])
            data.append(avg_time)
            colors.append(info['color'])
        
        return f'''
        const overviewLabels = {json.dumps(labels)};
        const overviewData = {json.dumps(data)};
        const overviewColors = {json.dumps(colors)};
        '''

    def _generate_version_comparison_section(self) -> str:
        """Generate HTML for version comparison section (when comparing against baseline)."""
        if not self.comparison_data:
            return ""
        
        vc = self.comparison_data.get("version_comparison")
        if not vc:
            return ""
        
        baseline_name = self.comparison_data.get("baseline_name", "unknown")
        
        # Calculate summary
        if vc.overall_change_percent < 0:
            overall_badge = f'''<span class="status-badge success">✅ {abs(vc.overall_change_percent):.1f}% faster</span>'''
        elif vc.overall_change_percent > 10:
            overall_badge = f'''<span class="status-badge failure">🔴 {vc.overall_change_percent:.1f}% slower</span>'''
        else:
            overall_badge = f'''<span style="color: var(--accent-warning);">⚠️ {vc.overall_change_percent:.1f}% slower</span>'''
        
        # Generate summary stats
        summary_html = f'''
            <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 1rem; margin-bottom: 1.5rem;">
                <div class="stat-card" style="text-align: center;">
                    <div class="label">Regressions</div>
                    <div class="value" style="color: var(--accent-danger);">{len(vc.regressions)}</div>
                </div>
                <div class="stat-card" style="text-align: center;">
                    <div class="label">Warnings</div>
                    <div class="value" style="color: var(--accent-warning);">{len(vc.warnings)}</div>
                </div>
                <div class="stat-card" style="text-align: center;">
                    <div class="label">Improvements</div>
                    <div class="value" style="color: var(--accent-success);">{len(vc.improvements)}</div>
                </div>
                <div class="stat-card" style="text-align: center;">
                    <div class="label">Stable</div>
                    <div class="value">{len(vc.stable)}</div>
                </div>
            </div>
        '''
        
        # Generate table rows
        rows = []
        status_classes = {
            "improved": ("success", "✅"),
            "stable": ("", "⚡"),
            "warning": ("", "⚠️"),
            "regression": ("failure", "🔴"),
        }
        
        for sc in vc.scenarios:
            status_class, status_icon = status_classes.get(sc.status.value, ("", "❓"))
            badge_class = "success" if sc.change_percent < 0 else ("failure" if sc.change_percent > 10 else "")
            
            rows.append(f'''
                <tr>
                    <td style="font-family: 'JetBrains Mono', monospace;">{sc.scenario_id}</td>
                    <td style="font-family: 'JetBrains Mono', monospace;">{sc.baseline_mean_ms:.1f} ms</td>
                    <td style="font-family: 'JetBrains Mono', monospace;">{sc.current_mean_ms:.1f} ms</td>
                    <td><span class="ratio-badge {badge_class}">{sc.change_percent:+.1f}%</span></td>
                    <td><span class="status-badge {status_class}">{status_icon} {sc.status.value.title()}</span></td>
                </tr>
            ''')
        
        return f'''
        <div class="section" style="border: 2px solid var(--accent-primary); border-radius: 16px;">
            <div class="section-header">
                <h2 class="section-title"><span class="icon">📊</span> Version Comparison</h2>
                {overall_badge}
            </div>
            <p style="color: var(--text-secondary); margin-bottom: 1rem;">
                Comparing against baseline: <strong>{baseline_name}</strong>
                <br>
                <span style="font-family: 'JetBrains Mono', monospace;">
                    {vc.baseline_version} → {vc.current_version}
                </span>
            </p>
            
            {summary_html}
            
            <div class="table-wrapper">
                <table>
                    <thead>
                        <tr>
                            <th>Scenario</th>
                            <th>Before</th>
                            <th>After</th>
                            <th>Change</th>
                            <th>Status</th>
                        </tr>
                    </thead>
                    <tbody>
                        {"".join(rows)}
                    </tbody>
                </table>
            </div>
        </div>
        '''
