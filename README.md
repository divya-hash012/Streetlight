# Streetlight Fault Reporting System (SLF)

A working Flask + SQLite college-project demo. Citizens can register, report a faulty streetlight with a photo and optional GPS coordinates, and track the complaint. A municipality administrator can review complaints, create maintenance crew accounts, assign crews and update maintenance status. Maintenance workers have a separate dashboard for their assigned work.

## Features

- Citizen registration and login with mobile contact (passwords are securely hashed)
- Complaint submission with description, address, photo and GPS coordinates
- Unique tracking ID for every complaint
- Citizen dashboard showing their submitted complaints
- Public tracking by tracking ID
- Admin dashboard with status counts, search and filtering
- Municipal admin dashboard with complaint statistics, search and filters
- Add maintenance crew / electrician accounts
- Assign each complaint to a maintenance worker
- Update status: Pending, In Progress or Resolved
- Technician work notes and CSV export
- Separate worker dashboard for assigned jobs
- SQLite database created automatically on first run
- Responsive layout for desktop and mobile

## Requirements

- Python 3.10 or newer
- Internet connection for the optional Leaflet map tiles (the rest of the app runs locally)

## Run locally

1. Extract the ZIP.
2. Open a terminal in the `slf_report_system` folder.
3. Create and activate a virtual environment:

   **Windows**
   ```bash
   py -m venv venv
   venv\\Scripts\\activate
   ```

   **macOS/Linux**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

4. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
5. Start the app:
   ```bash
   python app.py
   ```
6. Open `http://127.0.0.1:5000` in your browser.

## Demo administrator

For a fresh local database, the app creates this demo administrator:

- Email: `admin@slf.local`
- Password: `Admin@12345`

Change these credentials before deploying. You can set custom credentials before the first run:

**Windows PowerShell**
```powershell
$env:ADMIN_EMAIL="your-admin@example.com"
$env:ADMIN_PASSWORD="use-a-long-unique-password"
$env:SECRET_KEY="a-long-random-secret"
python app.py
```

**macOS/Linux**
```bash
export ADMIN_EMAIL="your-admin@example.com"
export ADMIN_PASSWORD="use-a-long-unique-password"
export SECRET_KEY="a-long-random-secret"
python app.py
```

The admin account is created only if that email is not already in the database. If you already ran the app, changing the environment variables will not change the existing account password.

## Citizen test

1. Click **Create account** and register a citizen account.
2. Log in and choose **Report a fault**.
3. Enter a title, description and address.
4. Optionally click **Use my location** and attach a JPG/PNG/WEBP photo (maximum 5 MB).
5. Submit. Your dashboard displays a tracking ID.
6. Open **Track complaint** and enter that ID.

## Admin and maintenance crew test

1. Log out of the citizen account.
2. Log in with the demo admin credentials.
3. In the Municipal Admin Dashboard, add a maintenance crew account (name, email and password).
4. In All complaint records, click Manage, choose Pending / In Progress / Resolved, assign a crew and save.
5. The crew member can log in with the account created by the admin and view assigned work at the My Assigned Work dashboard. The crew can update progress and add technician notes.
6. The citizen can use Track complaint to see the current status.

The earlier database is migrated automatically when the updated app starts: old Submitted / Under Review / Assigned states are mapped to Pending, and Completed is mapped to Resolved. Back up `slf.db` before upgrading.

## Database

SQLite database file: `slf.db` (created automatically beside `app.py`).

Tables:
- `users`: name, email, password hash, role and created date
- `complaints`: tracking ID, citizen, description, address, GPS coordinates, photo filename, status, admin note and timestamps

To reset the demo data, stop the server and delete `slf.db`. The next run creates a clean database and demo admin. Back up the database before doing this.

## Deployment notes

This starter is intended for local demonstration and learning. Before public deployment:

- Set a strong random `SECRET_KEY`, unique admin email and strong admin password.
- Turn off Flask debug mode and use a production WSGI server such as Gunicorn.
- Use HTTPS.
- Add rate limiting, email verification, password reset, audit history and stronger CSRF protection.
- Use persistent storage for SQLite and uploaded images, or move to managed database/object storage.
- Restrict access to uploaded images if reports may contain personal information.
- Obtain consent before collecting GPS coordinates; location permission is optional.
- Review your hosting provider's support for persistent disk storage. Some free hosts erase local files or databases on restart.

## Project structure

```text
slf_report_system/
├── app.py
├── requirements.txt
├── README.md
├── slf.db                 # generated at first run
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── report.html
│   ├── track.html
│   ├── admin.html
│   └── error.html
└── static/
    ├── css/style.css
    ├── js/main.js
    └── uploads/
```
