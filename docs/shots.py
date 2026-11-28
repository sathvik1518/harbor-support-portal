"""Captures the screenshots used in the submission document (app must be running with fresh demo data)."""
import sys
from playwright.sync_api import sync_playwright

B = "http://localhost:5173"
out = sys.argv[1]
PNG = bytes.fromhex("89504e470d0a1a0a") + b"\x00" * 40


def login(pg, email):
    pg.goto(B + "/login")
    pg.get_by_label("Email").fill(email)
    pg.get_by_label("Password").fill("Passw0rd!")
    pg.get_by_role("button", name="Sign in").click()
    pg.wait_for_url(lambda u: "/login" not in u)


def sign_out(pg):
    pg.get_by_role("button", name="Sign out").click()
    pg.get_by_role("link", name="Sign in").wait_for()


with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1360, "height": 820})
    pg.goto(B); pg.wait_for_selector(".faq"); pg.screenshot(path=f"{out}/01-home.png")
    pg.goto(B + "/faq"); pg.locator("details.faq").first.click(); pg.screenshot(path=f"{out}/02-faq.png")
    pg.goto(B + "/login"); pg.screenshot(path=f"{out}/03-login.png")

    login(pg, "customer@example.com"); pg.wait_for_selector("table"); pg.screenshot(path=f"{out}/04-customer-tickets.png")
    pg.goto(B + "/tickets/new")
    pg.get_by_label("Subject").fill("Error when exporting my report")
    pg.get_by_label("Describe the problem").fill("Clicking Export does nothing. Screenshot attached.")
    open(f"{out}/shot.png", "wb").write(PNG)
    pg.get_by_label("Attachments (optional)").set_input_files(f"{out}/shot.png")
    pg.screenshot(path=f"{out}/05-new-ticket.png")
    pg.get_by_role("button", name="Submit ticket").click()
    pg.wait_for_selector(".props"); pg.screenshot(path=f"{out}/06-customer-ticket.png")
    bad = f"{out}/run.exe"; open(bad, "wb").write(b"MZ" + b"\x00" * 30)
    pg.locator("input[type=file]").last.set_input_files(bad)
    pg.get_by_role("alert").wait_for(); pg.screenshot(path=f"{out}/07-upload-blocked.png")
    pg.goto(B + "/staff"); pg.get_by_role("heading", name="No access").wait_for(); pg.screenshot(path=f"{out}/08-rbac-denied.png")
    sign_out(pg)

    login(pg, "agent@example.com"); pg.wait_for_selector(".kpis"); pg.screenshot(path=f"{out}/09-agent-dashboard.png")
    pg.get_by_role("link", name="Ticket queue", exact=True).click(); pg.wait_for_selector("table"); pg.screenshot(path=f"{out}/10-agent-queue.png")
    pg.get_by_role("link", name="Error when exporting my report").click(); pg.wait_for_selector(".props")
    pg.get_by_label("Assignee").select_option(label="Asha Agent")
    pg.get_by_label("Your reply").fill("Checked the export service logs: the report template is missing.")
    pg.get_by_label("Internal note").check()
    pg.get_by_role("button", name="Send reply").click(); pg.locator(".msg.internal").wait_for()
    pg.get_by_label("Your reply").fill("Hi Chris, thanks for the screenshot. We are fixing the export now.")
    pg.get_by_role("button", name="Send reply").click()
    pg.locator(".msg:not(.internal) .rich").wait_for(); pg.screenshot(path=f"{out}/11-agent-ticket.png")
    pg.get_by_role("link", name="Manage content", exact=True).click(); pg.wait_for_selector("table"); pg.screenshot(path=f"{out}/12-cms-list.png")
    pg.get_by_role("link", name="New entry", exact=True).click()
    pg.get_by_label("Question").fill("How do I export a report?")
    pg.get_by_label("Category").fill("Reports")
    pg.get_by_label("Answer").fill("Open **Reports**, pick a range and press Export.\n\nExports are ready in a minute.")
    pg.get_by_label("Published").check(); pg.screenshot(path=f"{out}/13-cms-editor.png")
    sign_out(pg)

    login(pg, "customer@example.com")
    pg.get_by_role("link", name="Error when exporting my report").click(); pg.wait_for_selector(".msg")
    pg.screenshot(path=f"{out}/14-customer-sees-reply.png")
    sign_out(pg)

    login(pg, "admin@example.com"); pg.goto(B + "/admin/users"); pg.wait_for_selector("table")
    pg.screenshot(path=f"{out}/15-admin-users.png")
    b.close()
