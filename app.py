from flask import Flask, render_template, request, redirect, url_for, session
from datetime import datetime
from models import db, User, Invoice
import requests as http
from werkzeug.security import generate_password_hash, check_password_hash
from google import genai
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
import io
from flask import make_response
from flask import flash
from models import db, User, Invoice, Profile
import os

app = Flask(__name__, template_folder='templates')
app.secret_key = 'kra_etims_2026_secure_key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///etims_v1.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
client = genai.Client(api_key="AIzaSyDOardJQl0Y-7kr3sl5YlPj35nmtUjw3iQ")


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
    
    search = request.args.get('search', '').strip()

    if search:
        invoices = Invoice.query.filter(
            Invoice.customer_name.ilike(f'%{search}%')
        ).order_by(Invoice.date_created.desc()).all()
    else:
        invoices = Invoice.query.order_by(Invoice.date_created.desc()).all()
    
    total_kes = sum(inv.amount for inv in invoices)
    total_vat = sum(inv.tax_amount for inv in invoices)

    return render_template('dashboard.html',
                           invoices=invoices,
                           total_kes=total_kes,
                           total_vat=total_vat,
                           search=search)
        


@app.route('/delete/<int:id>')
def delete_invoice(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    inv = Invoice.query.get_or_404(id)
    db.session.delete(inv)
    db.session.commit()
    flash('Invoice deleted successfully.', 'success')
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
            flash('Username already taken. Try another.', 'error')
            return render_template('register.html')
        new_user = User(username=u, password=p)
        db.session.add(new_user)
        db.session.commit()
        flash('Account created! Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/chat', methods=['POST'])
def chat():
    if not session.get('logged_in'):
        return {'error': 'Unauthorised'}, 401
    
    user_message = request.json.get('message', '')
    try:
        response = client.models.generate_content(
            model='gemini-2.0-flash',
            contents=user_message
        )
        reply = response.candidates[0].content.parts[0].text
        return {'reply': reply}
    except Exception as e:
        print("Gemini error:", str(e))
        return {'reply': f'Error: {str(e)}'}, 500


@app.route('/export/pdf')
def export_pdf():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    invoices = Invoice.query.order_by(Invoice.date_created.desc()).all()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = []

    title = Paragraph("<b>KipatoBot - Invoice Report</b>", styles['h1'])
    elements.append(title)
    elements.append(Spacer(1, 0.2*inch))

    subtitle = Paragraph(f"Generated: {datetime.now().strftime('%d %b %Y %H:%M')}", styles['Normal'])
    elements.append(subtitle)
    elements.append(Spacer(1, 0.3*inch))

    data = [['#', 'Customer', 'Amount (KES)', 'VAT (KES)', 'Date', 'Status']]

    total_amount = 0
    total_vat = 0

    for inv in invoices:
        data.append([
            f'{inv.id:04d}',
            inv.customer_name,
            f'{inv.amount:.2f}',
            f'{inv.tax_amount:.2f}',
            inv.date_created.strftime('%d %b %Y'),
            inv.status
        ])
        total_amount += inv.amount
        total_vat += inv.tax_amount

    data.append(['', 'TOTAL', f'{total_amount:,.2f}', f'{total_vat:,.2f}', '', ''])

    table = Table(data, colWidths=[0.6*inch, 2*inch, 1.3*inch, 1.3*inch, 1.2*inch, 1*inch])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#00e5a0')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#f8f9fa')),
        ('BACKGROUND', (0,-1), (-1, -1), colors.HexColor('#e8eaf0')),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, colors.HexColor('#f8f9fa')]),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('TAPPADDING', (0,0), (-1,-1), 6),
    ]))

    elements.append(table)
    elements.append(Spacer(1, 0.3*inch))

    summary = Paragraph(f"<b>Total Invoices:</b> {len(invoices)} &nbsp;&nbsp; <b>Total Revenue:</b> KES {total_amount:,.2f} &nbsp;&nbsp; <b>Total VAT:</b> KES {total_vat:,.2f}", styles['Normal'])
    elements.append(summary)

    doc.build(elements)
    buffer.seek(0)

    response = make_response(buffer.getvalue())
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = 'attachment; filename=kipatobot_invoices.pdf'
    return response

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

    if status == 'Submitted':
        flash('Invoice submitted to eTIMS successfully!', 'success')
    else:
        flash('Invoice saved. eTIMS submission pending.', 'warning')

    return redirect(url_for('dashboard'))

@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    user_id = session.get('user_id')
    prof    = Profile.query.filter_by(user_id=user_id).first()

    if not prof:
        prof = Profile(user_id=user_id)
        db.session.add(prof)
        db.session.commit()

    if request.method == 'POST':
        prof.business_name = request.form.get('business_name', '')
        prof.kra_pin       = request.form.get('kra_pin', '')
        prof.etims_device  = request.form.get('etims_device', '')
        prof.county        = request.form.get('county', '')
        prof.phone         = request.form.get('phone', '')
        prof.email         = request.form.get('email', '')
        db.session.commit()
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('profile'))
    
    return render_template('profile.html', prof=prof)

if __name__ == "__main__":
    app.run(debug=True)