#!/bin/bash
set -e

# Criminal Recognition System - Local Hosting Script
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

# Virtual environment validation
if [ ! -d ".venv" ]; then
    echo "❌ Virtual environment not found at .venv"
    echo "Creating one now..."
    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
else
    source .venv/bin/activate
fi

# Environment variables
export DJANGO_DEBUG=True
export ALLOWED_HOSTS="*"
export DB_PATH="db.sqlite3"
export OPENCV_AVFOUNDATION_SKIP_AUTH=1

# Default port is 8010 to prevent clashes with other local services
PORT="${PORT:-${1:-8010}}"

# Apply any pending migrations
python manage.py migrate --noinput

# Collect static assets
python manage.py collectstatic --noinput

echo ""
echo "=================================================================="
echo "🛡️  CRIMINAL RECOGNITION SYSTEM - HOSTED & ACTIVE"
echo "🏢 A Product of FraudLens Technologies LLP"
echo "=================================================================="
echo "🌐 Local Access URL:   http://127.0.0.1:${PORT}/"
echo "🌐 Network Access URL: http://0.0.0.0:${PORT}/"
echo "👤 Admin Account:      jnnce@gmail.com"
echo "🔑 Admin Password:     admin123"
echo "📹 Webcam Mode:        Live In-Browser HUD & Native OpenCV"
echo "=================================================================="
echo "Press Ctrl+C to stop the server."
echo ""

exec python manage.py runserver 0.0.0.0:${PORT}
