"""Customer Support Portal API (FastAPI + PostgreSQL).

Roles: customer (own tickets), agent (all tickets, replies, CMS), admin (agent + users).
"""
import os
import re
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import uploads
from db import Base, engine, get_db
from models import Article, Attachment, Comment, Ticket, User
from security import current_user, hash_password, make_token, require_roles, verify_password

Status = Literal["open", "in_progress", "resolved", "closed"]
Priority = Literal["low", "medium", "high"]
Kind = Literal["faq", "article"]
STAFF = ("agent", "admin")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    if os.getenv("SEED_DEMO", "1") == "1":
        import seed
        seed.seed_demo()
    yield


app = FastAPI(title="Support Portal API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- schemas ----------
class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)  # bcrypt reads at most 72 bytes


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TicketIn(BaseModel):
    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=3, max_length=5000)
    priority: Priority = "medium"


class TicketPatch(BaseModel):
    status: Status | None = None
    priority: Priority | None = None
    assignee_id: int | None = None
    unassign: bool = False


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=5000)
    internal: bool = False


class ArticleIn(BaseModel):
    kind: Kind = "article"
    title: str = Field(min_length=3, max_length=200)
    category: str = Field(default="General", min_length=1, max_length=80)
    body: str = Field(min_length=1)
    published: bool = False


class RoleIn(BaseModel):
    role: Literal["customer", "agent", "admin"]


# ---------- serializers ----------
def user_out(u: User | None):
    return None if u is None else {"id": u.id, "name": u.name, "email": u.email, "role": u.role}


def ticket_out(t: Ticket, viewer: User, detail: bool = False):
    out = {
        "id": t.id, "subject": t.subject, "description": t.description, "status": t.status,
        "priority": t.priority, "customer": user_out(t.customer), "assignee": user_out(t.assignee),
        "created_at": t.created_at, "updated_at": t.updated_at,
    }
    if detail:
        staff = viewer.role in STAFF
        out["comments"] = [
            {"id": c.id, "body": c.body, "internal": c.internal, "created_at": c.created_at,
             "author": user_out(c.author)}
            for c in t.comments if staff or not c.internal  # customers never see internal notes
        ]
        out["attachments"] = [
            {"id": a.id, "filename": a.filename, "size": a.size, "content_type": a.content_type,
             "created_at": a.created_at}
            for a in t.attachments
        ]
    return out


def article_out(a: Article, full: bool = True):
    out = {"id": a.id, "kind": a.kind, "title": a.title, "slug": a.slug, "category": a.category,
           "published": a.published, "updated_at": a.updated_at}
    if full:
        out["body"] = a.body
    return out


def slugify(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:80] or "article"


def unique_slug(db: Session, title: str, ignore_id: int | None = None) -> str:
    base, slug, n = slugify(title), slugify(title), 2
    while True:
        found = db.scalar(select(Article.id).where(Article.slug == slug))
        if found is None or found == ignore_id:
            return slug
        slug, n = f"{base}-{n}", n + 1


def load_ticket(db: Session, ticket_id: int, user: User) -> Ticket:
    """404 (not 403) when a customer asks for someone else's ticket, so ids do not leak."""
    t = db.get(Ticket, ticket_id)
    if t is None or (user.role not in STAFF and t.customer_id != user.id):
        raise HTTPException(404, "Ticket not found")
    return t


# ---------- auth ----------
@app.get("/api/health")
def health():
    return {"ok": True}


@app.post("/api/auth/register", status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    user = User(name=body.name.strip(), email=body.email.lower(),
                password_hash=hash_password(body.password), role="customer")  # never from client
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "That email is already registered")
    return {"token": make_token(user), "user": user_out(user)}


@app.post("/api/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")  # same message for both cases
    return {"token": make_token(user), "user": user_out(user)}


@app.get("/api/auth/me")
def me(user: User = Depends(current_user)):
    return user_out(user)


# ---------- tickets ----------
@app.get("/api/tickets")
def list_tickets(
    status: Status | None = None,
    mine: bool = False,
    q: str | None = Query(None, max_length=100),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Ticket).order_by(Ticket.updated_at.desc())
    if user.role not in STAFF:
        stmt = stmt.where(Ticket.customer_id == user.id)
    elif mine:
        stmt = stmt.where(Ticket.assignee_id == user.id)
    if status:
        stmt = stmt.where(Ticket.status == status)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Ticket.subject.ilike(like), Ticket.description.ilike(like)))
    return [ticket_out(t, user) for t in db.scalars(stmt)]


@app.post("/api/tickets", status_code=201)
def create_ticket(body: TicketIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = Ticket(subject=body.subject.strip(), description=body.description.strip(),
               priority=body.priority, customer_id=user.id)
    db.add(t)
    db.commit()
    return ticket_out(t, user, detail=True)


@app.get("/api/tickets/{ticket_id}")
def get_ticket(ticket_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return ticket_out(load_ticket(db, ticket_id, user), user, detail=True)


@app.patch("/api/tickets/{ticket_id}")
def update_ticket(ticket_id: int, body: TicketPatch, user: User = Depends(current_user),
                  db: Session = Depends(get_db)):
    t = load_ticket(db, ticket_id, user)
    if user.role not in STAFF:
        # a customer may only close their own ticket
        if body.status != "closed" or body.priority or body.assignee_id or body.unassign:
            raise HTTPException(403, "Customers can only close their own ticket")
        t.status = "closed"
    else:
        if body.status:
            t.status = body.status
        if body.priority:
            t.priority = body.priority
        if body.unassign:
            t.assignee_id = None
        elif body.assignee_id is not None:
            assignee = db.get(User, body.assignee_id)
            if assignee is None or assignee.role not in STAFF:
                raise HTTPException(400, "Assignee must be an agent or admin")
            t.assignee_id = assignee.id
    db.commit()
    return ticket_out(t, user, detail=True)


@app.post("/api/tickets/{ticket_id}/comments", status_code=201)
def add_comment(ticket_id: int, body: CommentIn, user: User = Depends(current_user),
                db: Session = Depends(get_db)):
    t = load_ticket(db, ticket_id, user)
    if user.role not in STAFF and body.internal:
        raise HTTPException(403, "Only agents can write internal notes")
    if t.status == "closed" and user.role not in STAFF:
        raise HTTPException(409, "Ticket is closed")
    db.add(Comment(ticket_id=t.id, author_id=user.id, body=body.body.strip(), internal=body.internal))
    # an agent reply moves a fresh ticket forward; a customer reply reopens a resolved one.
    # Conditional UPDATE: it only fires if the status is still what we expect, so it can
    # never overwrite a status an agent changed a moment ago.
    if user.role in STAFF and not body.internal:
        db.execute(update(Ticket).where(Ticket.id == t.id, Ticket.status == "open").values(status="in_progress"))
    elif user.role not in STAFF:
        db.execute(update(Ticket).where(Ticket.id == t.id, Ticket.status == "resolved").values(status="open"))
    db.commit()
    db.refresh(t)
    return ticket_out(t, user, detail=True)


@app.post("/api/tickets/{ticket_id}/attachments", status_code=201)
async def add_attachment(ticket_id: int, file: UploadFile = File(...),
                         user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = load_ticket(db, ticket_id, user)
    if len(t.attachments) >= 10:
        raise HTTPException(409, "A ticket can have at most 10 attachments")
    saved = await uploads.save_upload(file)
    a = Attachment(ticket_id=t.id, uploaded_by=user.id, **saved)
    db.add(a)
    db.commit()
    return {"id": a.id, "filename": a.filename, "size": a.size, "content_type": a.content_type}


@app.get("/api/attachments/{attachment_id}/download")
def download_attachment(attachment_id: int, user: User = Depends(current_user),
                        db: Session = Depends(get_db)):
    a = db.get(Attachment, attachment_id)
    if a is None:
        raise HTTPException(404, "Attachment not found")
    load_ticket(db, a.ticket_id, user)  # same access rule as the ticket
    # attachment disposition + nosniff: the browser downloads it and never runs it as a page
    return Response(a.data, media_type=a.content_type, headers={
        "X-Content-Type-Options": "nosniff",
        "Content-Disposition": f'attachment; filename="{a.filename}"'})


# ---------- dashboard ----------
@app.get("/api/stats")
def stats(user: User = Depends(require_roles(*STAFF)), db: Session = Depends(get_db)):
    counts = dict(db.execute(select(Ticket.status, func.count()).group_by(Ticket.status)).all())
    return {
        "by_status": {s: counts.get(s, 0) for s in ("open", "in_progress", "resolved", "closed")},
        "total": sum(counts.values()),
        "unassigned": db.scalar(select(func.count()).select_from(Ticket).where(
            Ticket.assignee_id.is_(None), Ticket.status.in_(("open", "in_progress")))),
        "mine": db.scalar(select(func.count()).select_from(Ticket).where(
            Ticket.assignee_id == user.id, Ticket.status.in_(("open", "in_progress")))),
    }


@app.get("/api/agents")
def agents(user: User = Depends(require_roles(*STAFF)), db: Session = Depends(get_db)):
    return [user_out(u) for u in db.scalars(select(User).where(User.role.in_(STAFF)).order_by(User.name))]


# ---------- knowledge base: public reading ----------
@app.get("/api/articles")
def list_articles(kind: Kind | None = None, q: str | None = Query(None, max_length=100),
                  db: Session = Depends(get_db)):
    stmt = select(Article).where(Article.published.is_(True)).order_by(Article.category, Article.title)
    if kind:
        stmt = stmt.where(Article.kind == kind)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Article.title.ilike(like), Article.body.ilike(like)))
    return [article_out(a) for a in db.scalars(stmt)]


@app.get("/api/articles/{slug}")
def get_article(slug: str, db: Session = Depends(get_db)):
    a = db.scalar(select(Article).where(Article.slug == slug, Article.published.is_(True)))
    if a is None:
        raise HTTPException(404, "Article not found")
    return article_out(a)


# ---------- CMS: agents and admins manage content ----------
@app.get("/api/cms/articles")
def cms_list(user: User = Depends(require_roles(*STAFF)), db: Session = Depends(get_db)):
    return [article_out(a) for a in db.scalars(select(Article).order_by(Article.updated_at.desc()))]


@app.post("/api/cms/articles", status_code=201)
def cms_create(body: ArticleIn, user: User = Depends(require_roles(*STAFF)), db: Session = Depends(get_db)):
    a = Article(**body.model_dump(), slug=unique_slug(db, body.title), author_id=user.id)
    db.add(a)
    db.commit()
    return article_out(a)


@app.put("/api/cms/articles/{article_id}")
def cms_update(article_id: int, body: ArticleIn, user: User = Depends(require_roles(*STAFF)),
               db: Session = Depends(get_db)):
    a = db.get(Article, article_id)
    if a is None:
        raise HTTPException(404, "Article not found")
    for key, value in body.model_dump().items():
        setattr(a, key, value)
    a.slug = unique_slug(db, body.title, ignore_id=a.id)
    db.commit()
    return article_out(a)


@app.delete("/api/cms/articles/{article_id}", status_code=204)
def cms_delete(article_id: int, user: User = Depends(require_roles(*STAFF)), db: Session = Depends(get_db)):
    a = db.get(Article, article_id)
    if a is None:
        raise HTTPException(404, "Article not found")
    db.delete(a)
    db.commit()


# ---------- admin: users ----------
@app.get("/api/users")
def list_users(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    return [user_out(u) for u in db.scalars(select(User).order_by(User.id))]


@app.patch("/api/users/{user_id}/role")
def set_role(user_id: int, body: RoleIn, admin: User = Depends(require_roles("admin")),
             db: Session = Depends(get_db)):
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found")
    if target.id == admin.id:
        raise HTTPException(400, "You cannot change your own role")  # avoids locking out the last admin
    target.role = body.role
    db.commit()
    return user_out(target)
