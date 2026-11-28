"""Load and validate the feature map, the list of tickets in board/features.yaml."""

import re
from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

import yaml

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

TICKET_ID: Final = re.compile(r"(FR|SW|ENG|CR)-\d{2,}")
MODULE: Final = re.compile(r"[a-z][a-z0-9-]*")
QUESTION_ID: Final = re.compile(r"Q\d+")

TOP_LEVEL_KEYS: Final = frozenset({"version", "questions", "tickets"})
QUESTION_KEYS: Final = frozenset({"text", "answered"})
REQUIRED_KEYS: Final = frozenset({"id", "title", "module", "risk", "status", "requirement", "test"})
OPTIONAL_KEYS: Final = frozenset({"questions", "notes", "holds", "priority"})


class Risk(StrEnum):
    """How much harm a fault in the ticket could do."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Status(StrEnum):
    """Whether the owner has said the ticket may be built."""

    DRAFT = "draft"
    READY = "ready"


class Hold(StrEnum):
    """A point at which the owner has paused the ticket."""

    BUILD = "build"
    RELEASE = "release"


@dataclass(frozen=True, slots=True)
class Question:
    """An open question that blocks its tickets until it is answered."""

    id: str
    text: str
    answered: bool


@dataclass(frozen=True, slots=True)
class Ticket:
    """One unit of work on the board."""

    id: str
    title: str
    module: str
    risk: Risk
    status: Status
    requirement: str
    test: str
    questions: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    holds: tuple[Hold, ...] = ()
    priority: bool = False


@dataclass(frozen=True, slots=True)
class FeatureMap:
    """Every question and ticket, already validated."""

    questions: Mapping[str, Question]
    tickets: tuple[Ticket, ...]

    def is_blocked(self, ticket: Ticket) -> bool:
        """Return whether a question attached to the ticket is still unanswered."""
        return any(not self.questions[question].answered for question in ticket.questions)

    def is_buildable(self, ticket: Ticket) -> bool:
        """Return whether work on the ticket may start."""
        return (
            ticket.status is Status.READY
            and Hold.BUILD not in ticket.holds
            and not self.is_blocked(ticket)
        )


class FeatureMapError(ValueError):
    """The feature map breaks one or more rules; every problem is listed."""

    def __init__(self, problems: list[str]) -> None:
        """Keep the problems as a list as well as in the message."""
        super().__init__("\n".join(problems))
        self.problems = problems


def load(path: Path) -> FeatureMap:
    """Read and validate the feature map at ``path``."""
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise FeatureMapError([f"not valid YAML: {error}"]) from error
    return parse(raw)


def parse(raw: object) -> FeatureMap:
    """Validate loaded YAML and return the feature map, or raise with every problem."""
    if not isinstance(raw, dict):
        raise FeatureMapError(["the file must be a mapping with 'questions' and 'tickets'"])
    problems = [
        f"'{key}' is not a known top-level key"
        for key in sorted({str(key) for key in raw} - TOP_LEVEL_KEYS)
    ]
    questions = _questions(raw.get("questions", {}), problems)
    tickets = _tickets(raw.get("tickets", []), questions, problems)
    if problems:
        raise FeatureMapError(problems)
    return FeatureMap(questions=questions, tickets=tickets)


class _Entry:
    """One mapping from the file. Problems are recorded against its label."""

    def __init__(self, label: str, data: dict[object, object], problems: list[str]) -> None:
        self.label = label
        self.data = data
        self.problems = problems

    def fail(self, message: str) -> None:
        self.problems.append(f"{self.label}: {message}")

    def check_keys(self, required: frozenset[str], optional: frozenset[str]) -> None:
        keys = {str(key) for key in self.data}
        for missing in sorted(required - keys):
            self.fail(f"'{missing}' is missing")
        for unknown in sorted(keys - required - optional):
            self.fail(f"'{unknown}' is not a known key")

    def text(self, key: str) -> str:
        value = self.data.get(key, "")
        if isinstance(value, str) and value.strip():
            return value.strip()
        if key in self.data:
            self.fail(f"'{key}' must be text and not empty")
        return ""

    def matching(self, key: str, pattern: re.Pattern[str]) -> str:
        value = self.text(key)
        if value and not pattern.fullmatch(value):
            self.fail(f"'{key}' is '{value}', which does not match {pattern.pattern}")
        return value

    def flag(self, key: str) -> bool:
        value = self.data.get(key, False)
        if isinstance(value, bool):
            return value
        self.fail(f"'{key}' must be true or false")
        return False

    def texts(self, key: str) -> tuple[str, ...]:
        value = self.data.get(key, [])
        if isinstance(value, list) and all(isinstance(item, str) for item in value):
            return tuple(value)
        self.fail(f"'{key}' must be a list of text")
        return ()

    def choice[E: StrEnum](self, key: str, choices: type[E]) -> E | None:
        if key not in self.data:
            return None
        return self._member(key, self.data[key], choices)

    def choices[E: StrEnum](self, key: str, choices: type[E]) -> tuple[E, ...]:
        members = (self._member(key, value, choices) for value in self.texts(key))
        return tuple(member for member in members if member is not None)

    def _member[E: StrEnum](self, key: str, value: object, choices: type[E]) -> E | None:
        if isinstance(value, str) and value in choices:
            return choices(value)
        self.fail(f"'{key}' is '{value}'; it must be one of: {', '.join(choices)}")
        return None


def _entry(label: str, value: object, problems: list[str]) -> _Entry | None:
    if isinstance(value, dict):
        return _Entry(label, value, problems)
    problems.append(f"{label}: must be a mapping")
    return None


def _questions(raw: object, problems: list[str]) -> dict[str, Question]:
    if not isinstance(raw, dict):
        problems.append("'questions' must map each question ID to its details")
        return {}
    questions: dict[str, Question] = {}
    for key, value in raw.items():
        question_id = str(key)
        entry = _entry(f"question {question_id}", value, problems)
        if entry is None:
            continue
        if not QUESTION_ID.fullmatch(question_id):
            entry.fail("the ID must look like Q1")
        entry.check_keys(QUESTION_KEYS, frozenset())
        questions[question_id] = Question(
            id=question_id, text=entry.text("text"), answered=entry.flag("answered")
        )
    return questions


def _tickets(
    raw: object, questions: Mapping[str, Question], problems: list[str]
) -> tuple[Ticket, ...]:
    if not isinstance(raw, list):
        problems.append("'tickets' must be a list")
        return ()
    entries = (_entry(f"ticket {index}", item, problems) for index, item in enumerate(raw, start=1))
    tickets = tuple(_ticket(entry, questions) for entry in entries if entry is not None)
    for ticket_id, count in Counter(ticket.id for ticket in tickets).items():
        if ticket_id and count > 1:
            problems.append(f"{ticket_id}: appears {count} times")
    return tickets


def _ticket(entry: _Entry, questions: Mapping[str, Question]) -> Ticket:
    """Build the ticket, recording problems; a ticket with problems is never returned to callers."""
    entry.label = str(entry.data.get("id", entry.label))
    entry.check_keys(REQUIRED_KEYS, OPTIONAL_KEYS)
    linked = entry.texts("questions")
    for unknown in (question for question in linked if question not in questions):
        entry.fail(f"question '{unknown}' is not defined")
    return Ticket(
        id=entry.matching("id", TICKET_ID),
        title=entry.text("title"),
        module=entry.matching("module", MODULE),
        risk=entry.choice("risk", Risk) or Risk.HIGH,
        status=entry.choice("status", Status) or Status.DRAFT,
        requirement=entry.text("requirement"),
        test=entry.text("test"),
        questions=tuple(question for question in linked if question in questions),
        notes=entry.texts("notes"),
        holds=entry.choices("holds", Hold),
        priority=entry.flag("priority"),
    )
