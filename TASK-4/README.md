# Library Management System (Task 4)

Flask + SQLAlchemy REST API. SQLite by default.

## Run
    pip install -r requirements.txt
    python app.py

Server: http://127.0.0.1:5000

MySQL (create the database first):
set `DATABASE_URL=mysql+pymysql://user:password@localhost/library`

## Endpoints (prefix /api)
| Method | URL | Purpose |
|---|---|---|
| GET, POST | /authors | List, add |
| PUT, DELETE | /authors/{id} | Update, delete |
| GET, POST | /books | List, add |
| GET, PUT, DELETE | /books/{id} | View, update, delete |
| GET, POST | /members | List, add |
| PUT, DELETE | /members/{id} | Update, delete |
| POST | /issues | Issue a book |
| POST | /issues/{id}/return | Return a book |
| GET | /issues?member_id=1&book_id=1 | Borrowing history |
| GET | /reports | Overdue list and late fees |

Book filters: `?search=&category=&author_id=&available=true&page=1&limit=10`
Member filters: `?search=&page=1&limit=10`

## Sample bodies
    POST /api/authors  {"name": "R. K. Narayan"}
    POST /api/books    {"title": "Malgudi Days", "isbn": "111", "author_id": 1, "total_copies": 2}
    POST /api/members  {"name": "Arun", "email": "arun@example.com"}
    POST /api/issues   {"book_id": 1, "member_id": 1}

## Rules
- Loan period 14 days, late fee Rs. 5 per day
- Max 3 books per member, no duplicate issue of the same book
- Records with borrowing history cannot be deleted
