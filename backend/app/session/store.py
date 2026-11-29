"""Session memory: the last turns of each conversation and the question we are waiting on.

Why: a follow-up or a one-word answer only makes sense next to what came before. It is
kept in memory only, so a restart of the server forgets it.
"""
from collections import OrderedDict, deque
from dataclasses import dataclass, field

MAX_TURNS = 10
MAX_SESSIONS = 100  # the oldest conversation is forgotten first

SESSIONS = OrderedDict()  # session_id -> Session


@dataclass
class Pending:
    """A clarification question that has not been answered yet."""

    kind: str  # source, metric, value, or detail (a question the model asked)
    original_question: str
    options: list
    message: str
    source: str = None  # the source already chosen, if any
    follow_up: bool = False
    ambiguous: tuple = ()  # for kind value: the unsure words
    limited: bool = False  # the user had already been asked something else


@dataclass
class Session:
    turns: deque = field(default_factory=lambda: deque(maxlen=MAX_TURNS))
    pending: Pending = None


def get(session_id):
    """The session for this id. Without an id nothing is remembered."""
    if not session_id:
        return Session()
    session = SESSIONS.setdefault(session_id, Session())
    SESSIONS.move_to_end(session_id)
    while len(SESSIONS) > MAX_SESSIONS:
        SESSIONS.popitem(last=False)
    return session


def last_sql(session):
    """The newest turn that ran a query, or None."""
    return next((turn for turn in reversed(session.turns) if turn["action"] == "sql"), None)


def remember(session, question, result):
    previous = last_sql(session)
    used = result.get("question_used") or question
    # a follow-up alone says little ("now only for 2017"), so keep the chain with it
    chain = f"{previous['context']}; then: {used}" if result.get("follow_up") and previous else used
    session.turns.append({
        "question": question,
        "corrected": used,
        "context": chain[-300:],
        "source": result.get("source"),
        "sql": result.get("sql"),
        "columns": result.get("columns", []),
        "action": result["action"],
    })
