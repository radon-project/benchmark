"""Benchmark orchestrator - runs scenarios across runtimes."""
import json
import statistics
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime


@dataclass
class CaseResult:
    """Result for one scenario on one runtime."""
    scenario_id: str
    runtime: str
    success: bool
    samples: list[float] = field(default_factory=list)  # in milliseconds
    mean_ms: float = 0.0
    median_ms: float = 0.0
    stddev_ms: float = 0.0
    min_ms: float = 0.0
    max_ms: float = 0.0
    output_valid: bool = True
    error: Optional[str] = None
    
    def compute_stats(self):
        """Compute statistics from samples."""
        if not self.samples:
            return
        self.mean_ms = statistics.mean(self.samples)
        self.median_ms = statistics.median(self.samples)
        self.min_ms = min(self.samples)
        self.max_ms = max(self.samples)
        if len(self.samples) > 1:
            self.stddev_ms = statistics.stdev(self.samples)
    
    def to_dict(self) -> dict:
        return {
            "scenario_id": self.scenario_id,
            "runtime": self.runtime,
            "success": self.success,
            "samples": self.samples,
            "mean_ms": round(self.mean_ms, 3),
            "median_ms": round(self.median_ms, 3),
            "stddev_ms": round(self.stddev_ms, 3),
            "min_ms": round(self.min_ms, 3),
            "max_ms": round(self.max_ms, 3),
            "output_valid": self.output_valid,
            "error": self.error,
        }


@dataclass
class Comparison:
    """Comparison between two runtimes for a scenario."""
    scenario_id: str
    baseline: str
    target: str
    ratio: float
    caveats: list[str] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        return {
            "scenario_id": self.scenario_id,
            "baseline": self.baseline,
            "target": self.target,
            "ratio": round(self.ratio, 2),
            "caveats": self.caveats,
        }


class Orchestrator:
    """Orchestrates benchmark execution across runtimes."""
    
    def __init__(self, config_dir: Path, fixtures_dir: Path):
        self.config_dir = config_dir
        self.fixtures_dir = fixtures_dir
        self.profiles = self._load_json("profiles.json")
        self.scenarios_config = self._load_json("scenarios.json")
        self.results: list[CaseResult] = []
        self.comparisons: list[Comparison] = []
    
    def _load_json(self, filename: str) -> dict:
        with open(self.config_dir / filename) as f:
            return json.load(f)
    
    def get_fixture_path(self, runtime: str, scenario_id: str) -> Optional[Path]:
        """Get the fixture file path for a runtime and scenario."""
        extensions = {
            "radon": ".rn",
            "python": ".py", 
            "go": ".go",
        }
        ext = extensions.get(runtime)
        if not ext:
            return None
        
        fixture_path = self.fixtures_dir / runtime / f"{scenario_id}{ext}"
        if fixture_path.exists():
            return fixture_path
        return None
    
    def run_scenario(self, adapter, scenario: dict, profile: dict) -> CaseResult:
        """Run a single scenario with a runtime adapter."""
        scenario_id = scenario["id"]
        runtime = adapter.id
        
        fixture_path = self.get_fixture_path(runtime, scenario_id)
        if not fixture_path:
            return CaseResult(
                scenario_id=scenario_id,
                runtime=runtime,
                success=False,
                error=f"No fixture found for {runtime}/{scenario_id}"
            )
        
        warmups = profile.get("warmups", 2)
        repeats = profile.get("repeats", 10)
        timeout_ms = profile.get("timeout_ms", 60000)
        
        samples = []
        last_result = None
        
        # Warmup runs (not measured)
        for _ in range(warmups):
            adapter.run_case(str(fixture_path), timeout_ms)
        
        # Measured runs
        for _ in range(repeats):
            result = adapter.run_case(str(fixture_path), timeout_ms)
            last_result = result
            
            if result.success:
                samples.append(result.elapsed_ns / 1_000_000)  # Convert to ms
            else:
                return CaseResult(
                    scenario_id=scenario_id,
                    runtime=runtime,
                    success=False,
                    error=result.error or result.stderr
                )
        
        # Validate output
        output_valid = True
        if last_result:
            expected = scenario.get("expected_output")
            expected_contains = scenario.get("expected_output_contains")
            output_valid = adapter.validate_output(last_result, expected, expected_contains)
        
        case_result = CaseResult(
            scenario_id=scenario_id,
            runtime=runtime,
            success=True,
            samples=samples,
            output_valid=output_valid
        )
        case_result.compute_stats()
        
        return case_result
    
    def run(self, profile_name: str, runtimes: Optional[list[str]] = None, 
            scenarios: Optional[list[str]] = None) -> dict:
        """Run the full benchmark suite."""
        from adapters import get_adapter
        
        profile = self.profiles.get(profile_name)
        if not profile:
            raise ValueError(f"Unknown profile: {profile_name}")
        
        # Filter runtimes
        all_runtimes = runtimes or self.scenarios_config.get("runtimes", ["radon", "python"])
        
        # Filter scenarios
        all_scenarios = self.scenarios_config.get("scenarios", [])
        if scenarios:
            all_scenarios = [s for s in all_scenarios if s["id"] in scenarios]
        
        # Initialize adapters
        adapters = {}
        for runtime in all_runtimes:
            try:
                adapter = get_adapter(runtime)
                if adapter.capabilities:  # Only include if runtime is available
                    adapters[runtime] = adapter
            except Exception as e:
                print(f"Warning: Could not initialize {runtime} adapter: {e}")
        
        # Prepare adapters
        context = {"fixtures_dir": str(self.fixtures_dir)}
        for adapter in adapters.values():
            adapter.prepare(context)
        
        # Run benchmarks
        self.results = []
        started_at = datetime.now()
        
        for scenario in all_scenarios:
            scenario_id = scenario["id"]
            print(f"Running scenario: {scenario_id}")
            
            for runtime, adapter in adapters.items():
                print(f"  Runtime: {runtime}... ", end="", flush=True)
                result = self.run_scenario(adapter, scenario, profile)
                self.results.append(result)
                
                if result.success:
                    print(f"{result.mean_ms:.2f}ms (±{result.stddev_ms:.2f})")
                else:
                    print(f"FAILED: {result.error}")
        
        finished_at = datetime.now()
        
        # Compute comparisons
        self._compute_comparisons()
        
        return self._build_output(profile_name, started_at, finished_at, adapters)
    
    def _compute_comparisons(self):
        """Compute ratio comparisons against baseline."""
        baseline_runtime = self.scenarios_config.get("baseline_runtime", "python")
        
        # Group results by scenario
        by_scenario = {}
        for result in self.results:
            if result.scenario_id not in by_scenario:
                by_scenario[result.scenario_id] = {}
            by_scenario[result.scenario_id][result.runtime] = result
        
        self.comparisons = []
        for scenario_id, runtimes in by_scenario.items():
            baseline_result = runtimes.get(baseline_runtime)
            if not baseline_result or not baseline_result.success:
                continue
            
            for runtime, result in runtimes.items():
                if runtime == baseline_runtime or not result.success:
                    continue
                
                ratio = result.mean_ms / baseline_result.mean_ms if baseline_result.mean_ms > 0 else 0
                
                caveats = []
                if runtime == "go":
                    caveats.append("interpreted_vs_compiled")
                
                self.comparisons.append(Comparison(
                    scenario_id=scenario_id,
                    baseline=baseline_runtime,
                    target=runtime,
                    ratio=ratio,
                    caveats=caveats
                ))
    
    def _build_output(self, profile_name: str, started_at: datetime, 
                      finished_at: datetime, adapters: dict) -> dict:
        """Build the full results output."""
        import platform
        import subprocess
        import os
        import sys
        
        # Get detailed host info
        host = {
            "os": f"{platform.system()} {platform.release()}",
            "os_version": platform.version(),
            "architecture": platform.machine(),
            "cpu": platform.processor() or "unknown",
            "cpu_count": os.cpu_count(),
            "python_version": platform.python_version(),
            "python_implementation": platform.python_implementation(),
            "python_executable": sys.executable,
            "platform": platform.platform(),
            "hostname": platform.node(),
        }
        
        # Try to get memory info
        try:
            import psutil
            mem = psutil.virtual_memory()
            host["memory_total_gb"] = round(mem.total / (1024**3), 1)
            host["memory_available_gb"] = round(mem.available / (1024**3), 1)
            host["memory_used_gb"] = round(mem.used / (1024**3), 1)
            host["memory_percent"] = mem.percent
            # CPU details via psutil
            host["cpu_physical_cores"] = psutil.cpu_count(logical=False)
            host["cpu_logical_cores"] = psutil.cpu_count(logical=True)
            try:
                freq = psutil.cpu_freq()
                if freq:
                    host["cpu_freq_current_mhz"] = round(freq.current)
                    host["cpu_freq_max_mhz"] = round(freq.max) if freq.max else None
            except:
                pass
        except ImportError:
            # Try Windows-specific method using PowerShell (wmic is deprecated)
            try:
                result = subprocess.run(
                    ["powershell", "-NoProfile", "-Command", 
                     "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"],
                    capture_output=True, text=True, timeout=5
                )
                if result.returncode == 0 and result.stdout.strip():
                    mem_bytes = int(result.stdout.strip())
                    host["memory_total_gb"] = round(mem_bytes / (1024**3), 1)
            except:
                host["memory_total_gb"] = None
        
        # Try to get detailed CPU info (Windows via PowerShell)
        try:
            # Get CPU name, cores, and speed in one call
            ps_script = '''
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
@{
    Name = $cpu.Name
    Cores = $cpu.NumberOfCores
    Threads = $cpu.NumberOfLogicalProcessors
    MaxSpeed = $cpu.MaxClockSpeed
    L2Cache = $cpu.L2CacheSize
    L3Cache = $cpu.L3CacheSize
} | ConvertTo-Json
'''
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_script],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0 and result.stdout.strip():
                import json
                cpu_info = json.loads(result.stdout.strip())
                host["cpu_name"] = cpu_info.get("Name", "").strip()
                if not host.get("cpu_physical_cores"):
                    host["cpu_physical_cores"] = cpu_info.get("Cores")
                if not host.get("cpu_logical_cores"):
                    host["cpu_logical_cores"] = cpu_info.get("Threads")
                if cpu_info.get("MaxSpeed"):
                    host["cpu_freq_max_mhz"] = cpu_info["MaxSpeed"]
                if cpu_info.get("L2Cache"):
                    host["cpu_l2_cache_kb"] = cpu_info["L2Cache"]
                if cpu_info.get("L3Cache"):
                    host["cpu_l3_cache_kb"] = cpu_info["L3Cache"]
        except:
            # Fallback to simple CPU name query
            try:
                result = subprocess.run(
                    ["powershell", "-NoProfile", "-Command",
                     "(Get-CimInstance Win32_Processor).Name"],
                    capture_output=True, text=True, timeout=5
                )
                if result.returncode == 0 and result.stdout.strip():
                    host["cpu_name"] = result.stdout.strip()
            except:
                pass
        
        # Try to get memory speed/type (Windows)
        try:
            ps_script = '''
$mem = Get-CimInstance Win32_PhysicalMemory | Select-Object -First 1
@{
    Speed = $mem.Speed
    Type = $mem.SMBIOSMemoryType
    Manufacturer = $mem.Manufacturer
} | ConvertTo-Json
'''
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_script],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0 and result.stdout.strip():
                import json
                mem_info = json.loads(result.stdout.strip())
                if mem_info.get("Speed"):
                    host["memory_speed_mhz"] = mem_info["Speed"]
                # Map SMBIOS memory type to name
                # Map SMBIOS memory type to name (see DMTF SMBIOS spec)
                mem_types = {
                    20: "DDR", 21: "DDR2", 22: "DDR2 FB-DIMM", 
                    24: "DDR3", 26: "DDR4", 34: "DDR5", 35: "DDR5"
                }
                if mem_info.get("Type"):
                    host["memory_type"] = mem_types.get(mem_info["Type"], f"Type {mem_info['Type']}")
        except:
            pass
        
        # Add runtime versions
        for runtime, adapter in adapters.items():
            host[f"{runtime}_version"] = adapter.version
        
        # Git commit - run from radon repo directory
        try:
            radon_dir = Path(__file__).parent.parent.parent / "radon"
            result = subprocess.run(
                ["git", "rev-parse", "--short", "HEAD"],
                capture_output=True,
                text=True,
                timeout=5,
                cwd=str(radon_dir)
            )
            commit = result.stdout.strip()
            if commit and commit != "HEAD":
                host["git_commit"] = commit
            else:
                # Try getting branch name
                result = subprocess.run(
                    ["git", "rev-parse", "--abbrev-ref", "HEAD"],
                    capture_output=True, text=True, timeout=5, cwd=str(radon_dir)
                )
                host["git_commit"] = result.stdout.strip() or "unknown"
        except:
            host["git_commit"] = "unknown"
        
        return {
            "schema_version": "1.0.0",
            "run_id": started_at.strftime("%Y%m%d_%H%M%S"),
            "started_at": started_at.isoformat(),
            "finished_at": finished_at.isoformat(),
            "host": host,
            "profile": profile_name,
            "cases": [r.to_dict() for r in self.results],
            "comparisons": [c.to_dict() for c in self.comparisons],
        }
