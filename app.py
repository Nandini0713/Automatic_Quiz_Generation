from flask import Flask, render_template, request, redirect, url_for, session
import sqlite3

app = Flask(__name__)
app.secret_key = "secretkey123"

# ---------- Database Connection ----------
def get_db():
    conn = sqlite3.connect("users.db")
    conn.row_factory = sqlite3.Row
    return conn

# ---------- Create Table ----------
def create_table():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
                 role_ TEXT,
                 name TEXT,
                 email TEXT,
                 mono TEXT,
                 Addr TEXT
        )
    """)
    conn.commit()
    conn.close()

create_table()

# ---------- Register ----------
@app.route("/", methods=["GET", "POST"])
def index():
    return render_template("index.html")
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        uname = request.form["name"]
        urole = request.form["role"]
        email = request.form["email"]
        mono = request.form["mobile"]
        addr = request.form["address"]
        print("username=",username)
        print("password=",password)
        print("uname=",uname)
        print("urole=",urole)
        print("email=",email)
        print("mono=",mono)
        print("addr=",addr)

        try:
            conn = get_db()
            conn.execute("INSERT INTO users (username, password,role_,name,email,mono,Addr) VALUES (?,?,?,?,?,?,?)",
                         (username, password,urole,uname,email,mono,addr))
            conn.commit()
            conn.close()
            return redirect(url_for("login"))
        except:
            return "Username already exists!"

    return render_template("register.html")

# ---------- Login ----------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE username=? AND password=?",
            (username, password)
        ).fetchone()
        conn.close()

        if user:
            session["user"] = user["username"]
            session["utype"] = user["role_"]   # ✅ get role from database
            print("Role from DB =", user["role_"])
            return redirect(url_for("home"))
        else:
            return "Invalid login"

    return render_template("login.html")
@app.route("/uploadnotes")
def uploadnotes():
    return render_template("upload.html")
@app.route("/viewstudents")
def viewstudents():
    return render_template("viewstudents.html")
@app.route("/viewresults")
def viewresults():
    return render_template("viewresults.html")
# ---------- Home ----------
@app.route("/home")
def home():
    if "user" in session:
        print("Session role =", session.get("utype"))

        if session.get("utype") == "teacher":
            return render_template("home.html", user=session["user"])
        else:
            return render_template("home1.html", user=session["user"])

    return redirect(url_for("login"))

# ---------- Logout ----------
@app.route("/logout")
def logout():
    session.pop("user", None)
    session.pop("utype", None)
    return redirect(url_for("login"))

if __name__ == "__main__":
    app.run(debug=True)





