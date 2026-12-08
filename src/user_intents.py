# AI-assisted implementation; see ATTRIBUTION.md.
"""Resolve explicit user choices without silently substituting another task."""
import re

NUMBERS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
}


def requested_horizon(question):
    """Return a requested forecast horizon, ignoring training/history counts."""
    q = question.lower()
    for m in re.finditer(r"\b(\d+|" + "|".join(NUMBERS) + r")[ -]months?\b", q):
        before = q[max(0, m.start() - 28) : m.start()]
        after = q[m.end() : m.end() + 30]
        if re.search(
            r"train(?:ed|ing)?(?: on| for)?\s*$|(?:past|last|history|historical|test|recorded|observed)\s*$",
            before,
        ):
            continue
        if re.match(
            r"\s*(?:of (?:data|history)|of training|training|historical|test data)",
            after,
        ):
            continue
        forecast_request = bool(
            re.search(r"forecast|outlook|predict|project|horizon|ahead|next", q)
        )
        followup = bool(re.search(r"^(?:and|what about|how about|show|try|use)", q))
        if forecast_request or followup:
            return int(m[1]) if m[1].isdigit() else NUMBERS[m[1]]
    if re.search(r"\bnext month\b", q):
        return 1
    return None


def requested_approach(question):
    q = question.lower()
    if re.search(r"improv|better|worse|benefit|compar|differ|what.*mean|how.*work", q):
        return None
    if re.search(
        r"own history|history only|only (?:the )?(?:style|past) history|without shared",
        q,
    ):
        return "history"
    if re.search(
        r"without (?:the )?(?:world|economic|macro)|no (?:world|economic|macro)|shared fashion|fashion only",
        q,
    ):
        return "cross_source"
    if re.search(
        r"(?:with|include|including|use|switch to) (?:the )?(?:world|economic|macro)|fashion \+ world",
        q,
    ):
        return "context"
    return None


def definition_kinds(question, selected):
    q = question.lower()
    search = bool(re.search(r"google trends|search|index", q))
    outfit = bool(re.search(r"outfit|percentage points?|share", q))
    if search or outfit:
        return ({"search"} if search else set()) | ({"outfit"} if outfit else set())
    return set(selected)
