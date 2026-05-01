"""Radon language runtime adapter."""
import subprocess
import sys
from pathlib import Path
from .base_adapter import BaseAdapter


class RadonAdapter(BaseAdapter):
    """Adapter for the Radon programming language."""
    
    def __init__(self, radon_path: str = None):
        if radon_path:
            self.radon_path = Path(radon_path).resolve()
        else:
            # Default: look for radon.py relative to benchmarks folder
            # benchmarks/adapters/radon_adapter.py -> ../../radon/radon.py
            self.radon_path = (Path(__file__).parent.parent.parent / "radon" / "radon.py").resolve()
        
        if not self.radon_path.exists():
            raise FileNotFoundError(f"Radon interpreter not found at: {self.radon_path}")
    
    @property
    def id(self) -> str:
        return "radon"
    
    @property
    def version(self) -> str:
        try:
            result = subprocess.run(
                [sys.executable, str(self.radon_path), "--version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            return result.stdout.strip() or "unknown"
        except:
            return "unknown"
    
    @property
    def capabilities(self) -> list[str]:
        return ["algorithm", "string", "array", "io", "interop"]
    
    def get_command(self, fixture_path: str) -> list[str]:
        return [sys.executable, str(self.radon_path), fixture_path]
