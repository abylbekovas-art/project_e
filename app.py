from flask import (
    Flask, render_template, request, redirect,
    url_for, abort, send_from_directory, session
)
from pathlib import Path
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime
import json
import uuid

app = Flask(__name__)
app.secret_key = "e-library-secret-key-change-before-publishing"


BASE_DIR = Path(__file__).resolve().parent
IMAGES_DIR = BASE_DIR / "images"
DATA_FILE = BASE_DIR / "books.json"
STUDENTS_FILE = BASE_DIR / "students.json"
BOOKINGS_FILE = BASE_DIR / "bookings.json"

IMAGES_DIR.mkdir(exist_ok=True)

users = {
    "admin@elibrary.kg": {
        "password": generate_password_hash("Admin12345"),
        "role": "admin",
        "full_name": "Главный администратор"
    },
    "librarian@elibrary.kg": {
        "password": generate_password_hash("Library12345"),
        "role": "admin",
        "full_name": "Библиотекарь"
    }
}


default_books = [
    {
        "id": 1,
        "title": "Белый пароход",
        "author": "Чингиз Айтматов Төрөкулович",
        "genre": "Повесть",
        "year": 1970,
        "description": "История мальчика, его мечты и веры в добро.",
        "cover": "white_ship.jpg.jpeg"
    },
    {
        "id": 2,
        "title": "Маленький принц",
        "author": "Антуан де Сент-Экзюпери",
        "genre": "Сказка",
        "year": 1943,
        "description": "История о дружбе, любви и ответственности.",
        "cover": "little_prince.jpg.jpeg"
    },
    {
        "id": 3,
        "title": "Гарри Поттер",
        "author": "Джоан Кэтлин Роулинг",
        "genre": "Фэнтези",
        "year": 1997,
        "description": "История мальчика, который узнаёт о мире волшебства.",
        "cover": "harry_potter.jpg.jpeg"
    },
    {
        "id": 4,
        "title": "Война и мир",
        "author": "Лев Николаевич Толстой",
        "genre": "Роман",
        "year": 1869,
        "description": "Роман о жизни людей во времена исторических перемен.",
        "cover": "war_and_peace.jpg.jpeg"
    }
]


def read_json(path, default):
    if not path.exists():
        return default

    try:
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError):
        return default


def write_json(path, data):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=4)


def load_books():
    if not DATA_FILE.exists():
        write_json(DATA_FILE, default_books)
        return default_books.copy()

    return read_json(DATA_FILE, [])


def save_books(books):
    write_json(DATA_FILE, books)


def load_students():
    # Используем единый файл student.json
    students = read_json(STUDENTS_FILE, None)

    # Переносим старый файл students.json,
    # если основной файл ещё не создан
    if students is None:
        old_file = BASE_DIR / "students.json"
        students = read_json(old_file, [])
        write_json(STUDENTS_FILE, students)

    return students


def load_bookings():
    bookings = read_json(BOOKINGS_FILE, None)

    # Перенос старых бронирований
    if bookings is None:
        old_file = BASE_DIR / "booking.json"
        bookings = read_json(old_file, [])
        write_json(BOOKINGS_FILE, bookings)

    return bookings


def save_bookings(bookings):
    write_json(BOOKINGS_FILE, bookings)

@app.before_request
def protect_pages():
    path = request.path

    public_pages = [
        "/",
        "/catalog",
        "/login",
        "/register"
    ]

    if request.endpoint == "static":
        return None

    if path in public_pages or path.startswith("/images/"):
        return None

    if path.startswith("/admin"):
        if session.get("role") != "admin":
            return redirect(url_for("login"))

    if path == "/student" or path.startswith("/reserve/"):
        if session.get("role") != "student":
            return redirect(url_for("login"))

    return None



@app.route("/images/<path:filename>")
def show_image(filename):
    return send_from_directory(IMAGES_DIR, Path(filename).name)



@app.route("/")
def home():
    return render_template("index.html")




@app.route("/catalog")
def catalog():
    books = load_books()

    title = request.args.get("title", "").strip().lower()
    author = request.args.get("author", "").strip().lower()
    genre = request.args.get("genre", "").strip()

    results = []

    for book in books:
        if title and title not in book["title"].lower():
            continue

        if author and author not in book["author"].lower():
            continue

        if genre and genre != book["genre"]:
            continue

        results.append(book)

    genres = sorted(set(book["genre"] for book in books))

    return render_template(
        "catalog.html",
        books=results,
        genres=genres,
        title=title,
        author=author,
        selected_genre=genre
    )



@app.route("/book/<int:book_id>")
def book_detail(book_id):
    books = load_books()

    selected_book = next(
        (book for book in books if book["id"] == book_id),
        None
    )

    if selected_book is None:
        abort(404)

    return render_template("book.html", book=selected_book)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":

        student = {
            "full_name": request.form.get("full_name", "").strip(),
            "email": request.form.get("email", "").strip().lower(),
            "password": request.form.get("password", ""),
            "direction": request.form.get("direction", "").strip(),
            "group": request.form.get("group", "").strip(),
            "student_id": request.form.get("student_id", "").strip(),
            "phone": request.form.get("phone", "").strip()
        }

        if not all(student.values()):
            return render_template(
                "register.html",
                error="Заполните все поля!"
            )

        if len(student["password"]) < 8:
            return render_template(
                "register.html",
                error="Пароль должен содержать минимум 8 символов."
            )

        students = load_students()

        if any(s["email"].lower() == student["email"] for s in students):
            return render_template(
                "register.html",
                error="Этот Email уже зарегистрирован!"
            )

        if student["email"] in users:
            return render_template(
                "register.html",
                error="Этот Email занят."
            )

        student["password"] = generate_password_hash(
            student["password"]
        )

        students.append(student)
        write_json(STUDENTS_FILE, students)

        # Автоматический вход после регистрации
        session.clear()
        session["username"] = student["email"]
        session["role"] = "student"
        session["full_name"] = student["full_name"]

        return redirect(url_for("student"))

    return render_template("register.html")



@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # Проверяем администратора
        user = users.get(email)

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["username"] = email
            session["role"] = "admin"
            session["full_name"] = user["full_name"]

            return redirect(url_for("admin"))

        # Проверяем студента
        students = load_students()

        for student_data in students:
            if (
                student_data["email"].lower() == email
                and check_password_hash(
                    student_data["password"], password
                )
            ):
                session.clear()
                session["username"] = email
                session["role"] = "student"
                session["full_name"] = student_data["full_name"]

                return redirect(url_for("student"))

        return render_template(
            "login.html",
            error="Неверный Email или пароль"
        )

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/student")
def student():
    email = session.get("username")

    if not email or session.get("role") != "student":
        return redirect(url_for("login"))

    students = load_students()

    student_data = next(
        (s for s in students if s["email"].lower() == email.lower()),
        None
    )

    if not student_data:
        session.clear()
        return redirect(url_for("login"))

    bookings = load_bookings()

    history = [
        {
            "book_title": b.get("book_title", ""),
            "borrow_date": b.get("issued_at", ""),
            "return_date": b.get("returned_at"),
            "status": b.get("status", "")
        }
        for b in bookings
        if b.get("student_email", "").lower() == email.lower()
    ]

    return render_template(
        "student.html",
        student=student_data,
        history=history
    )



@app.route("/reserve/<int:book_id>", methods=["POST"])
def reserve_book(book_id):
    if session.get("role") != "student":
        return redirect(url_for("login"))

    books = load_books()

    selected_book = next(
        (book for book in books if book["id"] == book_id),
        None
    )

    if selected_book is None:
        abort(404)

    email = session["username"]
    students = load_students()

    student_data = next(
        (s for s in students if s["email"].lower() == email.lower()),
        None
    )

    if not student_data:
        return redirect(url_for("login"))

    bookings = load_bookings()

    active_statuses = [
        "Ожидает подтверждения",
        "Подтверждено",
        "На руках"
    ]

    for booking in bookings:
        if (
            booking.get("student_email", "").lower() == email.lower()
            and booking.get("book_id") == book_id
            and booking.get("status") in active_statuses
        ):
            return redirect(url_for("student"))

    bookings.append({
        "id": str(uuid.uuid4()),
        "student_email": email,
        "student_id": student_data["student_id"],
        "student_name": student_data["full_name"],
        "book_id": book_id,
        "book_title": selected_book["title"],
        "status": "Ожидает подтверждения",
        "created_at": datetime.now().strftime("%d.%m.%Y")
    })

    save_bookings(bookings)

    return redirect(url_for("student"))




@app.route("/admin")
def admin():
    books = load_books()
    bookings = load_bookings()

    pending_count = sum(
        1 for b in bookings
        if b.get("status") == "Ожидает подтверждения"
    )

    return render_template(
        "admin.html",
        books=books,
        bookings=bookings,
        pending_count=pending_count
    )


@app.route("/admin/add", methods=["POST"])
def add_book():
    books = load_books()

    title = request.form.get("title", "").strip()
    author = request.form.get("author", "").strip()
    genre = request.form.get("genre", "").strip()
    description = request.form.get("description", "").strip()

    try:
        year = int(request.form.get("year", ""))
    except ValueError:
        abort(400)

    if not all([title, author, genre, description]):
        abort(400)

    cover_file = request.files.get("cover")
    cover_name = ""

    if cover_file and cover_file.filename:
        extension = Path(secure_filename(cover_file.filename)).suffix.lower()

        if extension not in [".jpg", ".jpeg", ".png", ".webp"]:
            abort(400)

        cover_name = str(uuid.uuid4()) + extension
        cover_file.save(IMAGES_DIR / cover_name)

    new_book = {
        "id": max([b["id"] for b in books], default=0) + 1,
        "title": title,
        "author": author,
        "genre": genre,
        "year": year,
        "description": description,
        "cover": cover_name
    }

    books.append(new_book)
    save_books(books)

    return redirect(url_for("admin"))



@app.route("/admin/delete/<int:book_id>", methods=["POST"])
def delete_book(book_id):
    books = load_books()

    books = [b for b in books if b["id"] != book_id]

    save_books(books)

    return redirect(url_for("admin"))


@app.route("/admin/bookings")
def admin_bookings():
    bookings = load_bookings()

    return render_template(
        "bookings.html",
        bookings=bookings
    )


@app.route(
    "/admin/booking/<int:index>/<action>",
    methods=["POST"]
)
def update_booking(index, action):
    bookings = load_bookings()

    if index < 0 or index >= len(bookings):
        abort(404)

    booking = bookings[index]
    today = datetime.now().strftime("%d.%m.%Y")

    if action == "approve":
        booking["status"] = "Подтверждено"

    elif action == "issue":
        booking["status"] = "На руках"
        booking["issued_at"] = today

    elif action == "return":
        booking["status"] = "Возвращена"
        booking["returned_at"] = today

    elif action == "reject":
        booking["status"] = "Отклонено"

    else:
        abort(400)

    save_bookings(bookings)

    return redirect(url_for("admin_bookings"))


if __name__ == "__main__":
    app.run(debug=True)