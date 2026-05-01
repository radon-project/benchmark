"""Python runtime adapter."""
import subprocess
import sys
from .base_adapter import BaseAdapter


class PythonAdapter(BaseAdapter):
    """Adapter for the Python runtime (baseline)."""
    
    @property
    def id(self) -> str:
        return "python"
    
    @property
    def version(self) -> str:
        return f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    
    @property
    def capabilities(self) -> list[str]:
        return ["algorithm", "string", "array", "io"]
    
    def get_command(self, fixture_path: str) -> list[str]:
        return [sys.executable, fixture_path]
