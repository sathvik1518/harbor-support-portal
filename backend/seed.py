"""Demo data. Safe to run repeatedly: each user, article and ticket is added only if missing.

Run `python seed.py` by hand to do the same. Demo logins (password for all: Passw0rd!):
  admin@example.com   agent@example.com   agent2@example.com
  customer@example.com   customer2@example.com   customer3@example.com
"""
from sqlalchemy import select

from db import Base, SessionLocal, engine
from models import Article, Comment, Ticket, User
from security import hash_password

PASSWORD = "Passw0rd!"

FAQS = [
    ("How do I reset my password?", "Account", "Use **Forgot password** on the sign-in page, or open a ticket and an agent will help."),
    ("What are your support hours?", "General", "Agents reply Monday to Friday, 9:00 to 18:00. Tickets sent outside those hours are answered next working day."),
    ("Which files can I attach to a ticket?", "Tickets", "PNG, JPG, PDF, DOCX and TXT files up to 4 MB, with at most 10 per ticket."),
    ("How do I close a ticket?", "Tickets", "Open the ticket and press **Close ticket**. You can reopen it by replying."),
    ("Can I change my email address?", "Account", "Ask an agent through a ticket and we will update it after verifying your identity."),
]
ARTICLES = [
    ("Getting started with the portal", "General", "1. Create an account.\n2. Open **New ticket** and describe the problem.\n3. Track the status on **My tickets**. You get a reply from an agent here."),
    ("What do the ticket statuses mean?", "Tickets", "**Open**: waiting for an agent.\n**In progress**: an agent is working on it.\n**Resolved**: we think it is fixed. Reply to reopen.\n**Closed**: finished."),
    ("Troubleshooting login problems", "Account", "Check the email spelling, then try a password reset. After 5 wrong attempts wait 10 minutes."),
    ("Understanding your invoice", "Billing", "Invoices are issued on the 1st of each month and list every plan and add-on charge."),
]

USERS = [  # (name, email, role)
    ("Alex Admin", "admin@example.com", "admin"),
    ("Asha Agent", "agent@example.com", "agent"),
    ("Arjun Agent", "agent2@example.com", "agent"),
    ("Chris Customer", "customer@example.com", "customer"),
    ("Dana Customer", "customer2@example.com", "customer"),
    ("Evan Customer", "customer3@example.com", "customer"),
]

A, A2 = "agent@example.com", "agent2@example.com"
C1, C2, C3 = "customer@example.com", "customer2@example.com", "customer3@example.com"
# (subject, description, status, priority, customer, assignee or None, [(author, body, internal)])
TICKETS = [
    ("Cannot download my invoice", "The invoice link gives an error.", "in_progress", "high", C1, A,
     [(A, "Thanks, I am looking into it now.", False),
      (A, "Invoice service logs show a timeout; escalating to billing.", True)]),
    ("Password reset email never arrives", "I requested a reset three times and nothing came.", "open", "high", C2, None, []),
    ("How do I add a second user to my plan?", "We have a team of 4 and want everyone on one account.", "open", "low", C3, None, []),
    ("Charged twice this month", "My card shows two charges on the 1st.", "in_progress", "high", C2, A2,
     [(A2, "Sorry about that. I can see the duplicate and I am raising a refund.", False),
      (A2, "Refund approved by finance, ref RF-2041.", True),
      (C2, "Thank you, I will watch for it.", False)]),
    ("Dark mode request", "Please add a dark theme, the white is hard on my eyes at night.", "open", "low", C1, None, []),
    ("App is slow on mobile", "Pages take about 10 seconds to open on my phone.", "in_progress", "medium", C3, A,
     [(A, "Which phone and browser are you using?", False), (C3, "Pixel 7, Chrome.", False)]),
    ("Update my company name", "Please change it to Northwind Traders Ltd.", "resolved", "medium", C2, A2,
     [(A2, "Done. Your invoices will show the new name from next month.", False)]),
    ("Cannot upload a PDF attachment", "I get an error for a 6 MB PDF.", "resolved", "medium", C1, A,
     [(A, "Files are limited to 4 MB. Please compress it and try again.", False), (C1, "Compressed, works now.", False)]),
    ("Close my old account", "I made a duplicate account by mistake.", "closed", "low", C3, A2,
     [(A2, "The duplicate has been removed.", False)]),
    ("Feature: export tickets to CSV", "It would help for our monthly report.", "closed", "low", C1, A,
     [(A, "Logged as a feature request, thanks!", False)]),
]


def seed_demo() -> None:
    from main import slugify  # reuse the same slug rule as the CMS

    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        pw = hash_password(PASSWORD)
        users = {}
        for name, email, role in USERS:
            u = db.scalar(select(User).where(User.email == email))
            if u is None:
                u = User(name=name, email=email, password_hash=pw, role=role)
                db.add(u)
                db.flush()
            users[email] = u
        admin = users["admin@example.com"]
        for kind, rows in (("faq", FAQS), ("article", ARTICLES)):
            for title, cat, text in rows:
                if db.scalar(select(Article.id).where(Article.slug == slugify(title))) is None:
                    db.add(Article(kind=kind, title=title, slug=slugify(title), category=cat, body=text,
                                   published=True, author_id=admin.id))
        for subject, desc, status, prio, cust, agent, comments in TICKETS:
            if db.scalar(select(Ticket.id).where(Ticket.subject == subject,
                                                 Ticket.customer_id == users[cust].id)) is not None:
                continue
            t = Ticket(subject=subject, description=desc, status=status, priority=prio,
                       customer_id=users[cust].id, assignee_id=users[agent].id if agent else None)
            db.add(t)
            db.flush()
            for author, text, internal in comments:
                db.add(Comment(ticket_id=t.id, author_id=users[author].id, body=text, internal=internal))
        db.commit()


if __name__ == "__main__":
    seed_demo()
    print("Seed done.")
