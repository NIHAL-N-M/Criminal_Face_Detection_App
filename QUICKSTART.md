# Quick Start - Local Hosting

## 🚀 Fastest Way to Get Started

### Step 1: Run Setup
```bash
./setup_local.sh
```

This will:
- ✅ Create virtual environment
- ✅ Install all dependencies (may take 5-10 minutes)
- ✅ Set up database
- ✅ Create default user

### Step 2: Start Server
```bash
./start_local.sh
```

### Step 3: Open in Browser
Go to: **http://127.0.0.1:8000**

### Step 4: Login
- **Email:** `gayatri@gmail.com`
- **Password:** `gayatri`

---

## 📋 Manual Setup (if scripts don't work)

```bash
# 1. Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install dependencies (macOS - install cmake first)
brew install cmake  # Only on macOS
pip install -r requirements.txt

# 3. Setup database
python manage.py migrate

# 4. Create user (optional - default user should exist)
python manage.py shell
# Then in shell:
from facerecognititon.models import User
User.objects.create(first_name='Gayatri', last_name='User', email='gayatri@gmail.com', password='gayatri')

# 5. Start server
python manage.py runserver
```

---

## ⚠️ Troubleshooting

**Installation takes too long?**
- `face_recognition` compiles dlib from source - this is normal (5-10 minutes)

**Camera not working on macOS?**
```bash
export OPENCV_AVFOUNDATION_SKIP_AUTH=1
```

**Port already in use?**
```bash
python manage.py runserver 8001
```

For more details, see `LOCAL_SETUP.md`

