"""Base adapter interface for benchmark runtimes."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional
import subprocess
import time


@dataclass
class RunResult:
    """Result of a single benchmark run."""
    success: bool
    elapsed_ns: int
    stdout: str
    stderr: str
    exit_code: int
    error: Optional[str] = None


class BaseAdapter(ABC):
    """Abstract base class for runtime adapters."""
    
    @property
    @abstractmethod
    def id(self) -> str:
        """Stable runtime identifier."""
        pass
    
    @property
    @abstractmethod
    def version(self) -> str:
        """Runtime version string."""
        pass
    
    @property
    @abstractmethod
    def capabilities(self) -> list[str]:
        """List of supported scenario families."""
        pass
    
    def prepare(self, context: dict) -> None:
        """Optional setup hook before running scenarios."""
        pass
    
    @abstractmethod
    def get_command(self, fixture_path: str) -> list[str]:
        """Get the command to run a fixture file."""
        pass
    
    def run_case(self, fixture_path: str, timeout_ms: int = 60000) -> RunResult:
        """Execute one benchmark case and return timing result."""
        cmd = self.get_command(fixture_path)
        
        try:
            start = time.perf_counter_ns()
            result = subprocess.run(
                cmd,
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
    
    def validate_output(self, result: RunResult, expected: Optional[str] = None, 
                       expected_contains: Optional[str] = None) -> bool:
        """Verify output correctness."""
        if not result.success:
            return False
        
        if expected is not None:
            return result.stdout.strip() == expected.strip()
        
        if expected_contains is not None:
            return expected_contains in result.stdout
        
        return True
