"""Browser end-to-end test: customer, agent and admin use the real UI.

Needs the app running (API on :8000, frontend on :5173) with demo data, then:
    pytest e2e -q            (add --headed to watch it)
"""
import os
import time

from playwright.sync_api import Page, expect

BASE = os.getenv("PORTAL_URL", "http://localhost:5173")
PASSWORD = "Passw0rd!"
PNG = bytes.fromhex("89504e470d0a1a0a") + b"\x00" * 40


def sign_in(page: Page, email: str, password: str = PASSWORD):
    page.goto(f"{BASE}/login")
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password").fill(password)
    page.get_by_role("button", name="Sign in").click()


def sign_out(page: Page):
    page.get_by_role("button", name="Sign out").click()
    expect(page.get_by_role("link", name="Sign in")).to_be_visible()


def test_full_support_journey(page: Page, tmp_path):
    stamp = str(int(time.time()))
    email = f"e2e{stamp}@example.com"
    subject = f"Cannot export report {stamp}"

    # --- public pages work without signing in
    page.goto(BASE)
    expect(page.get_by_role("heading", name="How can we help?")).to_be_visible()
    page.get_by_role("link", name="FAQ", exact=True).click()
    expect(page.get_by_text("How do I reset my password?")).to_be_visible()
    page.get_by_role("link", name="Knowledge base").click()
    page.get_by_label("Search articles").fill("statuses")
    page.get_by_role("link", name="What do the ticket statuses mean?").click()
    expect(page.get_by_role("heading", name="What do the ticket statuses mean?")).to_be_visible()

    # --- protected page redirects an anonymous visitor to the login page
    page.goto(f"{BASE}/tickets")
    expect(page).to_have_url(f"{BASE}/login")

    # --- customer registers and opens a ticket with a valid attachment
    page.goto(f"{BASE}/register")
    page.get_by_label("Name").fill("E2E Customer")
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password").fill(PASSWORD)
    page.get_by_role("button", name="Register").click()
    expect(page.get_by_role("heading", name="My tickets")).to_be_visible()
    page.get_by_role("link", name="New ticket").first.click()
    page.get_by_label("Subject").fill(subject)
    page.get_by_label("Describe the problem").fill("The export button does nothing.")
    shot = tmp_path / "screenshot.png"
    shot.write_bytes(PNG)
    page.get_by_label("Attachments (optional)").set_input_files(str(shot))
    page.get_by_role("button", name="Submit ticket").click()
    expect(page.get_by_role("heading", name=subject)).to_be_visible()
    expect(page.get_by_role("button", name="screenshot.png")).to_be_visible()

    # --- secure upload: a disallowed file type is refused in the browser
    bad = tmp_path / "run.exe"
    bad.write_bytes(b"MZ" + b"\x00" * 30)
    page.locator("label.inline input[type=file]").set_input_files(str(bad))
    expect(page.get_by_role("alert")).to_contain_text("type not allowed")

    # --- customer cannot reach staff pages
    page.goto(f"{BASE}/staff")
    expect(page.get_by_role("heading", name="No access")).to_be_visible()
    sign_out(page)

    # --- agent sees the ticket, takes it, writes an internal note and a public reply
    sign_in(page, "agent@example.com")
    expect(page.get_by_role("heading", name="Dashboard")).to_be_visible()
    page.get_by_role("link", name="Ticket queue", exact=True).click()
    page.get_by_label("Search tickets").fill(stamp)
    page.get_by_role("link", name=subject).click()
    page.get_by_label("Assignee").select_option(label="Asha Agent")
    page.get_by_label("Your reply").fill("Private: check the export service logs.")
    page.get_by_label("Internal note").check()
    page.get_by_role("button", name="Send reply").click()
    expect(page.locator(".msg.internal")).to_have_count(1)  # saved; wait before the next reply
    expect(page.get_by_label("Internal note")).not_to_be_checked()
    page.get_by_label("Your reply").fill("Hi, we are looking into the export problem.")
    page.get_by_role("button", name="Send reply").click()
    expect(page.locator(".msg:not(.internal) .rich")).to_have_text("Hi, we are looking into the export problem.")
    page.get_by_label("Status").select_option("resolved")
    expect(page.get_by_label("Status")).to_have_value("resolved")

    # --- agent publishes a new FAQ through the CMS
    faq_title = f"Why can't I export? {stamp}"
    page.get_by_role("link", name="Manage content", exact=True).click()
    page.get_by_role("link", name="New entry", exact=True).click()
    page.get_by_label("Question").fill(faq_title)
    page.get_by_label("Category").fill("Reports")
    page.get_by_label("Answer").fill("Exports need the **Reports** permission.")
    page.get_by_label("Published").check()
    page.get_by_role("button", name="Save").click()
    expect(page.get_by_role("link", name=faq_title)).to_be_visible()
    sign_out(page)

    # --- customer sees the public reply but NOT the internal note, and the new FAQ is public
    sign_in(page, email)
    page.get_by_role("link", name=subject).click()
    expect(page.get_by_text("we are looking into the export problem")).to_be_visible()
    expect(page.get_by_text("check the export service logs")).to_have_count(0)
    page.goto(f"{BASE}/faq")
    expect(page.get_by_text(faq_title)).to_be_visible()
    page.get_by_role("link", name="My tickets", exact=True).click()
    page.get_by_role("link", name=subject).click()
    page.get_by_role("button", name="Close ticket").click()
    expect(page.get_by_text("This ticket is closed.")).to_be_visible()
    sign_out(page)

    # --- admin manages user roles
    sign_in(page, "admin@example.com")
    page.get_by_role("link", name="Users", exact=True).click()
    expect(page.get_by_role("cell", name=email)).to_be_visible()
    expect(page.get_by_label("Role of Alex Admin")).to_be_disabled()  # cannot demote yourself


def test_wrong_password_shows_error(page: Page):
    sign_in(page, "customer@example.com", "wrong-password")
    expect(page.get_by_role("alert")).to_contain_text("Wrong email or password")

