"""Comparison engine for benchmark regression testing.

Supports three comparison modes:
- CROSS_VERSION: Compare same runtime across versions (e.g., Radon v0.0.1 vs v0.1.0)
- CROSS_LANGUAGE: Compare different runtimes at same point in time (Radon vs Python vs Go)
- FULL_MATRIX: Full multi-version multi-language comparison
"""
import json
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
from enum import Enum
import statistics


class ComparisonMode(Enum):
    """Comparison mode types."""
    CROSS_VERSION = "cross_version"    # Radon v0.0.1 vs v0.1.0
    CROSS_LANGUAGE = "cross_language"  # Radon vs Python vs Go
    FULL_MATRIX = "full_matrix"        # Both combined


class Status(Enum):
    """Performance change status."""
    IMPROVED = "improved"
    STABLE = "stable"
    WARNING = "warning"
    REGRESSION = "regression"


@dataclass
class Thresholds:
    """Configurable regression thresholds."""
    improved_threshold: float = -10.0     # <= -10% = improved
    stable_threshold: float = 5.0         # <= +5% = stable
    warning_threshold: float = 15.0       # <= +15% = warning
    # > +15% = regression
    
    @classmethod
    def from_file(cls, path: Path) -> "Thresholds":
        """Load thresholds from JSON file."""
        if not path.exists():
            return cls()
        with open(path) as f:
            data = json.load(f)
        return cls(
            improved_threshold=data.get("improved_threshold", -10.0),
            stable_threshold=data.get("stable_threshold", 5.0),
            warning_threshold=data.get("warning_threshold", 15.0),
        )
    
    def get_status(self, change_percent: float) -> Status:
        """Determine status from percentage change."""
        if change_percent <= self.improved_threshold:
            return Status.IMPROVED
        elif change_percent <= self.stable_threshold:
            return Status.STABLE
        elif change_percent <= self.warning_threshold:
            return Status.WARNING
        else:
            return Status.REGRESSION


@dataclass
class ScenarioComparison:
    """Comparison result for one scenario."""
    scenario_id: str
    runtime: str
    baseline_mean_ms: float
    current_mean_ms: float
    change_percent: float
    status: Status
    is_significant: bool = True  # Statistical significance
    baseline_stddev_ms: float = 0.0
    current_stddev_ms: float = 0.0
    
    def to_dict(self) -> dict:
        return {
            "scenario_id": self.scenario_id,
            "runtime": self.runtime,
            "baseline_mean_ms": round(self.baseline_mean_ms, 3),
            "current_mean_ms": round(self.current_mean_ms, 3),
            "change_percent": round(self.change_percent, 2),
            "status": self.status.value,
            "is_significant": self.is_significant,
        }


@dataclass
class VersionComparison:
    """Compare same runtime across versions."""
    runtime: str
    baseline_version: str
    current_version: str
    baseline_name: str
    scenarios: List[ScenarioComparison] = field(default_factory=list)
    overall_change_percent: float = 0.0
    regressions: List[ScenarioComparison] = field(default_factory=list)
    improvements: List[ScenarioComparison] = field(default_factory=list)
    warnings: List[ScenarioComparison] = field(default_factory=list)
    stable: List[ScenarioComparison] = field(default_factory=list)
    
    def compute_summary(self):
        """Compute summary statistics from scenario comparisons."""
        if not self.scenarios:
            return
        
        changes = [s.change_percent for s in self.scenarios]
        self.overall_change_percent = statistics.mean(changes)
        
        self.regressions = [s for s in self.scenarios if s.status == Status.REGRESSION]
        self.improvements = [s for s in self.scenarios if s.status == Status.IMPROVED]
        self.warnings = [s for s in self.scenarios if s.status == Status.WARNING]
        self.stable = [s for s in self.scenarios if s.status == Status.STABLE]
    
    def to_dict(self) -> dict:
        return {
            "runtime": self.runtime,
            "baseline_version": self.baseline_version,
            "current_version": self.current_version,
            "baseline_name": self.baseline_name,
            "scenarios": [s.to_dict() for s in self.scenarios],
            "overall_change_percent": round(self.overall_change_percent, 2),
            "regressions_count": len(self.regressions),
            "improvements_count": len(self.improvements),
            "warnings_count": len(self.warnings),
            "stable_count": len(self.stable),
        }


@dataclass
class LanguageComparison:
    """Compare different runtimes at same point in time."""
    reference_runtime: str = "python"
    scenarios: Dict[str, Dict[str, float]] = field(default_factory=dict)  # scenario -> runtime -> time_ms
    ratios: Dict[str, Dict[str, float]] = field(default_factory=dict)  # scenario -> runtime -> ratio vs reference
    average_ratios: Dict[str, float] = field(default_factory=dict)  # runtime -> avg ratio vs reference
    
    def to_dict(self) -> dict:
        return {
            "reference_runtime": self.reference_runtime,
            "scenarios": self.scenarios,
            "ratios": self.ratios,
            "average_ratios": {k: round(v, 2) for k, v in self.average_ratios.items()},
        }


@dataclass
class GapTrend:
    """Track how the gap between runtimes changes over versions."""
    target_runtime: str
    reference_runtime: str
    versions: List[str] = field(default_factory=list)
    ratios: List[float] = field(default_factory=list)  # Gap at each version
    
    def improvement_percent(self) -> float:
        """Calculate improvement from first to last version."""
        if len(self.ratios) < 2:
            return 0.0
        first, last = self.ratios[0], self.ratios[-1]
        return ((first - last) / first) * 100 if first > 0 else 0.0
    
    def to_dict(self) -> dict:
        return {
            "target_runtime": self.target_runtime,
            "reference_runtime": self.reference_runtime,
            "versions": self.versions,
            "ratios": [round(r, 2) for r in self.ratios],
            "improvement_percent": round(self.improvement_percent(), 1),
        }


@dataclass
class MatrixComparison:
    """Full comparison: multiple versions × multiple languages."""
    version_comparisons: List[VersionComparison] = field(default_factory=list)
    language_comparison: Optional[LanguageComparison] = None
    gap_trends: Dict[str, GapTrend] = field(default_factory=dict)  # runtime -> gap trend
    
    def to_dict(self) -> dict:
        return {
            "version_comparisons": [v.to_dict() for v in self.version_comparisons],
            "language_comparison": self.language_comparison.to_dict() if self.language_comparison else None,
            "gap_trends": {k: v.to_dict() for k, v in self.gap_trends.items()},
        }


class Comparator:
    """Engine for comparing benchmark results."""
    
    def __init__(self, baselines_dir: Path, thresholds: Optional[Thresholds] = None):
        self.baselines_dir = baselines_dir
        self.thresholds = thresholds or Thresholds()
    
    def load_baseline(self, name: str) -> Optional[dict]:
        """Load a baseline by name."""
        baseline_path = self.baselines_dir / f"{name}.json"
        if not baseline_path.exists():
            return None
        with open(baseline_path) as f:
            return json.load(f)
    
    def list_baselines(self) -> List[dict]:
        """List all saved baselines with metadata."""
        baselines = []
        if not self.baselines_dir.exists():
            return baselines
        
        for path in self.baselines_dir.glob("*.json"):
            try:
                with open(path) as f:
                    data = json.load(f)
                baselines.append({
                    "name": path.stem,
                    "created_at": data.get("created_at"),
                    "runtimes": list(data.get("runtimes", {}).keys()),
                    "scenario_count": len(data.get("scenarios", {})),
                    "git_commit": data.get("runtimes", {}).get("radon", {}).get("git_commit"),
                })
            except Exception:
                continue
        
        return sorted(baselines, key=lambda x: x.get("created_at") or "", reverse=True)
    
    def compare_versions(self, current: dict, baseline: dict, 
                        runtime: str = "radon") -> VersionComparison:
        """Compare same runtime across two runs (version comparison)."""
        baseline_runtimes = baseline.get("runtimes", {})
        baseline_scenarios = baseline.get("scenarios", {})
        
        current_runtimes = current.get("runtimes", {})
        current_scenarios = current.get("scenarios", {})
        
        comparison = VersionComparison(
            runtime=runtime,
            baseline_version=baseline_runtimes.get(runtime, {}).get("version", "unknown"),
            current_version=current_runtimes.get(runtime, {}).get("version", "unknown"),
            baseline_name=baseline.get("baseline_name", "unknown"),
        )
        
        # Compare each scenario
        for scenario_id, baseline_data in baseline_scenarios.items():
            if runtime not in baseline_data:
                continue
            
            current_data = current_scenarios.get(scenario_id, {})
            if runtime not in current_data:
                continue
            
            baseline_mean = baseline_data[runtime].get("mean_ms", 0)
            current_mean = current_data[runtime].get("mean_ms", 0)
            
            if baseline_mean <= 0:
                continue
            
            change_percent = ((current_mean - baseline_mean) / baseline_mean) * 100
            status = self.thresholds.get_status(change_percent)
            
            # Simple statistical significance check (coefficient of variation)
            baseline_stddev = baseline_data[runtime].get("stddev_ms", 0)
            current_stddev = current_data[runtime].get("stddev_ms", 0)
            is_significant = abs(change_percent) > max(
                (baseline_stddev / baseline_mean * 100) if baseline_mean > 0 else 0,
                (current_stddev / current_mean * 100) if current_mean > 0 else 0
            )
            
            scenario_comp = ScenarioComparison(
                scenario_id=scenario_id,
                runtime=runtime,
                baseline_mean_ms=baseline_mean,
                current_mean_ms=current_mean,
                change_percent=change_percent,
                status=status,
                is_significant=is_significant,
                baseline_stddev_ms=baseline_stddev,
                current_stddev_ms=current_stddev,
            )
            comparison.scenarios.append(scenario_comp)
        
        comparison.compute_summary()
        return comparison
    
    def compare_languages(self, results: dict, 
                         reference: str = "python") -> LanguageComparison:
        """Compare different runtimes at same point in time."""
        comparison = LanguageComparison(reference_runtime=reference)
        
        # Extract from either baseline format or results format
        if "scenarios" in results:
            # Baseline format
            for scenario_id, runtime_data in results.get("scenarios", {}).items():
                comparison.scenarios[scenario_id] = {
                    rt: data.get("mean_ms", 0) 
                    for rt, data in runtime_data.items()
                }
        elif "cases" in results:
            # Live results format
            for case in results.get("cases", []):
                if not case.get("success"):
                    continue
                scenario_id = case["scenario_id"]
                runtime = case["runtime"]
                if scenario_id not in comparison.scenarios:
                    comparison.scenarios[scenario_id] = {}
                comparison.scenarios[scenario_id][runtime] = case.get("mean_ms", 0)
        
        # Compute ratios
        for scenario_id, runtimes in comparison.scenarios.items():
            ref_time = runtimes.get(reference, 0)
            if ref_time <= 0:
                continue
            
            comparison.ratios[scenario_id] = {}
            for rt, time_ms in runtimes.items():
                if rt != reference and time_ms > 0:
                    comparison.ratios[scenario_id][rt] = time_ms / ref_time
        
        # Compute average ratios using a temporary dict
        temp_ratios: Dict[str, List[float]] = {}
        for scenario_ratios in comparison.ratios.values():
            for rt, ratio in scenario_ratios.items():
                if rt not in temp_ratios:
                    temp_ratios[rt] = []
                temp_ratios[rt].append(ratio)
        
        # Convert lists to averages
        comparison.average_ratios = {
            rt: statistics.mean(ratios) 
            for rt, ratios in temp_ratios.items()
            if ratios
        }
        
        return comparison
    
    def compare_matrix(self, baselines: List[str], 
                      current: Optional[dict] = None,
                      reference: str = "python") -> MatrixComparison:
        """Full multi-version multi-language comparison."""
        matrix = MatrixComparison()
        
        # Load all baselines
        loaded_baselines = []
        for name in baselines:
            bl = self.load_baseline(name)
            if bl:
                bl["baseline_name"] = name
                loaded_baselines.append(bl)
        
        if current:
            current["baseline_name"] = "current"
            loaded_baselines.append(current)
        
        if not loaded_baselines:
            return matrix
        
        # Sort by created_at
        loaded_baselines.sort(key=lambda x: x.get("created_at", ""))
        
        # Version comparisons (compare consecutive versions)
        for i in range(1, len(loaded_baselines)):
            baseline = loaded_baselines[i - 1]
            current_bl = loaded_baselines[i]
            
            # Get all runtimes from both
            all_runtimes = set(baseline.get("runtimes", {}).keys()) | \
                          set(current_bl.get("runtimes", {}).keys())
            
            for runtime in all_runtimes:
                version_comp = self.compare_versions(current_bl, baseline, runtime)
                if version_comp.scenarios:
                    matrix.version_comparisons.append(version_comp)
        
        # Language comparison for the latest
        if loaded_baselines:
            matrix.language_comparison = self.compare_languages(
                loaded_baselines[-1], reference
            )
        
        # Compute gap trends
        for runtime in ["radon"]:  # Track Radon's gap to Python/Go
            gap_trend = GapTrend(
                target_runtime=runtime,
                reference_runtime=reference,
            )
            
            for bl in loaded_baselines:
                version = bl.get("runtimes", {}).get(runtime, {}).get("version", "unknown")
                gap_trend.versions.append(version)
                
                # Calculate average gap for this version
                lang_comp = self.compare_languages(bl, reference)
                avg_ratio = lang_comp.average_ratios.get(runtime, 0)
                gap_trend.ratios.append(avg_ratio)
            
            if gap_trend.ratios:
                matrix.gap_trends[runtime] = gap_trend
        
        return matrix
    
    def check_regressions(self, comparison: VersionComparison) -> Tuple[bool, List[str]]:
        """Check if any regressions exceed threshold. Returns (passed, messages)."""
        if not comparison.regressions:
            return True, ["No regressions detected."]
        
        messages = []
        for reg in comparison.regressions:
            messages.append(
                f"REGRESSION: {reg.scenario_id} - {reg.change_percent:+.1f}% "
                f"({reg.baseline_mean_ms:.1f}ms → {reg.current_mean_ms:.1f}ms)"
            )
        
        return False, messages


def results_to_baseline_format(results: dict) -> dict:
    """Convert live benchmark results to baseline storage format."""
    baseline = {
        "baseline_name": results.get("run_id", "unknown"),
        "created_at": results.get("started_at"),
        "runtimes": {},
        "scenarios": {},
    }
    
    # Known benchmark runtimes
    known_runtimes = {"radon", "python", "go"}
    
    # Extract runtime versions from host info
    host = results.get("host", {})
    for runtime in known_runtimes:
        version_key = f"{runtime}_version"
        if version_key in host:
            baseline["runtimes"][runtime] = {
                "version": host[version_key],
            }
            if runtime == "radon":
                baseline["runtimes"][runtime]["git_commit"] = host.get("git_commit")
    
    # Extract scenario results
    for case in results.get("cases", []):
        if not case.get("success"):
            continue
        
        scenario_id = case["scenario_id"]
        runtime = case["runtime"]
        
        if scenario_id not in baseline["scenarios"]:
            baseline["scenarios"][scenario_id] = {}
        
        baseline["scenarios"][scenario_id][runtime] = {
            "mean_ms": case.get("mean_ms", 0),
            "stddev_ms": case.get("stddev_ms", 0),
            "median_ms": case.get("median_ms", 0),
            "min_ms": case.get("min_ms", 0),
            "max_ms": case.get("max_ms", 0),
        }
    
    # Compute overall ratios
    baseline["ratios"] = {}
    reference = "python"
    for scenario_id, runtimes in baseline["scenarios"].items():
        ref_time = runtimes.get(reference, {}).get("mean_ms", 0)
        if ref_time <= 0:
            continue
        for rt, data in runtimes.items():
            if rt == reference:
                continue
            ratio_key = f"{rt}_vs_{reference}"
            if ratio_key not in baseline["ratios"]:
                baseline["ratios"][ratio_key] = []
            if data.get("mean_ms", 0) > 0:
                baseline["ratios"][ratio_key].append(data["mean_ms"] / ref_time)
    
    # Average ratios
    baseline["ratios"] = {
        k: round(statistics.mean(v), 2) 
        for k, v in baseline["ratios"].items()
        if v
    }
    
    return baseline
