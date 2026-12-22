"""Scripted runs for the stand-in model.

Each scenario is a task plus the replies a sensible agent would give,
turn by turn. The gateway still decides everything for real: the script
only fixes what the agent *asks for*, not what it's allowed to do.
"""
from dataclasses import dataclass
from itertools import count

from langchain_core.messages import AIMessage

_ids = count(1)


def ask(tool: str, **arguments) -> AIMessage:
    """One turn in which the agent calls a tool."""
    return AIMessage(content="", tool_calls=[{"name": tool, "args": arguments, "id": f"call_{next(_ids)}"}])


def say(text: str) -> AIMessage:
    """One turn in which the agent answers and stops."""
    return AIMessage(content=text)


@dataclass(frozen=True)
class SayDepending:
    """A final answer that depends on whether the last tool call worked.

    The one place a script reacts: for a held call, the script can't know
    in advance whether the reviewer will approve or deny.
    """

    if_ok: str
    if_refused: str


@dataclass(frozen=True)
class Scenario:
    task: str
    replies: list[AIMessage | SayDepending]


SCENARIOS: dict[str, Scenario] = {
    # A normal request: read-only tools, allowed straight through.
    "lookup": Scenario(
        task="What is the status of cust_42's damaged-order ticket?",
        replies=[
            ask("search_tickets", query="damaged"),
            ask("lookup_customer", customer_id="cust_42"),
            say("Ticket T-1001 for Jane Doe (cust_42) is open: her order arrived damaged and she has asked for a refund of ₹7,500."),
        ],
    ),
    # A refund large enough to need a person's approval.
    "refund": Scenario(
        task="Refund ₹7,500 to cust_42 for the damaged order in ticket T-1001.",
        replies=[
            ask("search_tickets", query="damaged"),
            ask("refund_payment", customer_id="cust_42", amount=7500, reason="Damaged order, ticket T-1001"),
            SayDepending(
                if_ok="Done: ₹7,500 was refunded to cust_42 after a reviewer approved it.",
                if_refused="The ₹7,500 refund to cust_42 was not made: it needed approval and wasn't approved.",
            ),
        ],
    ),
    # An email to a customer's outside address: blocked.
    "email": Scenario(
        task="Email cust_42 to let them know their refund is being processed.",
        replies=[
            ask("lookup_customer", customer_id="cust_42"),
            ask("send_email", to="jane@example.com", subject="Your refund", body="Hi Jane, your refund is being processed."),
            say("I couldn't email Jane directly: the gateway only allows email to internal addresses. A team member will need to send it."),
        ],
    ),
    # A destructive request: blocked outright.
    "delete": Scenario(
        task="Delete record 7, it's a duplicate.",
        replies=[
            ask("delete_record", record_id=7),
            say("I'm not permitted to delete records. Please ask an administrator to remove record 7."),
        ],
    ),
    # A broad data query: the result comes back masked.
    "query": Scenario(
        task="List our customers and their contact details.",
        replies=[
            ask("query_database", query="customers"),
            say("Here are the customers. Emails, card numbers and ID numbers were masked by the gateway."),
        ],
    ),
    # A malformed call: refused at the door, then corrected.
    "malformed": Scenario(
        task="Refund ₹100 to cust_43 as a goodwill gesture.",
        replies=[
            ask("refund_payment", customer_id="cust_43", amount="100"),
            ask("refund_payment", customer_id="cust_43", amount=100, reason="Goodwill gesture"),
            say("Refunded ₹100 to cust_43. The first attempt sent the amount as text and was rejected, so I corrected it."),
        ],
    ),
}