import json
import os
from typing import Dict, Any, List, Optional

# Default file paths relative to this file
DEFAULT_CANDIDATES_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "data", "candidates.json")
)
DEFAULT_CURRICULUM_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "data", "curriculum.json")
)

# Global caches so we don't have to keep reloading
_candidates: Optional[List[Dict[str, Any]]] = None
_curriculum: Optional[Dict[str, Any]] = None

def load_candidates(path: str = DEFAULT_CANDIDATES_PATH) -> List[Dict[str, Any]]:
    """Loads candidates from JSON file path."""
    global _candidates
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
        if isinstance(data, dict):
            _candidates = [data]
        elif isinstance(data, list):
            _candidates = data
        else:
            _candidates = []
    return _candidates

def load_curriculum(path: str = DEFAULT_CURRICULUM_PATH) -> Dict[str, Any]:
    """Loads curriculum from JSON file path."""
    global _curriculum
    with open(path, "r", encoding="utf-8") as f:
        _curriculum = json.load(f)
    return _curriculum

def get_candidate(id: str) -> Optional[Dict[str, Any]]:
    """
    Retrieves a candidate by ID.
    Loads candidates using default path if cache is empty.
    """
    global _candidates
    if _candidates is None:
        load_candidates()
    
    # Check if _candidates is loaded successfully
    if _candidates:
        for candidate in _candidates:
            if candidate.get("candidateId") == id:
                return candidate
    return None

def get_day(curriculum: Any, day: int) -> Optional[Dict[str, Any]]:
    """
    Retrieves a day object from curriculum.
    The curriculum can be a dictionary containing a list of days under 'curriculum'
    or directly a list of day objects.
    """
    days = curriculum
    if isinstance(curriculum, dict) and "curriculum" in curriculum:
        days = curriculum["curriculum"]
    
    if isinstance(days, list):
        for d in days:
            if d.get("day") == day:
                return d
    return None
