import sqlite3

def init_db():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute('DROP TABLE IF EXISTS invoices')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_date TEXT,
            customer_name TEXT,
            amount REAL,
            status TEXT
        )
    ''')

    sample_data = [
        ('2026-03-27', 'Nairobi Tech Hub', 15000.00, 'COMPLIANT'),
        ('2026-03-26', 'Mombasa Retailers', 8500.50, 'NON-COMPLIANT'),
        ('2026-03-26', 'Kisumu Logistics', 2200.00, 'COMPLIANT')
   ]
    
    cursor.executemany('INSERT INTO invoices (invoice_date, customer_name, amount, status) VALUES (?, ?, ?, ?)', sample_data)

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoices_date TEXT,
            customer_name TEXT,
            amount REAL,
            status TEXT,
            mpesa_code TEXT --NEW COLUMN
        )
   ''' )
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER, --NEW: Link to the User
            invoice_date TEXT,
            customer_name TEXT,
            amount REAL,
            status TEXT,
            mpesa_code TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')

    cursor.execute("INSERT OR IGNORE INTO users (username, password) VALUES (?, ?)", ('admin', 'password123'))

    conn.commit()
    print("Database wiped and fresh data added!")
    conn.close()

if __name__ == "__main__":
    init_db()