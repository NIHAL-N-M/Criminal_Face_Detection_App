#!/bin/bash

# Local development server startup script

# Check if virtual environment exists
if [ ! -d ".venv" ]; then
    echo "❌ Virtual environment not found. Please run ./setup_local.sh first"
    exit 1
fi

# Activate virtual environment
source .venv/bin/activate

# Set environment variables for local development
export DJANGO_DEBUG=True
export ALLOWED_HOSTS=localhost,127.0.0.1
export DB_PATH=db.sqlite3

# Fix camera permissions for macOS
if [[ "$OSTYPE" == "darwin"* ]]; then
    export OPENCV_AVFOUNDATION_SKIP_AUTH=1
fi

# Run migrations (in case of any pending migrations)
python manage.py migrate --noinput

# Start Django development server
echo "🚀 Starting Django development server..."
echo "📍 Server will be available at: http://127.0.0.1:8000"
echo "👤 Default login: gayatri@gmail.com / gayatri"
echo ""
echo "Press Ctrl+C to stop the server"
echo ""

python manage.py runserver

