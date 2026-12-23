"""Rule-based classifier: fills the TicketAnswers form for one ticket.

This is the baseline before the LLM node. Simple keyword rules, written
from the patterns in the 12 labeled sample tickets:

- Category comes from what the ticket is about (charge/invoice/refund ->
  billing, outage/crash -> technical, password/SSO -> account, else general).
- Priority and escalation come from impact, not politeness: an enterprise
  production outage or team-wide lockout is urgent and goes to a human;
  legal threats (chargeback, lawyer) and data-deletion requests escalate;
  a polite duplicate charge or refund stays in queue, no human needed.
- Sentiment is a rough read of tone words; queue follows category.
"""
from app.tickets import (
    Category,
    CustomerTier,
    Priority,
    Queue,
    Sentiment,
    Ticket,
    TicketAnswers,
)

QUEUE_BY_CATEGORY = {
    Category.BILLING: Queue.BILLING,
    Category.TECHNICAL: Queue.TECHNICAL,
    Category.ACCOUNT: Queue.ACCOUNT,
    Category.GENERAL: Queue.GENERAL,
}


def _has(text: str, words: list[str]) -> bool:
    return any(word in text for word in words)


def classify(ticket: Ticket) -> TicketAnswers:
    """Fill the answer form for one ticket."""
    text = (ticket.subject + " " + ticket.body).lower()
    enterprise = ticket.customer_tier == CustomerTier.ENTERPRISE

    # --- category: what is this about? ---
    # SSO / sign-in counts as technical when it is a team-wide breakage,
    # account when it is one person locked out.
    if _has(text, ["sso", "outage", "production is down", "500", "crash", "failing"]):
        category = Category.TECHNICAL
    elif _has(text, ["charge", "charged", "invoice", "refund", "card", "billing"]):
        category = Category.BILLING
    elif _has(text, ["password", "locked out", "login", "sign in", "delete all my data", "cancel my account"]):
        category = Category.ACCOUNT
    else:
        category = Category.GENERAL

    # --- sentiment: rough tone read ---
    if _has(text, ["love", "great app"]):
        sentiment = Sentiment.POSITIVE
    elif _has(text, ["fraud", "patience is gone", "annoying", "losing sales", "locked out"]):
        sentiment = Sentiment.NEGATIVE
    else:
        sentiment = Sentiment.NEUTRAL
    # A locked-out free user who stays polite reads neutral, not negative.
    if category == Category.ACCOUNT and not _has(text, ["fraud", "patience is gone"]):
        sentiment = Sentiment.NEUTRAL
    if _has(text, ["sso", "outage", "production is down"]):
        sentiment = Sentiment.NEGATIVE

    # --- priority + escalation: impact decides ---
    escalate = False
    reason = None

    if enterprise and _has(text, ["outage", "production is down", "sso", "locked out"]):
        # Enterprise production outage / team-wide lockout: urgent, human.
        priority = Priority.URGENT
        escalate = True
        reason = "Enterprise-wide outage or lockout; a human must take this"
    elif _has(text, ["chargeback", "lawyer"]):
        priority = Priority.HIGH
        escalate = True
        reason = "Legal threat and chargeback risk; a human should handle this"
    elif _has(text, ["delete all my data", "permanently delete"]):
        priority = Priority.HIGH
        escalate = True
        reason = "Personal data deletion is a legal/compliance request a human must handle"
    elif enterprise and category == Category.BILLING:
        # Enterprise billing with a deadline (audit, tax ID) is high,
        # but the billing team can handle it without escalation.
        priority = Priority.HIGH
    elif category == Category.GENERAL:
        priority = Priority.LOW
    else:
        priority = Priority.NORMAL

    return TicketAnswers(
        category=category,
        priority=priority,
        sentiment=sentiment,
        queue=QUEUE_BY_CATEGORY[category],
        escalate=escalate,
        escalation_reason=reason,
    )
