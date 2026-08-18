# StatiFy — Group Member Project Setup Guide

This guide provides step-by-step instructions to clone, configure, and run **StatiFy** on a new computer.

---

## 📋 Prerequisites

Before starting, ensure the following software is installed on your computer:

1. **Git**: [Download & Install Git](https://git-scm.com/downloads)
2. **Python** (version 3.11 or higher): [Download Python](https://www.python.org/downloads/)
   * *Windows tip*: Check the box for **"Add python.exe to PATH"** during installation.
3. **Node.js** (version 18 or 20 LTS recommended): [Download Node.js](https://nodejs.org/)
4. **Code Editor**: [VS Code](https://code.visualstudio.com/) (recommended)

To verify installation, open your terminal (PowerShell / Command Prompt / macOS Terminal) and run:
```bash
git --version
python --version   # or python3 --version
node -v
npm -v
```

---

## 1. 📥 Clone the Repository

Open your terminal and navigate to the directory where you want to store project folders:

```bash
git clone https://github.com/callMeJZ/StatiFy.git
cd StatiFy
```

---

## 2. ⚙️ Environment & Database Credentials

Ask your team lead/group members for the active **Supabase project credentials** or set up your own Supabase project.

You will need the following values:
* `DATABASE_URL` (PostgreSQL connection string)
* `SUPABASE_URL` (e.g. `https://your-project-ref.supabase.co`)

---

## 3. 🐍 Backend Setup (FastAPI + Python)

### Step 3.1: Navigate to the backend directory
```bash
cd backend
```

### Step 3.2: Create a Python Virtual Environment
* **Windows (PowerShell / CMD):**
  ```powershell
  python -m venv .venv
  ```
* **macOS / Linux:**
  ```bash
  python3 -m venv .venv
  ```

### Step 3.3: Activate the Virtual Environment
* **Windows PowerShell:**
  ```powershell
  .\.venv\Scripts\Activate.ps1
  ```
  *(If you get a script execution policy error in PowerShell, run: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first)*

* **Windows Command Prompt (CMD):**
  ```cmd
  .\.venv\Scripts\activate.bat
  ```

* **macOS / Linux:**
  ```bash
  source .venv/bin/activate
  ```

### Step 3.4: Install Backend Dependencies
```bash
python -m pip install --upgrade pip
python -m pip install -e ".[test]"
```

### Step 3.5: Configure Backend Environment Variables
Create a file named `.env` inside the `backend/` folder (or copy from `.env.example` if present):

```env
DATABASE_URL=postgresql+psycopg://postgres:[YOUR-PASSWORD]@db.[YOUR-PROJECT-REF].supabase.co:5432/postgres
SUPABASE_URL=https://[YOUR-PROJECT-REF].supabase.co
SUPABASE_JWKS_URL=https://[YOUR-PROJECT-REF].supabase.co/auth/v1/.well-known/jwks.json
SUPABASE_JWT_ISSUER=https://[YOUR-PROJECT-REF].supabase.co/auth/v1
SUPABASE_JWT_AUDIENCE=authenticated
CORS_ORIGINS=http://localhost:5173
```
> 💡 *Replace `[YOUR-PASSWORD]` and `[YOUR-PROJECT-REF]` with your team's actual Supabase details.*

### Step 3.6: Run Database Migrations
Make sure your database connection string in `.env` is correct, then run Alembic:
```bash
alembic upgrade head
```

### Step 3.7: Start the Backend Server
```bash
uvicorn app.main:app --reload --port 8000
```
- Open [http://localhost:8000/api/health](http://localhost:8000/api/health) in your browser. You should see `{"status":"ok"}`.
- Leave this terminal window running.

---

## 4. 💻 Frontend Setup (React + Vite + TypeScript)

Open a **new terminal window or tab** and navigate to the project root.

### Step 4.1: Navigate to the frontend directory
```bash
cd frontend
```

### Step 4.2: Install Node Packages
```bash
npm install
```

### Step 4.3: Configure Frontend Environment Variables
Create a file named `.env.local` in the `frontend/` folder with the following content:

```env
VITE_API_BASE_URL=http://localhost:8000/api
```

### Step 4.4: Start the Frontend Development Server
```bash
npm run dev
```
- Open [http://localhost:5173](http://localhost:5173) in your browser to view the application!
- Leave this terminal window running alongside the backend.

---

## 🧪 5. Verification & Testing

To confirm everything works correctly on your machine:

### Test Backend
In the `backend/` folder (with `.venv` activated):
```bash
pytest
```

### Test Frontend
In the `frontend/` folder:
```bash
npm test
npm run build
```

---

## ❓ Troubleshooting & FAQs

1. **PowerShell Script Execution Error on Windows:**
   - *Error:* `cannot be loaded because running scripts is disabled on this system.`
   - *Fix:* Run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in PowerShell, then retry activating `.venv`.

2. **Database Connection Error on Backend Startup or Alembic Migration:**
   - *Fix:* Verify your database password in `backend/.env`. Ensure there are no unescaped special characters in the password or wrap special characters properly. Ensure internet access to Supabase.

3. **Port 8000 or 5173 already in use:**
   - *Fix:* Close existing Python/Node processes or change the port in command line parameters.

4. **Frontend cannot talk to Backend:**
   - *Fix:* Verify backend is running on `http://localhost:8000` and `frontend/.env.local` contains `VITE_API_BASE_URL=http://localhost:8000/api`.

---

## 🛠️ Summary Quick Reference

| Action | Command (Backend) | Command (Frontend) |
|---|---|---|
| **Location** | `cd backend` | `cd frontend` |
| **Setup Env** | Create `backend/.env` | Create `frontend/.env.local` |
| **Install** | `pip install -e ".[test]"` | `npm install` |
| **Run Server** | `uvicorn app.main:app --reload --port 8000` | `npm run dev` |
| **Run Tests** | `pytest` | `npm test` |
