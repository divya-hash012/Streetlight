import os, secrets, sqlite3, csv, io
from functools import wraps
from datetime import datetime
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, flash, session, abort, send_from_directory, make_response
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / 'slf.db'
UPLOAD_DIR = BASE_DIR / 'static' / 'uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'change-this-secret-key-before-deployment')
app.config['MAX_CONTENT_LENGTH'] = MAX_UPLOAD_BYTES
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
STATUSES = ('Pending', 'wORKING', 'In Progress', 'Resolved')

def db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn

def init_db():
    with db() as conn:
        conn.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'citizen', created_at TEXT NOT NULL, phone TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT, tracking_code TEXT NOT NULL UNIQUE,
            user_id INTEGER NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL,
            address TEXT NOT NULL, latitude REAL, longitude REAL, photo_filename TEXT,
            status TEXT NOT NULL DEFAULT 'Pending', admin_note TEXT DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE INDEX IF NOT EXISTS idx_complaints_user ON complaints(user_id);
        CREATE INDEX IF NOT EXISTS idx_complaints_status ON complaints(status);
        ''')
        def init_db():
         with db() as conn:

            conn.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'citizen',
            created_at TEXT NOT NULL,
            phone TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tracking_code TEXT NOT NULL UNIQUE,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            address TEXT NOT NULL,
            latitude REAL,
            longitude REAL,
            photo_filename TEXT,
            status TEXT NOT NULL DEFAULT 'Pending',
            admin_note TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE INDEX IF NOT EXISTS idx_complaints_user
        ON complaints(user_id);

        CREATE INDEX IF NOT EXISTS idx_complaints_status
        ON complaints(status);
        ''')

        # Check existing users columns
        user_cols = {
            row['name'] for row in
            conn.execute('PRAGMA table_info(users)').fetchall()
        }

        if 'phone' not in user_cols:
            conn.execute(
                "ALTER TABLE users ADD COLUMN phone TEXT DEFAULT ''"
            )

        # Check existing complaints columns
        cols = {
            row['name'] for row in
            conn.execute('PRAGMA table_info(complaints)').fetchall()
        }

        if 'assigned_worker_id' not in cols:
            conn.execute(
                'ALTER TABLE complaints ADD COLUMN assigned_worker_id INTEGER'
            )

        if 'crew_note' not in cols:
            conn.execute(
                "ALTER TABLE complaints ADD COLUMN crew_note TEXT DEFAULT ''"
            )

        # Update old complaint statuses
        conn.execute("""
            UPDATE complaints
            SET status='Pending'
            WHERE status IN ('Submitted', 'Under Review', 'Assigned')
        """)

        conn.execute("""
            UPDATE complaints
            SET status='Resolved'
            WHERE status='Completed'
        """)

        # Create default admin account
        admin_email = os.environ.get(
            'ADMIN_EMAIL', 'admin@slf.local'
        ).lower()

        admin_password = os.environ.get(
            'ADMIN_PASSWORD', 'Admin@12345'
        )

        existing_admin = conn.execute(
            'SELECT id FROM users WHERE email=?',
            (admin_email,)
        ).fetchone()

        if not existing_admin:
            conn.execute(
                '''INSERT INTO users
                (name, email, password_hash, role, created_at)
                VALUES (?, ?, ?, ?, ?)''',
                (
                    'Municipality Administrator',
                    admin_email,
                    generate_password_hash(admin_password),
                    'admin',
                    datetime.now().isoformat(timespec='seconds')
                )
            )
        # Safe, repeatable migration for databases created by the earlier project version.
        user_cols = {r['name'] for r in conn.execute('PRAGMA table_info(users)').fetchall()}
        if 'phone' not in user_cols:
            conn.execute("ALTER TABLE users ADD COLUMN phone TEXT DEFAULT ''")
        cols = {r['name'] for r in conn.execute('PRAGMA table_info(complaints)').fetchall()}
        if 'assigned_worker_id' not in cols:
            conn.execute('ALTER TABLE complaints ADD COLUMN assigned_worker_id INTEGER')
        if 'crew_note' not in cols:
            conn.execute("ALTER TABLE complaints ADD COLUMN crew_note TEXT DEFAULT ''")
        conn.execute("UPDATE complaints SET status='Pending' WHERE status IN ('Submitted','Under Review','Assigned')")
        conn.execute("UPDATE complaints SET status='Resolved' WHERE status='Completed'")
        admin_email = os.environ.get('ADMIN_EMAIL', 'admin@slf.local').lower()
        admin_password = os.environ.get('ADMIN_PASSWORD', 'Admin@12345')
        if not conn.execute('SELECT id FROM users WHERE email=?', (admin_email,)).fetchone():
            conn.execute('INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)',
                         ('Municipality Administrator', admin_email, generate_password_hash(admin_password), 'admin', datetime.now().isoformat(timespec='seconds')))

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get('user_id'):
            flash('Please log in to continue.', 'warning'); return redirect(url_for('login'))
        return fn(*args, **kwargs)
    return wrapper

def role_required(role):
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not session.get('user_id'): return redirect(url_for('login'))
            if session.get('role') != role: abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return deco
admin_required = role_required('admin')
worker_required = role_required('worker')

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.before_request
def csrf_setup():
    if 'csrf_token' not in session: session['csrf_token'] = secrets.token_hex(24)

@app.context_processor
def inject_globals(): return {'csrf_token': session.get('csrf_token', ''), 'statuses': STATUSES}

@app.route('/')
def index(): return render_template('index.html')

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        if request.form.get('csrf_token') != session.get('csrf_token'): abort(400)
        name=request.form.get('name','').strip(); email=request.form.get('email','').strip().lower(); phone=request.form.get('phone','').strip(); password=request.form.get('password','')
        digits=''.join(ch for ch in phone if ch.isdigit())
        if not name or len(name)>100 or not email or len(digits)<10 or len(password)<8:
            flash('Enter your name and email, and use a password with at least 8 characters.','danger'); return render_template('register.html')
        try:
            with db() as conn: conn.execute('INSERT INTO users(name,email,password_hash,role,created_at,phone) VALUES(?,?,?,?,?,?)',(name,email,generate_password_hash(password),'citizen',datetime.now().isoformat(timespec='seconds'),phone))
            flash('Account created. Please log in.','success'); return redirect(url_for('login'))
        except sqlite3.IntegrityError: flash('That email is already registered.','danger')
    return render_template('register.html')

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        if request.form.get('csrf_token') != session.get('csrf_token'): abort(400)
        email=request.form.get('email','').strip().lower(); password=request.form.get('password','')
        with db() as conn: user=conn.execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
        if user and check_password_hash(user['password_hash'],password):
            session.clear(); session['user_id']=user['id']; session['name']=user['name']; session['role']=user['role']; session['csrf_token']=secrets.token_hex(24)
            target={'admin':'admin_dashboard','worker':'worker_dashboard'}.get(user['role'],'dashboard')
            return redirect(url_for(target))
        flash('Incorrect email or password.','danger')
    return render_template('login.html')

@app.route('/logout', methods=['POST'])
@login_required
def logout():
    if request.form.get('csrf_token') != session.get('csrf_token'): abort(400)
    session.clear(); flash('You have been logged out.','success'); return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    if session.get('role') == 'admin': return redirect(url_for('admin_dashboard'))
    if session.get('role') == 'worker': return redirect(url_for('worker_dashboard'))
    with db() as conn: complaints=conn.execute('SELECT * FROM complaints WHERE user_id=? ORDER BY created_at DESC',(session['user_id'],)).fetchall()
    return render_template('dashboard.html',complaints=complaints)

@app.route('/report', methods=['GET','POST'])
@login_required
def report():
    if session.get('role') != 'citizen': return redirect(url_for('dashboard'))
    if request.method == 'POST':
        if request.form.get('csrf_token') != session.get('csrf_token'): abort(400)
        title=request.form.get('title','').strip(); description=request.form.get('description','').strip(); address=request.form.get('address','').strip()
        lat_raw=request.form.get('latitude','').strip(); lng_raw=request.form.get('longitude','').strip()
        if not title or not description or not address:
            flash('Please complete the title, description and address.','danger'); return render_template('report.html')
        try:
            latitude=float(lat_raw) if lat_raw else None; longitude=float(lng_raw) if lng_raw else None
            if latitude is not None and not -90<=latitude<=90: raise ValueError()
            if longitude is not None and not -180<=longitude<=180: raise ValueError()
        except ValueError:
            flash('The GPS coordinates are invalid.','danger'); return render_template('report.html')
        photo=request.files.get('photo'); filename=None
        if photo and photo.filename:
            if not allowed_file(photo.filename): flash('Photo must be PNG, JPG, JPEG or WEBP.','danger'); return render_template('report.html')
            filename=f"{secrets.token_hex(12)}_{secure_filename(photo.filename)}"; photo.save(UPLOAD_DIR/filename)
        code='SLF-'+secrets.token_hex(4).upper(); now=datetime.now().isoformat(timespec='seconds')
        with db() as conn:
            conn.execute('''INSERT INTO complaints(tracking_code,user_id,title,description,address,latitude,longitude,photo_filename,status,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)''',(code,session['user_id'],title,description,address,latitude,longitude,filename,'Pending',now,now))
        flash(f'Complaint submitted successfully. Tracking ID: {code}','success'); return redirect(url_for('dashboard'))
    return render_template('report.html')

@app.route('/track', methods=['GET','POST'])
def track():
    complaint=None
    if request.method=='POST':
        code=request.form.get('tracking_code','').strip().upper()
        with db() as conn: complaint=conn.execute('SELECT c.*,u.name AS citizen_name FROM complaints c JOIN users u ON u.id=c.user_id WHERE c.tracking_code=?',(code,)).fetchone()
        if not complaint: flash('No complaint found for that tracking ID.','warning')
    return render_template('track.html',complaint=complaint)
@app.route('/admin')
@admin_required
def admin_dashboard():

    search = request.args.get('q', '').strip()
    status = request.args.get('status', '').strip()

    query = """
        SELECT c.*,
               u.name AS citizen_name,
               u.email AS citizen_email,
               u.phone AS citizen_phone,
               w.name AS worker_name
        FROM complaints c
        JOIN users u ON u.id = c.user_id
        LEFT JOIN users w ON w.id = c.assigned_worker_id
        WHERE 1=1
    """

    params = []

    if search:
        query += """
            AND (
                c.tracking_code LIKE ?
                OR c.title LIKE ?
                OR c.address LIKE ?
                OR u.name LIKE ?
            )
        """
        term = f"%{search}%"
        params.extend([term] * 4)

    if status in STATUSES:
        query += " AND c.status = ?"
        params.append(status)

    query += " ORDER BY c.created_at DESC"

    with db() as conn:

        complaints = conn.execute(
            query, params
        ).fetchall()

        counts = {
            s: conn.execute(
                "SELECT COUNT(*) FROM complaints WHERE status=?",
                (s,)
            ).fetchone()[0]
            for s in STATUSES
        }

        total = conn.execute(
            "SELECT COUNT(*) FROM complaints"
        ).fetchone()[0]

        workers = conn.execute("""
            SELECT id, name, email
            FROM users
            WHERE role='worker'
            ORDER BY name
        """).fetchall()

    return render_template(
        'admin.html',
        complaints=complaints,
        counts=counts,
        total=total,
        selected_status=status,
        search=search,
        workers=workers
    )

@app.route('/admin/workers', methods=['POST'])
@admin_required
def add_worker():
    if request.form.get('csrf_token') != session.get('csrf_token'): abort(400)
    name=request.form.get('name','').strip(); email=request.form.get('email','').strip().lower(); password=request.form.get('password','')
    if not name or not email or len(password)<8:
        flash('Enter a worker name, email and password of at least 8 characters.','danger'); return redirect(url_for('admin_dashboard'))
    try:
        with db() as conn: conn.execute('INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)',(name,email,generate_password_hash(password),'worker',datetime.now().isoformat(timespec='seconds')))
        flash('Maintenance crew account created.','success')
    except sqlite3.IntegrityError: flash('That email address is already registered.','danger')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/complaint/<int:complaint_id>', methods=['POST'])
@admin_required
def update_complaint(complaint_id):
    if request.form.get('csrf_token') != session.get('csrf_token'): abort(400)
    status=request.form.get('status',''); note=request.form.get('admin_note','').strip()[:1000]; worker_raw=request.form.get('assigned_worker_id','').strip()
    if status not in STATUSES: abort(400)
    worker_id=None
    if worker_raw:
        try: worker_id=int(worker_raw)
        except ValueError: abort(400)
        with db() as conn:
            if not conn.execute("SELECT id FROM users WHERE id=? AND role='worker'",(worker_id,)).fetchone(): abort(400)
    with db() as conn:
        cur=conn.execute('UPDATE complaints SET status=?,admin_note=?,assigned_worker_id=?,updated_at=? WHERE id=?',(status,note,worker_id,datetime.now().isoformat(timespec='seconds'),complaint_id))
    if not cur.rowcount: abort(404)
    flash('Complaint, crew assignment and status saved.','success'); return redirect(url_for('admin_dashboard'))

@app.route('/admin/export.csv')
@admin_required
def export_csv():
    output=io.StringIO(); writer=csv.writer(output)
    writer.writerow(['Tracking ID','Complaint','Citizen','Phone/Email','Location','Status','Assigned Crew','Created','Admin Notes'])
    with db() as conn:
        rows=conn.execute('''SELECT c.*,u.name citizen,w.name worker,u.email,u.phone FROM complaints c JOIN users u ON u.id=c.user_id LEFT JOIN users w ON w.id=c.assigned_worker_id ORDER BY c.created_at DESC''').fetchall()
    for r in rows: writer.writerow([r['tracking_code'],r['title'],r['citizen'],r['phone'] or r['email'],r['address'],r['status'],r['worker'] or 'Unassigned',r['created_at'],r['admin_note']])
    response=make_response(output.getvalue()); response.headers['Content-Type']='text/csv; charset=utf-8'; response.headers['Content-Disposition']='attachment; filename=streetlight-complaints.csv'; return response

@app.route('/worker')
@worker_required
def worker_dashboard():
    with db() as conn:
        complaints=conn.execute('SELECT c.*,u.name AS citizen_name FROM complaints c JOIN users u ON u.id=c.user_id WHERE c.assigned_worker_id=? ORDER BY c.created_at DESC',(session['user_id'],)).fetchall()
    return render_template('worker.html',complaints=complaints)

@app.route('/worker/complaint/<int:complaint_id>', methods=['POST'])
@worker_required
def worker_update(complaint_id):
    if request.form.get('csrf_token') != session.get('csrf_token'): abort(400)
    status=request.form.get('status',''); note=request.form.get('crew_note','').strip()[:1000]
    if status not in ('In Progress','Resolved'): abort(400)
    with db() as conn:
        cur=conn.execute('UPDATE complaints SET status=?,crew_note=?,updated_at=? WHERE id=? AND assigned_worker_id=?',(status,note,datetime.now().isoformat(timespec='seconds'),complaint_id,session['user_id']))
    if not cur.rowcount: abort(404)
    flash('Work status updated.','success'); return redirect(url_for('worker_dashboard'))

@app.route('/uploads/<path:filename>')
def uploaded_file(filename): return send_from_directory(UPLOAD_DIR,filename)
@app.errorhandler(403)
def forbidden(_): return render_template('error.html',code=403,message='You do not have permission to view this page.'),403
@app.errorhandler(404)
def not_found(_): return render_template('error.html',code=404,message='The page you requested was not found.'),404
@app.errorhandler(413)
def too_large(_): flash('The uploaded photo is too large. Maximum size is 5 MB.','danger'); return redirect(url_for('report'))

init_db()
if __name__ == '__main__': app.run(debug=True)
