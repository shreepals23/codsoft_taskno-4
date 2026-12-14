from datetime import date, timedelta
from flask import Blueprint, request, abort
from models import db, Author, Book, Member, Issue

api = Blueprint("api", __name__, url_prefix="/api")
LOAN_DAYS, MAX_BOOKS = 14, 3


def ok(data=None, message="Success", code=200):
    return {"success": True, "message": message, "data": data}, code


def body(*required):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, "JSON body required")
    missing = [f for f in required if data.get(f) in (None, "")]
    if missing:
        abort(400, f"Missing fields: {', '.join(missing)}")
    return data


def text(value, field):
    if not isinstance(value, str) or not value.strip():
        abort(400, f"{field} must be a non-empty string")
    return value.strip()


def number(value, field):
    if type(value) is not int or value < 0:
        abort(400, f"{field} must be a non-negative integer")
    return value


def get(model, id):
    return db.session.get(model, id) or abort(404, f"{model.__name__} not found")


def unique(model, field, value, current_id=None):
    row = model.query.filter(getattr(model, field) == value).first()
    if row and row.id != current_id:
        abort(409, f"{field} already exists")


def paginate(query):
    page = query.paginate(page=request.args.get("page", 1, type=int),
                          per_page=request.args.get("limit", 10, type=int),
                          max_per_page=100, error_out=False)
    return ok({"items": [x.to_dict() for x in page.items], "page": page.page,
               "total": page.total, "pages": page.pages})


def save(obj, message, code=200):
    db.session.add(obj)
    db.session.commit()
    return ok(obj.to_dict(), message, code)


def remove(obj, in_use):
    if in_use:
        abort(409, "Cannot delete: linked records exist")
    db.session.delete(obj)
    db.session.commit()
    return ok(message="Deleted")


# Authors
@api.get("/authors")
def list_authors():
    return paginate(Author.query.order_by(Author.id))


@api.post("/authors")
def add_author():
    return save(Author(name=text(body("name")["name"], "name")), "Author added", 201)


@api.put("/authors/<int:id>")
def update_author(id):
    author = get(Author, id)
    author.name = text(body("name")["name"], "name")
    return save(author, "Author updated")


@api.delete("/authors/<int:id>")
def delete_author(id):
    return remove(get(Author, id), Book.query.filter_by(author_id=id).first())


# Books
@api.get("/books")
def list_books():
    q, args = Book.query.join(Author), request.args
    if s := args.get("search"):
        q = q.filter(db.or_(Book.title.ilike(f"%{s}%"), Book.isbn.ilike(f"%{s}%"),
                            Author.name.ilike(f"%{s}%")))
    if c := args.get("category"):
        q = q.filter(Book.category == c)
    if a := args.get("author_id", type=int):
        q = q.filter(Book.author_id == a)
    if args.get("available") in ("true", "false"):
        q = q.filter(Book.available_copies > 0 if args["available"] == "true"
                     else Book.available_copies == 0)
    return paginate(q.order_by(Book.id))


@api.get("/books/<int:id>")
def get_book(id):
    return ok(get(Book, id).to_dict())


@api.post("/books")
def add_book():
    d = body("title", "isbn", "author_id")
    isbn = text(d["isbn"], "isbn")
    unique(Book, "isbn", isbn)
    copies = number(d.get("total_copies", 1), "total_copies")
    author = get(Author, number(d["author_id"], "author_id"))
    return save(Book(title=text(d["title"], "title"), isbn=isbn, author=author,
                     category=d.get("category"), total_copies=copies,
                     available_copies=copies), "Book added", 201)


@api.put("/books/<int:id>")
def update_book(id):
    book, d = get(Book, id), body()
    if "title" in d:
        book.title = text(d["title"], "title")
    if "isbn" in d:
        isbn = text(d["isbn"], "isbn")
        unique(Book, "isbn", isbn, id)
        book.isbn = isbn
    if "category" in d:
        book.category = d["category"]
    if "author_id" in d:
        book.author = get(Author, number(d["author_id"], "author_id"))
    if "total_copies" in d:
        total = number(d["total_copies"], "total_copies")
        issued = book.total_copies - book.available_copies
        if total < issued:
            abort(409, f"{issued} copies are currently issued")
        book.total_copies, book.available_copies = total, total - issued
    return save(book, "Book updated")


@api.delete("/books/<int:id>")
def delete_book(id):
    return remove(get(Book, id), Issue.query.filter_by(book_id=id).first())


# Members
@api.get("/members")
def list_members():
    q = Member.query
    if s := request.args.get("search"):
        q = q.filter(db.or_(Member.name.ilike(f"%{s}%"), Member.email.ilike(f"%{s}%")))
    return paginate(q.order_by(Member.id))


@api.post("/members")
def add_member():
    d = body("name", "email")
    email = text(d["email"], "email").lower()
    if "@" not in email:
        abort(400, "Invalid email")
    unique(Member, "email", email)
    return save(Member(name=text(d["name"], "name"), email=email), "Member added", 201)


@api.put("/members/<int:id>")
def update_member(id):
    member, d = get(Member, id), body()
    if "name" in d:
        member.name = text(d["name"], "name")
    if "email" in d:
        email = text(d["email"], "email").lower()
        if "@" not in email:
            abort(400, "Invalid email")
        unique(Member, "email", email, id)
        member.email = email
    return save(member, "Member updated")


@api.delete("/members/<int:id>")
def delete_member(id):
    return remove(get(Member, id), Issue.query.filter_by(member_id=id).first())


# Issue, return, history, report
@api.post("/issues")
def issue_book():
    d = body("book_id", "member_id")
    book = get(Book, number(d["book_id"], "book_id"))
    # row lock (MySQL) so parallel requests for one member wait their turn
    member = db.session.get(Member, number(d["member_id"], "member_id"),
                            with_for_update=True) or abort(404, "Member not found")
    active = Issue.query.filter_by(member_id=member.id, return_date=None)
    if active.filter_by(book_id=book.id).first():
        abort(409, "Member already has this book")
    if active.count() >= MAX_BOOKS:
        abort(409, f"Borrow limit of {MAX_BOOKS} books reached")
    # atomic decrement: two requests cannot take the same last copy
    taken = Book.query.filter(Book.id == book.id, Book.available_copies > 0).update(
        {Book.available_copies: Book.available_copies - 1})
    if not taken:
        abort(409, "No copies available")
    today = date.today()
    return save(Issue(book=book, member=member, issue_date=today,
                      due_date=today + timedelta(days=LOAN_DAYS)), "Book issued", 201)


@api.post("/issues/<int:id>/return")
def return_book(id):
    issue = get(Issue, id)
    closed = Issue.query.filter_by(id=id, return_date=None).update(
        {Issue.return_date: date.today()})
    if not closed:
        abort(409, "Book already returned")
    Book.query.filter_by(id=issue.book_id).update(
        {Book.available_copies: Book.available_copies + 1})
    db.session.commit()
    return ok(issue.to_dict(), "Book returned")


@api.get("/issues")
def history():
    q = Issue.query
    for field in ("member_id", "book_id"):
        if value := request.args.get(field, type=int):
            q = q.filter(getattr(Issue, field) == value)
    return paginate(q.order_by(Issue.id.desc()))


@api.get("/reports")
def report():
    issues = Issue.query.all()
    overdue = [i for i in issues if not i.return_date and i.overdue_days]
    return ok({
        "total_titles": Book.query.count(),
        "total_members": Member.query.count(),
        "books_issued_now": sum(not i.return_date for i in issues),
        "overdue": [i.to_dict() for i in overdue],
        "total_late_fees": sum(i.to_dict()["late_fee"] for i in issues),
    })
