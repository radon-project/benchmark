"""Runtime adapters for benchmarking."""
from .base_adapter import BaseAdapter, RunResult
from .radon_adapter import RadonAdapter
from .python_adapter import PythonAdapter
from .go_adapter import GoAdapter


def get_adapter(runtime_id: str) -> BaseAdapter:
    """Factory function to get adapter by runtime ID."""
    adapters = {
        "radon": RadonAdapter,
        "python": PythonAdapter,
        "go": GoAdapter,
    }
    
    if runtime_id not in adapters:
        raise ValueError(f"Unknown runtime: {runtime_id}. Available: {list(adapters.keys())}")
    
    return adapters[runtime_id]()


__all__ = [
    "BaseAdapter",
    "RunResult", 
    "RadonAdapter",
    "PythonAdapter",
    "GoAdapter",
    "get_adapter",
]
