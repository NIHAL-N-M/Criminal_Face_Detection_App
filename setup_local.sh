#!/bin/bash

echo "🚀 Setting up Criminal Recognition System for local development..."

# Check if Python 3 is installed
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is not installed. Please install Python 3.8 or higher."
    exit 1
fi

# Check Python version
PYTHON_VERSION=$(python3 --version | cut -d' ' -f2 | cut -d'.' -f1,2)
echo "✓ Found Python $PYTHON_VERSION"

# Create virtual environment if it doesn't exist
if [ ! -d ".venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv .venv
fi

# Activate virtual environment
echo "🔌 Activating virtual environment..."
source .venv/bin/activate

# Upgrade pip
echo "⬆️  Upgrading pip..."
pip install --upgrade pip

# Install system dependencies for macOS (if on macOS)
if [[ "$OSTYPE" == "darwin"* ]]; then
    echo "🍎 Detected macOS. Checking for Homebrew dependencies..."
    
    # Check if cmake is installed (needed for dlib)
    if ! command -v cmake &> /dev/null; then
        echo "⚠️  cmake not found. Installing via Homebrew..."
        if command -v brew &> /dev/null; then
            brew install cmake
        else
            echo "❌ Homebrew not found. Please install cmake manually: brew install cmake"
        fi
    fi
fi

# Install Python dependencies
echo "📥 Installing Python dependencies..."
echo "⚠️  Note: face_recognition installation may take 5-10 minutes as it compiles dlib..."

pip install -r requirements.txt

# Run migrations
echo "🗄️  Running database migrations..."
python manage.py migrate

# Create default user if it doesn't exist
echo "👤 Checking for default user..."
python manage.py shell << EOF
from facerecognititon.models import User
if not User.objects.filter(email='jnnce@gmail.com').exists():
    User.objects.create(
        first_name='Jnnce',
        last_name='User',
        email='jnnce@gmail.com',
        password='jnnce'
    )
    print("✓ Created default user: jnnce@gmail.com / jnnce")
else:
    print("✓ Default user already exists")
EOF

# Collect static files
echo "📁 Collecting static files..."
python manage.py collectstatic --noinput

echo ""
echo "✅ Setup complete!"
echo ""
echo "To start the server, run:"
echo "  source .venv/bin/activate"
echo "  python manage.py runserver"
echo ""
echo "Or use the start script:"
echo "  ./start_local.sh"
echo ""

