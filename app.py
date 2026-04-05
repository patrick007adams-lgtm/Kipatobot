from flask import Flask, render_template, request, redirect, url_for, session
from datetime import datetime
from models import User, db, Invoice
import requests as http
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__, template_folder='templates')
app.secret_key = 'kra_etims_2026_secure_key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///etims_v1.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
ETIMS_SANDBOX_URL = "https://etims-sbx.kra.go.ke/etims-api"
ETIMS_PIN = "YOUR_KRA_PIN"
ETIMS_BRANCH = "00"

def submit_to_etims(invoice):
    """Submit an invoice to KRA eTIMS sandbox"""
    try:
        payload = {
            "tin": ETIMS_PIN,
            "bhfId": ETIMS_BRANCH,
            "invcNo": str(invoice.id),
            "custNm": invoice.customer_name,
            "totAmt": invoice.amount,
            "taxAmt": invoice.tax_amount,
            "taxTyCd": "A",
            "rcptTyCd": "S",
            "pmtTyCd": "04",
            "salesDt": invoice.date_created.strftime('%Y%m%d'),
        }
        response = http.post(
            f"{ETIMS_SANDBOX_URL}/trnsSales0dc",
            json=payload,
            timeout=10
        )
        data = response.json()
        result_code = data.get("resultCd", "999")

        if result_code == "000":
            return "Submitted"
        elif result_code == "888":
            return "Failed"
        else:
            return "Pending"
        
    except Exception as e:
        print(f"eTIMS error: {e}")
        return "Pending"

with app.app_context():
    db.create_all()


@app.route('/login', methods=['GET', 'POST',])
def login():
    if request.method == 'POST':
        u = request.form.get('username')
        p = request.form.get('password')
        user = User.query.filter_by(username=u).first() 
        if user and check_password_hash(user.password, p):
            session['user_id'] = user.id
            session['logged_in'] = True
            return redirect(url_for('dashboard'))
        return render_template('login.html', error='Invalid credentials')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    if not session.get('logged_in'):
       return redirect(url_for('login'))
    invoices = Invoice.query.order_by(Invoice.date_created.desc()).all()
    total_kes = sum(inv.amount for inv in invoices)
    total_vat = sum(inv.tax_amount for inv in invoices)
    return render_template('dashboard.html',
                           invoices=invoices,
                           total_kes=total_kes,
                           total_vat=total_vat)
        

@app.route('/submit', methods=['POST'])
def submit_invoice():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    customer = request.form.get('customer_name')
    amount   = float(request.form.get('amount'))
    vat      = round(amount * 0.16, 2)

    new_inv  = Invoice(
        customer_name=customer,
        amount=amount,
        tax_amount=vat,
        status='Pending'
    )
    db.session.add(new_inv)
    db.session.commit()
    
    status = submit_to_etims(new_inv)
    new_inv.status = status
    db.session.commit()

    return redirect(url_for('dashboard'))


@app.route('/delete/<int:id>')
def delete_invoice(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    inv = Invoice.query.get_or_404(id)
    db.session.delete(inv)
    db.session.commit()
    return redirect(url_for('dashboard'))
        


@app.route('/')
def home():
    if session.get('logged_in'):
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        u = request.form.get('username')
        p = generate_password_hash(request.form.get('password'))
        existing = User.query.filter_by(username=u).first()
        if existing:
            return render_template('register.html', error='Username already taken')
        new_user = User(username=u, password=p)
        db.session.add(new_user)
        db.session.commit()
        return redirect(url_for('login'))
    return render_template('register.html')
    


if __name__ == "__main__":
    app.run(debug=True)