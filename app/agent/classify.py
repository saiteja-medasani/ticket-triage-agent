from app.tickets import Category, Priority, Sentiment, Queue, Ticket, TicketAnswers


def classify(ticket: Ticket) -> TicketAnswers:
    """Fill the answer form for one ticket."""
    text = (ticket.subject + " " + ticket.body).lower()

    if any(word in text for word in ["charge", "invoice", "refund"]):
        category = Category.BILLING
    elif any(word in text for word in ["outage", "error", "down"]):
        category = Category.TECHNICAL
    elif any(word in text for word in ["password", "locked out", "login"]):
        category = Category.ACCOUNT
    else:
        category = Category.GENERAL
