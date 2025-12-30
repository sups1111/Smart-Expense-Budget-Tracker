from flask import Flask, render_template, request, redirect, session, url_for, flash, Response
import sqlite3
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "supersecretkey123"

# Initialize database
def init_db():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    # Users table with budget column
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        budget REAL DEFAULT 1000
    )''')
    # Expenses table
    c.execute('''CREATE TABLE IF NOT EXISTS expenses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        amount REAL,
        category TEXT,
        date TEXT,
        user_id INTEGER,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )''')
    conn.commit()
    conn.close()

init_db()

# Routes
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = generate_password_hash(request.form["password"])
        conn = sqlite3.connect("database.db")
        c = conn.cursor()
        try:
            c.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
            conn.commit()
            flash("Registration successful! Please login.", "success")
            return redirect("/login")
        except sqlite3.IntegrityError:
            flash("Username already exists!", "danger")
        conn.close()
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        conn = sqlite3.connect("database.db")
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username=?", (username,))
        user = c.fetchone()
        conn.close()
        if user and check_password_hash(user[2], password):
            session["user_id"] = user[0]
            session["username"] = user[1]
            return redirect("/dashboard")
        else:
            flash("Invalid credentials!", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

# Dashboard with dynamic budget
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect("/login")
    
    user_id = session["user_id"]
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    
    # Fetch expenses
    c.execute("SELECT * FROM expenses WHERE user_id=? ORDER BY date DESC", (user_id,))
    expenses = c.fetchall()
    
    # Category-wise chart
    c.execute("SELECT category, SUM(amount) FROM expenses WHERE user_id=? GROUP BY category", (user_id,))
    category_data = c.fetchall()
    categories = [row[0] for row in category_data]
    category_amounts = [row[1] for row in category_data]
    
    # Monthly chart
    monthly_amounts = [0]*12
    for exp in expenses:
        try:
            date_obj = datetime.strptime(exp[3], '%Y-%m-%d')
            monthly_amounts[date_obj.month-1] += exp[1]
        except:
            continue
    months = list(range(1,13))
    
    # Fetch user's budget
    c.execute("SELECT budget FROM users WHERE id=?", (user_id,))
    monthly_budget = c.fetchone()[0]
    
    conn.close()
    
    # Budget alert
    total_spent = sum([exp[1] for exp in expenses])
    budget_exceeded = total_spent > monthly_budget
    
    return render_template("dashboard.html",
                           expenses=expenses,
                           categories=categories,
                           category_amounts=category_amounts,
                           months=months,
                           monthly_amounts=monthly_amounts,
                           username=session["username"],
                           budget_exceeded=budget_exceeded,
                           monthly_budget=monthly_budget)

@app.route("/set-budget", methods=["GET", "POST"])
def set_budget():
    if "user_id" not in session:
        return redirect("/login")
    if request.method == "POST":
        new_budget = request.form["budget"]
        conn = sqlite3.connect("database.db")
        c = conn.cursor()
        c.execute("UPDATE users SET budget=? WHERE id=?", (new_budget, session["user_id"]))
        conn.commit()
        conn.close()
        flash("Budget updated successfully!", "success")
        return redirect("/dashboard")
    
    # Get current budget
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("SELECT budget FROM users WHERE id=?", (session["user_id"],))
    current_budget = c.fetchone()[0]
    conn.close()
    
    return render_template("set_budget.html", current_budget=current_budget)

@app.route("/add-expense", methods=["GET","POST"])
def add_expense():
    if "user_id" not in session:
        return redirect("/login")
    if request.method=="POST":
        amount = request.form["amount"]
        category = request.form["category"]
        date = request.form["date"]
        user_id = session["user_id"]
        conn = sqlite3.connect("database.db")
        c = conn.cursor()
        c.execute("INSERT INTO expenses (amount, category, date, user_id) VALUES (?, ?, ?, ?)",
                  (amount, category, date, user_id))
        conn.commit()
        conn.close()
        return redirect("/dashboard")
    return render_template("add_expense.html")

@app.route("/edit-expense/<int:id>", methods=["GET","POST"])
def edit_expense(id):
    if "user_id" not in session:
        return redirect("/login")
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    if request.method=="POST":
        amount = request.form["amount"]
        category = request.form["category"]
        date = request.form["date"]
        c.execute("UPDATE expenses SET amount=?, category=?, date=? WHERE id=? AND user_id=?",
                  (amount, category, date, id, session["user_id"]))
        conn.commit()
        conn.close()
        return redirect("/dashboard")
    c.execute("SELECT * FROM expenses WHERE id=? AND user_id=?", (id, session["user_id"]))
    expense = c.fetchone()
    conn.close()
    return render_template("edit_expense.html", expense=expense)

@app.route("/delete-expense/<int:id>")
def delete_expense(id):
    if "user_id" not in session:
        return redirect("/login")
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("DELETE FROM expenses WHERE id=? AND user_id=?", (id, session["user_id"]))
    conn.commit()
    conn.close()
    return redirect("/dashboard")

@app.route("/export")
def export():
    if "user_id" not in session:
        return redirect("/login")
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("SELECT amount, category, date FROM expenses WHERE user_id=?", (session["user_id"],))
    expenses = c.fetchall()
    conn.close()

    def generate():
        data = "Amount,Category,Date\n"
        for exp in expenses:
            data += f"{exp[0]},{exp[1]},{exp[2]}\n"
        return data

    return Response(generate(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment;filename=expenses.csv"})

if __name__=="__main__":
    app.run(debug=True)
