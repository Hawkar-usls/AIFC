"""FLOW R1: advisory operational navigation, never an AIFC evidence gate.

No target bytes, candidate bytes, matches, entropy parameters or verifier grades
enter this API. Never use a recommendation to omit an initiated trial.
"""
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Option:
    name: str
    cost: int
    available: bool


@dataclass(frozen=True)
class Feedback:
    option: str
    verified_operational_success: bool
    receipt: str  # caller-supplied provenance; not an authentication proof


@dataclass(frozen=True)
class Decision:
    action: str
    option: str | None
    cost: int
    reason: str


def advise(options: tuple[Option, ...], history: tuple[Feedback, ...],
           remaining: int, *, authorized: bool, cancelled: bool,
           trial_open: bool, free_only_confirmed: bool) -> Decision:
    """Suggest only pre-slot diagnostics or operational continuation.

    Caller must independently authenticate receipts and enforce authorization,
    append every trial terminal, and enforce actual resource limits.
    """
    if type(remaining) is not int or remaining < 0:
        raise ValueError("invalid budget")
    if any(type(x) is not bool for x in
           (authorized, cancelled, trial_open, free_only_confirmed)):
        raise ValueError("invalid control flags")
    if cancelled or not authorized or not free_only_confirmed or remaining == 0:
        return Decision("stop", None, 0, "record terminal if a trial is open")
    if trial_open:
        return Decision("continue", None, 0, "frozen protocol only; no policy changes")
    ids = [x.name for x in options]
    if (len(set(ids)) != len(ids) or any(not x.name or type(x.cost) is not int
            or x.cost <= 0 or type(x.available) is not bool for x in options)):
        raise ValueError("invalid option catalog")
    receipts = set()
    for x in history:
        if (x.option not in ids or type(x.verified_operational_success) is not bool
                or not x.receipt or x.receipt in receipts):
            raise ValueError("invalid or repeated feedback")
        receipts.add(x.receipt)
    eligible = [x for x in options if x.available and x.cost <= remaining]
    if not eligible:
        return Decision("defer", None, 0, "no currently eligible diagnostic")
    # Bounded exploration: at most one initial probe per catalog option.
    for x in sorted(eligible, key=lambda x: (x.cost, x.name)):
        if not any(h.option == x.name for h in history):
            return Decision("probe", x.name, x.cost, "unobserved diagnostic")
    # Discount old experience by using the last eight verified observations.
    def score(x):
        recent = [h for h in history if h.option == x.name][-8:]
        return Fraction(1 + sum(h.verified_operational_success for h in recent),
                        (2 + len(recent)) * x.cost)
    chosen = min(eligible, key=lambda x: (-score(x), x.cost, x.name))
    action = "switch" if history and history[-1].option != chosen.name else "exploit"
    return Decision(action, chosen.name, chosen.cost, "recent verified utility per cost")
