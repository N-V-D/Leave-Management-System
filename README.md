# Leave Management System

A Flask-based leave management application with employee registration, authenticated dashboards, admin approval workflows, and SQLite storage.

## Features

- Employee account registration and login
- Admin login and approval panel
- Leave request validation with overlapping detection
- Status badges for pending, approved, and rejected requests
- Admin comments and search/filter support
- Docker support with containerized deployment

## Getting Started

### Prerequisites

- Python 3.10+
- Docker and Docker Compose (optional)

### Run Locally

1. Open a terminal in the project folder.
2. (Optional) Create a virtual environment and activate it:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
3. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
4. Initialize the database (schema and default admin will be created):
   ```powershell
   python app\database.py
   ```
5. Start the application:
   ```powershell
   python app\app.py
   ```
6. Open `http://localhost:5000` in your browser.

### Default Admin

A default admin account is created automatically when the database is initialized:

- Username: `admin`
- Password: `admin123`

### Run with Docker

Build and run the container:

```powershell
cd E:\PROJECTS\devops\leave-management-system
docker build -t leave-system .
docker-compose up
```

App will be available at `http://localhost:5000`.
