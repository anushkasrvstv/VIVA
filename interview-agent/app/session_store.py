from dataclasses import dataclass, field
from typing import List, Set, Dict, Any, Optional

@dataclass
class SessionState:
    """
    Internal dataclass to track the state of an active interview session.
    """
    session_id: str
    candidate_id: str
    status: str  # "in_progress" | "complete"
    current_question_id: str
    question_counter: int = 1
    turn_history: List[Dict[str, Any]] = field(default_factory=list)  # list of { question, answer?, evaluation? }
    planned_days: List[int] = field(default_factory=list)
    questions_asked: Set[str] = field(default_factory=set)  # set of question_ids asked
    days_covered: Set[int] = field(default_factory=set)    # set of day integers covered
    report: Optional[Any] = None

class SessionStore:
    """
    An in-memory session store managing SessionState instances.
    """
    def __init__(self) -> None:
        self._sessions: Dict[str, SessionState] = {}

    def create(self, session_id: str, session: SessionState) -> SessionState:
        """
        Creates a new session in the store.
        """
        self._sessions[session_id] = session
        return session

    def get(self, session_id: str) -> Optional[SessionState]:
        """
        Retrieves session data by session_id.
        """
        return self._sessions.get(session_id)

    def update(self, session_id: str, session: SessionState) -> Optional[SessionState]:
        """
        Updates an existing session in the store.
        """
        if session_id in self._sessions:
            self._sessions[session_id] = session
            return session
        return None

# Export a single instance to be used across the application
session_store = SessionStore()
