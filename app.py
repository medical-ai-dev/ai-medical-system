from flask import Flask, render_template, request, redirect, session
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

app = Flask(__name__)
app.secret_key = "medical_project_secret_key"

# ================= DATABASE =================

def create_db():
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        email TEXT UNIQUE,
        password TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS predictions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        disease TEXT,
        result TEXT,
        score INTEGER
    )
    """)

    conn.commit()
    conn.close()

create_db()

# ================= HOME =================

@app.route('/')
def home():
    return render_template('index.html')

# ================= REGISTER =================

@app.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = generate_password_hash(request.form['password'])

        conn = sqlite3.connect("database.db")
        cur = conn.cursor()

        cur.execute("SELECT * FROM users WHERE email=?", (email,))
        user = cur.fetchone()

        if user:
            conn.close()
            return "⚠️ Email already exists"

        cur.execute(
            "INSERT INTO users(username,email,password) VALUES(?,?,?)",
            (username, email, password)
        )

        conn.commit()
        conn.close()

        return redirect('/login')

    return render_template('register.html')

# ================= LOGIN =================

@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        conn = sqlite3.connect("database.db")
        cur = conn.cursor()

        cur.execute("SELECT * FROM users WHERE email=?", (email,))
        user = cur.fetchone()
        conn.close()

        if user and check_password_hash(user[3], password):
            session['user_id'] = user[0]
            session['user'] = user[1]
            session['email'] = user[2]
            return redirect('/dashboard')

        return "❌ Invalid Credentials"

    return render_template('login.html')

# ================= LOGOUT =================

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

# ================= DASHBOARD =================

@app.route('/dashboard')
def dashboard():

    if 'user' not in session:
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM predictions")
    total = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM predictions WHERE result LIKE '%High%'")
    high = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM predictions WHERE result LIKE '%Low%'")
    low = cur.fetchone()[0]

    conn.close()

    return render_template(
        'dashboard.html',
        total=total,
        high=high,
        low=low,
        user=session['user']
    )

# ================= PROFILE =================

@app.route('/profile', methods=['GET', 'POST'])
def profile():

    if 'user' not in session:
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    cur.execute("SELECT id, username, email FROM users WHERE id=?", (session['user_id'],))
    user = cur.fetchone()

    if request.method == 'POST':

        username = request.form['username']
        email = request.form['email']
        password = request.form['password']

        if password:
            hashed = generate_password_hash(password)
            cur.execute("""
                UPDATE users 
                SET username=?, email=?, password=? 
                WHERE id=?
            """, (username, email, hashed, session['user_id']))
        else:
            cur.execute("""
                UPDATE users 
                SET username=?, email=? 
                WHERE id=?
            """, (username, email, session['user_id']))

        conn.commit()

        session['user'] = username
        session['email'] = email

        conn.close()

        return redirect('/dashboard')

    conn.close()

    return render_template("profile.html", user=user)

# ================= REPORTS =================

@app.route('/reports')
def reports():

    if 'user' not in session:
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    cur.execute("SELECT disease, result, score FROM predictions ORDER BY id DESC")
    data = cur.fetchall()

    conn.close()

    return render_template("reports.html", reports=data)

# ================= HISTORY =================

@app.route('/history')
def history():

    if 'user' not in session:
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    cur.execute("SELECT disease, result, score FROM predictions ORDER BY id DESC")
    data = cur.fetchall()

    conn.close()

    return render_template("history.html", predictions=data)

# ================= ANALYTICS =================

@app.route('/analytics')
def analytics():

    if 'user' not in session:
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM predictions WHERE result LIKE '%High%'")
    high = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM predictions WHERE result LIKE '%Low%'")
    low = cur.fetchone()[0]

    cur.execute("SELECT disease, COUNT(*) FROM predictions GROUP BY disease")
    data = cur.fetchall()

    conn.close()

    diseases = [d[0] for d in data]
    counts = [d[1] for d in data]

    return render_template("analytics.html",
                           high=high,
                           low=low,
                           diseases=diseases,
                           counts=counts)

# ================= HEALTH TIPS =================

@app.route('/health_tips')
def health_tips():

    if 'user' not in session:
        return redirect('/login')

    return render_template("health_tips.html")

# ================= PDF REPORT =================

@app.route('/download_report')
def download_report():

    if 'user' not in session:
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    cur.execute("SELECT disease, result, score FROM predictions ORDER BY id DESC")
    data = cur.fetchall()

    conn.close()

    file_path = "report.pdf"
    c = canvas.Canvas(file_path, pagesize=A4)

    c.setFont("Helvetica-Bold", 16)
    c.drawString(200, 800, "AI Medical Report")

    c.setFont("Helvetica", 12)
    c.drawString(50, 770, f"User: {session['user']}")

    y = 740
    c.setFont("Helvetica", 10)

    for i, row in enumerate(data):
        text = f"{i+1}. {row[0]} | {row[1]} | Score: {row[2]}"
        c.drawString(50, y, text)
        y -= 20

        if y < 50:
            c.showPage()
            y = 800

    c.save()

    return "📄 PDF Generated Successfully"

# ================= STATIC PAGES =================

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/contact')
def contact():
    return render_template('contact.html')

# ================= DISEASE PAGES =================

@app.route('/diabetes')
def diabetes():
    return render_template('diabetes.html')

@app.route('/heart')
def heart():
    return render_template('heart.html')

@app.route('/kidney')
def kidney():
    return render_template('kidney.html')

@app.route('/liver')
def liver():
    return render_template('liver.html')

@app.route('/lung')
def lung():
    return render_template('lung.html')

@app.route('/parkinsons')
def parkinsons():
    return render_template('parkinsons.html')

# ================= PREDICTIONS FUNCTION =================

def save_prediction(disease, result, score):
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    cur.execute(
        "INSERT INTO predictions(disease,result,score) VALUES(?,?,?)",
        (disease, result, score)
    )

    conn.commit()
    conn.close()

# ================= KIDNEY =================

@app.route('/kidney_predict', methods=['POST'])
def kidney_predict():

    urea = float(request.form['blood_urea'])
    creatinine = float(request.form['serum_creatinine'])

    score = 100 if urea > 40 or creatinine > 1.5 else 20
    result = "High Risk Kidney Disease" if score >= 70 else "Low Risk Kidney Disease"

    save_prediction("Kidney", result, score)

    return render_template("result.html", prediction=result, score=score)

# ================= LIVER =================

@app.route('/liver_predict', methods=['POST'])
def liver_predict():

    bilirubin = float(request.form['bilirubin'])
    sgpt = float(request.form['sgpt'])

    score = 100 if bilirubin > 1.2 or sgpt > 56 else 20
    result = "High Risk Liver Disease" if score >= 70 else "Low Risk Liver Disease"

    save_prediction("Liver", result, score)

    return render_template("result.html", prediction=result, score=score)

# ================= LUNG =================

@app.route('/lung_predict', methods=['POST'])
def lung_predict():

    smoking = float(request.form['smoking'])
    coughing = float(request.form['coughing'])

    score = 100 if smoking > 5 or coughing > 5 else 20
    result = "High Risk Lung Disease" if score >= 70 else "Low Risk Lung Disease"

    save_prediction("Lung", result, score)

    return render_template("result.html", prediction=result, score=score)

# ================= PARKINSON =================

@app.route('/parkinsons_predict', methods=['POST'])
def parkinsons_predict():

    f0 = float(request.form['mdvp_fo'])
    fhi = float(request.form['mdvp_fhi'])
    flo = float(request.form['mdvp_flo'])

    score = 100 if (f0 < 120 or fhi < 150 or flo < 100) else 20
    result = "High Risk Parkinson's Disease" if score >= 70 else "Low Risk Parkinson's Disease"

    save_prediction("Parkinsons", result, score)

    return render_template("result.html", prediction=result, score=score)

# ================= RUN =================

if __name__ == "__main__":
    app.run(debug=True)