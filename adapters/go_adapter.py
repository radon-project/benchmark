"""Go runtime adapter."""
import subprocess
import shutil
from pathlib import Path
from .base_adapter import BaseAdapter, RunResult
import time


class GoAdapter(BaseAdapter):
    """Adapter for Go compiled binaries."""
    
    def __init__(self):
        self._compiled_cache = {}  # Cache compiled binaries
    
    @property
    def id(self) -> str:
        return "go"
    
    @property
    def version(self) -> str:
        try:
            result = subprocess.run(
                ["go", "version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            # Parse "go version go1.21.0 windows/amd64"
            parts = result.stdout.strip().split()
            if len(parts) >= 3:
                return parts[2].replace("go", "")
            return "unknown"
        except:
            return "unavailable"
    
    @property
    def capabilities(self) -> list[str]:
        if shutil.which("go") is None:
            return []  # Go not installed
        return ["algorithm", "string", "array", "io"]
    
    def prepare(self, context: dict) -> None:
        """Pre-compile Go fixtures."""
        fixtures_dir = context.get("fixtures_dir")
        if fixtures_dir:
            go_fixtures = Path(fixtures_dir) / "go"
            if go_fixtures.exists():
                for go_file in go_fixtures.glob("*.go"):
                    self._compile(go_file)
    
    def _compile(self, go_file: Path) -> Path:
        """Compile a Go file and cache the binary path."""
        if str(go_file) in self._compiled_cache:
            return self._compiled_cache[str(go_file)]
        
        # Output binary next to source
        binary = go_file.with_suffix(".exe" if subprocess.os.name == "nt" else "")
        
        result = subprocess.run(
            ["go", "build", "-o", str(binary), str(go_file)],
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            self._compiled_cache[str(go_file)] = binary
            return binary
        else:
            raise RuntimeError(f"Go compilation failed: {result.stderr}")
    
    def get_command(self, fixture_path: str) -> list[str]:
        """Get command for pre-compiled binary."""
        go_file = Path(fixture_path)
        binary = self._compile(go_file)
        return [str(binary)]
    
    def run_case(self, fixture_path: str, timeout_ms: int = 60000) -> RunResult:
        """Run compiled binary, excluding compile time from measurement."""
        # Ensure compiled first (compile time not measured)
        try:
            binary = self._compile(Path(fixture_path))
        except RuntimeError as e:
            return RunResult(
                success=False,
                elapsed_ns=0,
                stdout="",
                stderr=str(e),
                exit_code=-1,
                error=str(e)
            )
        
        # Now measure only execution time
        try:
            start = time.perf_counter_ns()
            result = subprocess.run(
                [str(binary)],
                capture_output=True,
                text=True,
                timeout=timeout_ms / 1000
            )
            elapsed = time.perf_counter_ns() - start
            
            return RunResult(
                success=result.returncode == 0,
                elapsed_ns=elapsed,
                stdout=result.stdout.strip(),
                stderr=result.stderr.strip(),
                exit_code=result.returncode
            )
        except subprocess.TimeoutExpired:
            return RunResult(
                success=False,
                elapsed_ns=timeout_ms * 1_000_000,
                stdout="",
                stderr="",
                exit_code=-1,
                error="Timeout"
            )
        except Exception as e:
            return RunResult(
                success=False,
                elapsed_ns=0,
                stdout="",
                stderr=str(e),
                exit_code=-1,
                error=str(e)
            )
