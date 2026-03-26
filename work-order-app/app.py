from flask import Flask, render_template, request, redirect, url_for, flash, session
import mysql.connector
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'kunci_rahasia_anda' # Ganti dengan random string yang aman

# Konfigurasi Database
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': 'Ict34003',
    'database': 'db_workorder'
}

def get_db_connection():
    conn = mysql.connector.connect(**db_config)
    return conn

# Helper: Format Durasi
def format_duration(start, end):
    if not start or not end:
        return "-"
    duration = end - start
    total_seconds = int(duration.total_seconds())
    hours, remainder = divmod(total_seconds, 3600)
    minutes, _ = divmod(remainder, 60)
    
    if hours > 0:
        return f"{hours} jam {minutes} menit"
    return f"{minutes} menit"

# --- ROUTES ---

# 1. Dashboard (Index)
@app.route('/')
def index():
    # Cek apakah user sudah login
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # LOGIKA FILTER:
    # Admin (Engineering) melihat SEMUA. User biasa hanya melihat MILIKNYA.
    if session.get('role') == 'admin':
        cursor.execute("SELECT * FROM work_orders ORDER BY created_at DESC")
    else:
        cursor.execute("SELECT * FROM work_orders WHERE nama_pemohon = %s ORDER BY created_at DESC", (session['username'],))
        
    wo_list = cursor.fetchall()
    
    # Hitung durasi dan format tampilan
    for wo in wo_list:
        if wo['status'] == 'Done' and wo['start_time'] and wo['end_time']:
            wo['durasi_teks'] = format_duration(wo['start_time'], wo['end_time'])
        elif wo['status'] == 'In Progress' and wo['start_time']:
            wo['durasi_teks'] = "Sedang berjalan..."
        else:
            wo['durasi_teks'] = "-"

    # Statistik (Hanya menghitung data yang ditarik query di atas)
    stats = {
        'pending': sum(1 for x in wo_list if x['status'] == 'Pending'),
        'progress': sum(1 for x in wo_list if x['status'] == 'In Progress'),
        'done': sum(1 for x in wo_list if x['status'] == 'Done')
    }
    
    cursor.close()
    conn.close()
    return render_template('index.html', wo_list=wo_list, stats=stats)

# 2. Buat WO Baru (Create)
@app.route('/create', methods=('GET', 'POST'))
def create():
    # Cek login
    if 'user_id' not in session:
        flash('Silakan login terlebih dahulu.', 'warning')
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == 'POST':
        # Ambil data dari form
        # Nama pemohon diambil otomatis dari session
        nama = session['username'] 
        dept = request.form['departemen']
        mesin_dipilih = request.form['nama_mesin']
        prioritas = request.form['prioritas']
        deskripsi = request.form['deskripsi']

        # Simpan ke database
        cursor.execute(
            "INSERT INTO work_orders (nama_pemohon, departemen, nama_mesin, prioritas, deskripsi) VALUES (%s, %s, %s, %s, %s)",
            (nama, dept, mesin_dipilih, prioritas, deskripsi)
        )
        conn.commit()
        cursor.close()
        conn.close()
        flash('Work Order berhasil dibuat!', 'success')
        return redirect(url_for('index'))
    
    # Jika GET: Ambil daftar mesin untuk dropdown
    cursor.execute("SELECT * FROM machines ORDER BY nama_mesin ASC")
    machines = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return render_template('form_wo.html', machines=machines)

# 3. Login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE username = %s AND password = %s", (username, password))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            flash(f'Selamat datang, {user["username"]}!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Username atau password salah.', 'danger')
            
    return render_template('login.html')

# 4. Logout
@app.route('/logout')
def logout():
    session.clear()
    flash('Anda telah logout.', 'info')
    return redirect(url_for('login'))

# --- ROUTE BARU UNTUK AKSI ---

# 5 Mulai Pekerjaan (Input Manual Nama Pelaksana)
@app.route('/start_wo/<int:id>', methods=['POST'])
def start_wo(id):
    # Cek hak akses
    if 'user_id' not in session or session.get('role') != 'admin':
        flash('Akses ditolak.', 'danger')
        return redirect(url_for('index'))

    pelaksana_input = request.form['pelaksana'] # Ambil input dari form
    now = datetime.now()

    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Update status, start_time, dan pelaksana sesuai input manual
    query = "UPDATE work_orders SET status = 'In Progress', start_time = %s, pelaksana = %s WHERE id = %s"
    cursor.execute(query, (now, pelaksana_input, id))
    
    conn.commit()
    cursor.close()
    conn.close()
    
    flash(f'WO #{id} dimulai. Teknisi: {pelaksana_input}', 'info')
    return redirect(url_for('index'))

# 6. Selesaikan Pekerjaan
@app.route('/finish_wo/<int:id>')
def finish_wo(id):
    # Cek hak akses
    if 'user_id' not in session or session.get('role') != 'admin':
        flash('Akses ditolak.', 'danger')
        return redirect(url_for('index'))

    now = datetime.now()
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Update status dan end_time
    query = "UPDATE work_orders SET status = 'Done', end_time = %s WHERE id = %s"
    cursor.execute(query, (now, id))
    
    conn.commit()
    cursor.close()
    conn.close()
    
    flash(f'WO #{id} telah diselesaikan.', 'success')
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)