from datetime import date
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
FINE_PER_DAY = 5


class Author(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)

    def to_dict(self):
        return {"id": self.id, "name": self.name}


class Book(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    isbn = db.Column(db.String(20), unique=True, nullable=False)
    category = db.Column(db.String(50))
    author_id = db.Column(db.Integer, db.ForeignKey("author.id"), nullable=False)
    total_copies = db.Column(db.Integer, nullable=False, default=1)
    available_copies = db.Column(db.Integer, nullable=False, default=1)
    author = db.relationship(Author)

    def to_dict(self):
        return {"id": self.id, "title": self.title, "isbn": self.isbn,
                "category": self.category, "author": self.author.to_dict(),
                "total_copies": self.total_copies,
                "available_copies": self.available_copies}


class Member(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)

    def to_dict(self):
        return {"id": self.id, "name": self.name, "email": self.email}


class Issue(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey("book.id"), nullable=False)
    member_id = db.Column(db.Integer, db.ForeignKey("member.id"), nullable=False)
    issue_date = db.Column(db.Date, nullable=False, default=date.today)
    due_date = db.Column(db.Date, nullable=False)
    return_date = db.Column(db.Date)
    book = db.relationship(Book)
    member = db.relationship(Member)

    @property
    def overdue_days(self):
        return max(((self.return_date or date.today()) - self.due_date).days, 0)

    def to_dict(self):
        return {"id": self.id, "book_id": self.book_id, "book": self.book.title,
                "member_id": self.member_id, "member": self.member.name,
                "issue_date": self.issue_date.isoformat(),
                "due_date": self.due_date.isoformat(),
                "return_date": self.return_date and self.return_date.isoformat(),
                "overdue_days": self.overdue_days,
                "late_fee": self.overdue_days * FINE_PER_DAY}
