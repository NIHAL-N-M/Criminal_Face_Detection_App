# Local Development Setup

This guide will help you run the Criminal Recognition System on your local machine.

## Prerequisites

### macOS
- Python 3.8 or higher
- Homebrew (for installing cmake)
- Xcode Command Line Tools: `xcode-select --install`

### Linux
- Python 3.8 or higher
- Build tools: `sudo apt-get install build-essential cmake`

### Windows
- Python 3.8 or higher
- Visual Studio Build Tools (for compiling dlib)

## Quick Start

### Option 1: Automated Setup (Recommended)

1. **Run the setup script:**
   ```bash
   ./setup_local.sh
   ```
   
   This will:
   - Create a virtual environment
   - Install all dependencies
   - Run database migrations
   - Create a default superuser
   - Collect static files

2. **Start the server:**
   ```bash
   ./start_local.sh
   ```

3. **Access the application:**
   - Open your browser and go to: `http://127.0.0.1:8000`
   - Login with:
     - Email: `gayatri@gmail.com`
     - Password: `gayatri`

### Option 2: Manual Setup

1. **Create and activate virtual environment:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

2. **Install system dependencies (macOS):**
   ```bash
   brew install cmake
   ```

3. **Install Python dependencies:**
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```
   
   ⚠️ **Note:** Installing `face_recognition` may take 5-10 minutes as it compiles dlib from source.

4. **Run migrations:**
   ```bash
   python manage.py migrate
   ```

5. **Create superuser (optional):**
   ```bash
   python manage.py createsuperuser
   ```
   
   Or use the default credentials:
   - Email: `gayatri@gmail.com`
   - Password: `gayatri`
   
   To create the default user:
   ```bash
   python manage.py shell
   ```
   Then in the shell:
   ```python
   from django.contrib.auth import get_user_model
   User = get_user_model()
   User.objects.create_superuser('gayatri@gmail.com', 'gayatri', email='gayatri@gmail.com')
   exit()
   ```

6. **Collect static files:**
   ```bash
   python manage.py collectstatic --noinput
   ```

7. **Start the development server:**
   ```bash
   python manage.py runserver
   ```

8. **Access the application:**
   - Open: `http://127.0.0.1:8000`

## Troubleshooting

### Issue: `face_recognition` installation fails

**macOS:**
```bash
# Install cmake first
brew install cmake

# Then try installing again
pip install face_recognition
```

**Linux:**
```bash
sudo apt-get update
sudo apt-get install build-essential cmake libopenblas-dev liblapack-dev
pip install face_recognition
```

**Windows:**
- Install Visual Studio Build Tools
- Or use pre-compiled wheels if available

### Issue: Camera/webcam not working (macOS)

Add this environment variable:
```bash
export OPENCV_AVFOUNDATION_SKIP_AUTH=1
```

Or add it to your shell profile (`~/.zshrc` or `~/.bash_profile`):
```bash
echo 'export OPENCV_AVFOUNDATION_SKIP_AUTH=1' >> ~/.zshrc
source ~/.zshrc
```

### Issue: Database errors

Reset the database:
```bash
rm db.sqlite3
python manage.py migrate
python manage.py createsuperuser
```

### Issue: Static files not loading

Collect static files:
```bash
python manage.py collectstatic --noinput
```

### Issue: Port already in use

Use a different port:
```bash
python manage.py runserver 8001
```

## Development Tips

### Running with custom settings

Create a `local_settings.py` file (optional):
```python
# local_settings.py
DEBUG = True
ALLOWED_HOSTS = ['localhost', '127.0.0.1']
```

### Accessing the admin panel

- URL: `http://127.0.0.1:8000/admin`
- Use your superuser credentials

### Viewing database

You can use Django's shell:
```bash
python manage.py shell
```

Or use a SQLite browser tool to open `db.sqlite3`

### Running tests

```bash
python manage.py test
```

## Features to Test Locally

1. **Login System**
   - Go to the login page
   - Use credentials: `gayatri@gmail.com` / `gayatri`

2. **Add Criminals**
   - Navigate to "Add Criminals"
   - Fill in criminal details and upload photos

3. **View Criminals**
   - View all criminals in the database

4. **Identify Criminals**
   - Upload a photo to identify criminals
   - Use webcam for live detection

5. **Track Criminals**
   - View last spotted locations and times

## Environment Variables

For local development, you can set these (optional):
```bash
export DJANGO_DEBUG=True
export ALLOWED_HOSTS=localhost,127.0.0.1
export DB_PATH=db.sqlite3
```

The application will use sensible defaults if these are not set.

## Next Steps

Once running locally, you can:
- Add more criminals to the database
- Test face recognition features
- Customize the application
- Prepare for production deployment

For production deployment, see `DEPLOYMENT.md`

