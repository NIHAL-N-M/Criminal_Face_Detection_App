# Deployment Guide

**A Product of FraudLens Technologies LLP**

This guide will help you deploy the Criminal Recognition System to production.

## Prerequisites

- A GitHub account
- A Render account (free tier available)
- Your code pushed to a GitHub repository

## Deployment Options

### Option 1: Deploy to Render (Recommended)

Render is configured with `render.yaml` for easy deployment.

#### Steps:

1. **Push your code to GitHub**
   ```bash
   git init
   git add .
   git commit -m "Initial commit"
   git remote add origin <your-github-repo-url>
   git push -u origin main
   ```

2. **Deploy on Render**
   - Go to [Render Dashboard](https://dashboard.render.com)
   - Click "New +" → "Blueprint"
   - Connect your GitHub repository
   - Render will automatically detect `render.yaml` and configure the service
   - Click "Apply" to deploy

3. **Environment Variables**
   - Render will automatically generate `DJANGO_SECRET_KEY`
   - Other variables are set in `render.yaml`
   - You can add custom variables in the Render dashboard if needed

4. **Access your application**
   - Once deployed, Render will provide a URL like: `https://criminal-recognition.onrender.com`
   - The database and media files are stored on a persistent disk at `/data`

#### Important Notes:
- The free tier on Render spins down after 15 minutes of inactivity
- First deployment may take 10-15 minutes (Docker build)
- Database migrations run automatically on startup
- Static files are collected automatically

### Option 2: Deploy to Other Platforms

#### Railway

1. Install Railway CLI: `npm i -g @railway/cli`
2. Run: `railway init`
3. Run: `railway up`
4. Set environment variables in Railway dashboard:
   - `DJANGO_SECRET_KEY` (generate a secure key)
   - `DJANGO_DEBUG=false`
   - `ALLOWED_HOSTS=your-domain.railway.app`
   - `DB_PATH=/data/db.sqlite3`

#### Heroku

1. Install Heroku CLI
2. Create `Procfile`:
   ```
   web: gunicorn project28.wsgi:application --bind 0.0.0.0:$PORT --workers 3
   ```
3. Run:
   ```bash
   heroku create
   heroku config:set DJANGO_SECRET_KEY=$(python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())')
   heroku config:set DJANGO_DEBUG=false
   heroku config:set ALLOWED_HOSTS=your-app.herokuapp.com
   git push heroku main
   ```

#### Docker (Any Platform)

1. Build the image:
   ```bash
   docker build -t criminal-recognition .
   ```

2. Run the container:
   ```bash
   docker run -d \
     -p 8000:8000 \
     -e DJANGO_SECRET_KEY=your-secret-key \
     -e DJANGO_DEBUG=false \
     -e ALLOWED_HOSTS=* \
     -e DB_PATH=/data/db.sqlite3 \
     -v $(pwd)/data:/data \
     -v $(pwd)/media:/app/media \
     criminal-recognition
   ```

## Post-Deployment

1. **Create a superuser** (if needed):
   ```bash
   # On Render, use the Shell in the dashboard
   python manage.py createsuperuser
   ```

2. **Access the admin panel**:
   - URL: `https://your-domain.com/admin`
   - Use the superuser credentials you created

3. **Default Login Credentials** (from README):
   - Email: `jnnce@gmail.com`
   - Password: `admin123`
   - Note: You may need to create this user first or use the admin panel

## Troubleshooting

### Static files not loading
- Ensure `whitenoise` is in `MIDDLEWARE` (already configured)
- Check that `STATIC_ROOT` is set correctly
- Verify `collectstatic` ran during deployment

### Database errors
- Ensure the persistent disk is mounted at `/data`
- Check that `DB_PATH` environment variable is set
- Run migrations manually if needed: `python manage.py migrate`

### Media files not accessible
- Ensure media directory has write permissions
- Check that `MEDIA_ROOT` and `MEDIA_URL` are configured correctly
- Verify the volume mount for media files

### Face recognition not working
- Ensure all system dependencies are installed (cmake, dlib, etc.)
- Check that `face_recognition` library installed correctly
- Verify OpenCV is working: `python -c "import cv2; print(cv2.__version__)"`

## Security Checklist

- [x] `DEBUG=False` in production
- [x] `SECRET_KEY` from environment variable
- [x] `ALLOWED_HOSTS` configured
- [x] Static files served via WhiteNoise
- [ ] HTTPS enabled (Render provides this automatically)
- [ ] Strong admin passwords
- [ ] Regular backups of database

## Support

For issues or questions:
- Check Render logs in the dashboard
- Review Django logs: `python manage.py runserver` locally
- Check application logs in the hosting platform

