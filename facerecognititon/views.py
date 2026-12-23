from urllib.parse import unquote
from django.shortcuts import render, redirect, get_object_or_404
from django.core.files.storage import FileSystemStorage
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib import messages
from django.conf import settings
from django.contrib.auth import logout
from django.utils import timezone
import bcrypt
import csv
import datetime
import os
import re
import secrets
import time
from PIL import Image, ImageDraw
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response
from rest_framework import status


class FileView(APIView):
    parser_classes = (MultiPartParser, FormParser)

    def post(self, request, *args, **kwargs):
        from .serializers import FileSerializer
        file_serializer = FileSerializer(data=request.data)
        if file_serializer.is_valid():
            file_serializer.save()
            return Response(file_serializer.data, status=status.HTTP_201_CREATED)
        return Response(file_serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# ---------------------------------------------------------------------------
# Security, Session & Helper Utilities
# ---------------------------------------------------------------------------

KNOWN_ENCODINGS_CACHE = None
CACHE_TIMESTAMP = 0


def _invalidate_encodings_cache():
    """Clear the cached 128-D facial embeddings so DB updates take effect immediately."""
    global KNOWN_ENCODINGS_CACHE, CACHE_TIMESTAMP
    KNOWN_ENCODINGS_CACHE = None
    CACHE_TIMESTAMP = 0


def _hash_password(raw_password):
    """Hash a plaintext password using bcrypt (supports both py-bcrypt and bcrypt)."""
    if hasattr(bcrypt, 'checkpw'):
        hashed = bcrypt.hashpw(raw_password.encode('utf-8'), bcrypt.gensalt())
        return hashed.decode('utf-8') if isinstance(hashed, bytes) else hashed
    return bcrypt.hashpw(raw_password, bcrypt.gensalt())


def _verify_password(raw_password, stored_password):
    """
    Verify a login password against either a bcrypt hash or a legacy plaintext value.
    Returns (is_valid, needs_upgrade).
    """
    if not stored_password:
        return False, False
    if stored_password.startswith(('$2b$', '$2a$', '$2y$')):
        try:
            if hasattr(bcrypt, 'checkpw'):
                valid = bcrypt.checkpw(raw_password.encode('utf-8'), stored_password.encode('utf-8'))
            else:
                rehashed = bcrypt.hashpw(raw_password, stored_password)
                valid = secrets.compare_digest(rehashed, stored_password)
            return valid, False
        except Exception:
            return False, False
    valid = secrets.compare_digest(raw_password, stored_password)
    return valid, valid


def _require_login(request):
    if 'id' not in request.session:
        messages.error(request, 'Please log in to continue')
        return False
    return True


def _is_admin_user(request):
    from .models import User
    try:
        user = User.objects.get(id=request.session['id'])
        return user.email == 'jnnce@gmail.com'
    except Exception:
        return False


def _abs_media_path(p):
    """
    Robustly resolves a stored or uploaded media path to an existing absolute file path.
    Handles legacy full paths, relative paths, percent-encoding, and folder renames.
    """
    if not p:
        return ''
    p = unquote(str(p)).strip()

    if os.path.isabs(p) and os.path.isfile(p):
        return p

    p_clean = p.lstrip('/')
    candidate1 = os.path.join(settings.BASE_DIR, p_clean)
    if os.path.isfile(candidate1):
        return candidate1

    if 'media/' in p:
        rel_media = p.split('media/', 1)[1]
        candidate2 = os.path.join(settings.MEDIA_ROOT, rel_media)
        if os.path.isfile(candidate2):
            return candidate2

    base_candidate = os.path.join(settings.MEDIA_ROOT, os.path.basename(p))
    if os.path.isfile(base_candidate):
        return base_candidate

    return candidate1


def _load_rgb_image(img_path):
    """
    Load an image from disk as a contiguous uint8 RGB numpy array,
    with OpenCV first and PIL/HEIF fallback. Returns None on failure.
    """
    import cv2
    import numpy as np

    if not img_path or not os.path.isfile(img_path):
        return None

    img_bgr = cv2.imread(img_path)
    if img_bgr is not None:
        img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
        return np.ascontiguousarray(img_rgb, dtype=np.uint8)

    try:
        from pillow_heif import register_heif_opener
        try:
            register_heif_opener()
        except Exception:
            pass
    except ImportError:
        pass

    try:
        pil_img = Image.open(img_path).convert('RGB')
        return np.ascontiguousarray(np.array(pil_img), dtype=np.uint8)
    except Exception:
        return None


def _parse_lat_lon(latitude, longitude):
    """Parse stored coordinate strings like '12.9716° N' into numeric (lat, lon) floats."""
    def _parse_coord(val, neg_dir):
        if not val:
            return None
        s = str(val).strip()
        match = re.search(r'[-+]?\d+(?:\.\d+)?', s)
        if not match:
            return None
        num = float(match.group(0))
        if neg_dir in s.upper() and num > 0:
            num = -num
        return num

    lat = _parse_coord(latitude, 'S')
    lon = _parse_coord(longitude, 'W')
    if lat is None or lon is None:
        return None, None
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return None, None
    return lat, lon


def _build_map_url(latitude, longitude):
    """Parse stored coordinate strings into a Google Maps link."""
    lat, lon = _parse_lat_lon(latitude, longitude)
    if lat is not None and lon is not None:
        return f"https://www.google.com/maps?q={lat},{lon}"
    return ""


def _build_movement_tracks(status_filter='Wanted'):
    """
    Build chronological movement trails per suspect from CriminalLastSpotted.
    Collapses consecutive detections at the same rounded (lat, lon) into one
    waypoint dot with sighting count and first/last seen timestamps.
    """
    from .models import CriminalLastSpotted

    qs = CriminalLastSpotted.objects.all()
    if status_filter:
        qs = qs.filter(status=status_filter)
    qs = qs.order_by('created_at').values(
        'id', 'name', 'aadhar_no', 'address', 'picture', 'status',
        'latitude', 'longitude', 'created_at'
    )

    palette = ['#ef4444', '#38bdf8', '#f59e0b', '#10b981', '#a855f7', '#ec4899']
    grouped = {}

    for row in qs.iterator():
        lat, lon = _parse_lat_lon(row['latitude'], row['longitude'])
        if lat is None or lon is None:
            continue

        aadhar = row['aadhar_no'] or row['name']
        if aadhar not in grouped:
            color = palette[len(grouped) % len(palette)]
            grouped[aadhar] = {
                'aadhar_no': aadhar,
                'name': row['name'],
                'address': row['address'],
                'status': row['status'],
                'color': color,
                'waypoints': [],
            }

        track = grouped[aadhar]
        ts_str = timezone.localtime(row['created_at']).strftime('%Y-%m-%d %H:%M:%S')
        coord_key = (round(lat, 5), round(lon, 5))

        if track['waypoints']:
            last_wp = track['waypoints'][-1]
            if (round(last_wp['lat'], 5), round(last_wp['lon'], 5)) == coord_key:
                last_wp['last_seen'] = ts_str
                last_wp['count'] += 1
                if row['picture']:
                    last_wp['picture'] = f"/{row['picture'].lstrip('/')}"
                continue

        track['waypoints'].append({
            'id': row['id'],
            'lat': lat,
            'lon': lon,
            'address': row['address'],
            'picture': f"/{row['picture'].lstrip('/')}" if row['picture'] else '',
            'first_seen': ts_str,
            'last_seen': ts_str,
            'count': 1,
            'is_latest': False,
        })

    tracks = list(grouped.values())
    for track in tracks:
        if track['waypoints']:
            track['waypoints'][-1]['is_latest'] = True
            track['last_seen'] = track['waypoints'][-1]['last_seen']
            track['total_waypoints'] = len(track['waypoints'])
            track['total_sightings'] = sum(w['count'] for w in track['waypoints'])
    tracks.sort(key=lambda t: t.get('last_seen', ''), reverse=True)
    return tracks


def _get_known_face_encodings():
    """Return cached 128-D face encodings and metadata for all registered criminals."""
    global KNOWN_ENCODINGS_CACHE, CACHE_TIMESTAMP
    now = time.time()
    if KNOWN_ENCODINGS_CACHE is not None and (now - CACHE_TIMESTAMP < 60):
        return KNOWN_ENCODINGS_CACHE

    import face_recognition
    from .models import Criminal

    encodings = []
    names = []
    aadhars = []
    statuses = []
    addresses = []
    pictures = []

    for criminal in Criminal.objects.all():
        try:
            img_path = _abs_media_path(criminal.picture)
            img_rgb = _load_rgb_image(img_path)
            if img_rgb is None:
                continue
            face_encs = face_recognition.face_encodings(img_rgb)
            if face_encs:
                encodings.append(face_encs[0])
                names.append(criminal.name)
                aadhars.append(criminal.aadhar_no)
                statuses.append(criminal.status)
                addresses.append(criminal.address)
                pictures.append(criminal.picture)
        except Exception:
            continue

    KNOWN_ENCODINGS_CACHE = {
        'encodings': encodings,
        'names': names,
        'aadhars': aadhars,
        'statuses': statuses,
        'addresses': addresses,
        'pictures': pictures,
    }
    CACHE_TIMESTAMP = now
    return KNOWN_ENCODINGS_CACHE


def _match_face_encoding(face_encoding, known, tolerance=0.55):
    """Compare a single face encoding against known DB encodings."""
    import numpy as np
    import face_recognition

    known_encodings = known['encodings']
    if not known_encodings:
        return {'matched': False, 'confidence': 0.0}

    face_distances = face_recognition.face_distance(known_encodings, face_encoding)
    best_idx = int(np.argmin(face_distances))
    min_dist = float(face_distances[best_idx])

    if min_dist < tolerance:
        status_val = known['statuses'][best_idx]
        return {
            'matched': True,
            'name': known['names'][best_idx],
            'aadhar_no': known['aadhars'][best_idx],
            'status': status_val,
            'address': known['addresses'][best_idx],
            'picture': known['pictures'][best_idx],
            'is_wanted': (status_val == 'Wanted'),
            'distance': round(min_dist, 4),
            'confidence': round(max(0.0, (1.0 - min_dist)) * 100, 1),
        }

    return {'matched': False, 'confidence': 0.0, 'distance': round(min_dist, 4)}


def _log_wanted_sighting(
    match,
    latitude='12.9716° N',
    longitude='77.5946° E',
    picture_override=None,
    snapshot_builder=None,
):
    """Log a wanted suspect detection with a 15-second per-suspect throttle.

    Returns (logged: bool, picture_path: str | None) and only invokes
    ``snapshot_builder`` when a new sighting record will actually be created.
    """
    from .models import CriminalLastSpotted

    cutoff = timezone.now() - datetime.timedelta(seconds=15)
    recent = CriminalLastSpotted.objects.filter(
        aadhar_no=match['aadhar_no'],
        created_at__gte=cutoff,
    )
    if recent.exists():
        return False, None

    picture_path = picture_override
    if picture_path is None and snapshot_builder is not None:
        picture_path = snapshot_builder()

    CriminalLastSpotted.objects.create(
        name=match['name'],
        aadhar_no=match['aadhar_no'],
        address=match['address'],
        picture=picture_path or match['picture'],
        status='Wanted',
        latitude=latitude or '12.9716° N',
        longitude=longitude or '77.5946° E',
    )
    return True, picture_path


def _annotate_pil_image(pil_image, face_locations, face_results):
    """Draw color-coded boxes and labels on a PIL Image and return it."""
    draw = ImageDraw.Draw(pil_image)
    for (top, right, bottom, left), res in zip(face_locations, face_results):
        if res['matched']:
            color = (239, 68, 68) if res['is_wanted'] else (16, 185, 129)
            tag = "[WANTED] " if res['is_wanted'] else ""
            label = f"{tag}{res['name']} ({res['confidence']}%)"
        else:
            color = (6, 182, 212)
            label = "Unregistered"

        draw.rectangle(((left, top), (right, bottom)), outline=color, width=3)
        bbox = draw.textbbox((0, 0), label)
        text_height = bbox[3] - bbox[1]
        text_width = bbox[2] - bbox[0]
        box_top = max(0, bottom - text_height - 10)
        box_right = max(right, left + text_width + 12)
        draw.rectangle(((left, box_top), (box_right, bottom)), fill=color, outline=color)
        draw.text((left + 6, box_top + 4), label, fill=(255, 255, 255, 255))
    del draw
    return pil_image


# ---------------------------------------------------------------------------
# Authentication & Officer Account Views
# ---------------------------------------------------------------------------

def index(request):
    if 'id' in request.session:
        return redirect(success)
    return render(request, 'session/login.html')


def login(request):
    if request.method != 'POST':
        return redirect(index)
    from .models import User
    email = request.POST.get('login_email', '').strip()
    password = request.POST.get('login_password', '')

    user = User.objects.filter(email=email).first()
    if not user:
        messages.error(request, 'Invalid Officer ID or passcode.')
        return redirect('/')

    is_valid, needs_upgrade = _verify_password(password, user.password)
    if not is_valid:
        messages.error(request, 'Invalid Officer ID or passcode.')
        return redirect('/')

    if needs_upgrade:
        user.password = _hash_password(password)
        user.save(update_fields=['password', 'updated_at'])

    request.session['id'] = user.id
    request.session['name'] = user.first_name
    request.session['surname'] = user.last_name
    messages.info(request, f'Welcome to Biometric Command Console, {user.first_name} {user.last_name}')
    return redirect(success)


def logOut(request):
    logout(request)
    messages.info(request, "Successfully logged out")
    return redirect(index)


def addUser(request):
    if not _require_login(request):
        return redirect(index)
    return render(request, 'home/add_user.html')


def saveUser(request):
    if not _require_login(request):
        return redirect(index)
    if request.method != 'POST':
        return redirect(addUser)

    from .models import User
    first_name = request.POST.get('first_name', '').strip()
    last_name = request.POST.get('last_name', '').strip()
    email = request.POST.get('email', '').strip()
    password = request.POST.get('password', '')

    if User.objects.filter(email=email).exists():
        messages.error(request, 'An officer with this Service ID / Email already exists.')
        return redirect(addUser)

    if len(first_name) < 2 or len(last_name) < 2:
        messages.error(request, 'First name and surname must each be at least 2 characters.')
        return redirect(addUser)

    if len(password) < 8:
        messages.error(request, 'Security passcode must be at least 8 characters long.')
        return redirect(addUser)

    User.objects.create(
        first_name=first_name,
        last_name=last_name,
        email=email,
        password=_hash_password(password),
    )
    messages.success(request, f'Officer "{first_name} {last_name}" provisioned with encrypted credentials.')
    return redirect(viewUsers)


def viewUsers(request):
    if not _require_login(request):
        return redirect(index)
    from .models import User
    users = User.objects.order_by('-created_at')
    return render(request, 'home/view_users.html', {
        'users': users,
        'current_user_id': request.session.get('id'),
    })


def deleteUser(request, user_id):
    if not _require_login(request):
        return redirect(index)
    if request.method != 'POST':
        return redirect(viewUsers)

    from .models import User
    target = get_object_or_404(User, pk=user_id)
    if target.id == request.session.get('id') or target.email == 'jnnce@gmail.com':
        messages.error(request, 'Cannot revoke the active session officer or primary admin account.')
        return redirect(viewUsers)

    name = f"{target.first_name} {target.last_name}"
    target.delete()
    messages.success(request, f'Revoked access credentials for {name}.')
    return redirect(viewUsers)


# ---------------------------------------------------------------------------
# Criminal Registry CRUD & Status Control
# ---------------------------------------------------------------------------

def addCitizen(request):
    if not _require_login(request):
        return redirect(index)
    return render(request, 'home/add_citizen.html')


def saveCitizen(request):
    if not _require_login(request):
        return redirect(index)
    if request.method != 'POST':
        return redirect(addCitizen)

    from .models import Criminal
    aadhar_no = request.POST.get('aadhar_no', '').strip()
    if Criminal.objects.filter(aadhar_no=aadhar_no).exists():
        messages.error(request, "Dossier with that UID already exists.")
        return redirect(addCitizen)

    if 'image' not in request.FILES or not request.FILES['image']:
        messages.error(request, "Please upload a suspect photograph.")
        return redirect(addCitizen)

    myfile = request.FILES['image']
    fs = FileSystemStorage()
    filename = fs.save(myfile.name, myfile)
    rel_path = os.path.join(settings.MEDIA_URL.strip('/'), filename)

    Criminal.objects.create(
        name=request.POST.get('name', '').strip(),
        aadhar_no=aadhar_no,
        address=request.POST.get('address', '').strip(),
        picture=rel_path,
        status="Free",
    )
    _invalidate_encodings_cache()
    messages.success(request, "Suspect dossier successfully registered and indexed.")
    return redirect(viewCitizens)


def viewCitizens(request):
    if not _require_login(request):
        return redirect(index)
    from .models import Criminal
    citizens = Criminal.objects.order_by('-created_at')
    return render(request, 'home/view_citizens.html', {"citizens": citizens})


def editCitizen(request, citizen_id):
    if not _require_login(request):
        return redirect(index)
    from .models import Criminal
    citizen = get_object_or_404(Criminal, pk=citizen_id)

    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        aadhar_no = request.POST.get('aadhar_no', '').strip()
        address = request.POST.get('address', '').strip()
        status_val = request.POST.get('status', citizen.status)
        if status_val not in ('Free', 'Wanted', 'Found'):
            status_val = citizen.status

        if Criminal.objects.filter(aadhar_no=aadhar_no).exclude(pk=citizen.pk).exists():
            messages.error(request, "Another dossier already uses that Aadhar UID.")
            return render(request, 'home/edit_citizen.html', {'citizen': citizen})

        citizen.name = name
        citizen.aadhar_no = aadhar_no
        citizen.address = address
        citizen.status = status_val

        if 'image' in request.FILES and request.FILES['image']:
            myfile = request.FILES['image']
            fs = FileSystemStorage()
            filename = fs.save(myfile.name, myfile)
            citizen.picture = os.path.join(settings.MEDIA_URL.strip('/'), filename)

        citizen.save()
        _invalidate_encodings_cache()
        messages.success(request, f"Updated biometric dossier for {citizen.name}.")
        return redirect(viewCitizens)

    return render(request, 'home/edit_citizen.html', {'citizen': citizen})


def deleteCitizen(request, citizen_id):
    if not _require_login(request):
        return redirect(index)
    if request.method != 'POST':
        return redirect(viewCitizens)

    from .models import Criminal
    citizen = get_object_or_404(Criminal, pk=citizen_id)
    name = citizen.name
    pic_path = _abs_media_path(citizen.picture)
    citizen.delete()

    if pic_path and os.path.isfile(pic_path) and not Criminal.objects.filter(picture=citizen.picture).exists():
        try:
            os.remove(pic_path)
        except Exception:
            pass

    _invalidate_encodings_cache()
    messages.success(request, f"Removed dossier for {name} from biometric registry.")
    return redirect(viewCitizens)


def wantedCitizen(request, citizen_id):
    if not _require_login(request):
        return redirect(index)
    from .models import Criminal
    updated = Criminal.objects.filter(pk=citizen_id).update(status='Wanted')
    _invalidate_encodings_cache()
    if updated:
        messages.info(request, "Suspect status updated to WANTED.")
    else:
        messages.error(request, "Failed to change the status of the citizen")
    return redirect(viewCitizens)


def freeCitizen(request, citizen_id):
    if not _require_login(request):
        return redirect(index)
    from .models import Criminal
    updated = Criminal.objects.filter(pk=citizen_id).update(status='Free')
    _invalidate_encodings_cache()
    if updated:
        messages.info(request, "Suspect status changed to CLEARED / FREE.")
    else:
        messages.error(request, "Failed to change the status of the citizen")
    return redirect(viewCitizens)


def spottedCriminals(request):
    if not _require_login(request):
        return redirect(index)
    import json
    from .models import CriminalLastSpotted

    selected_status = request.GET.get('status', 'Wanted').strip()
    if selected_status not in ('Wanted', 'Found', 'All'):
        selected_status = 'Wanted'
    db_status = '' if selected_status == 'All' else selected_status

    qs = CriminalLastSpotted.objects.order_by('-created_at')
    if db_status:
        qs = qs.filter(status=db_status)
    total_active_alerts = qs.count()
    thiefs = list(qs[:250])
    for t in thiefs:
        t.map_url = _build_map_url(t.latitude, t.longitude)
        t.parsed_lat, t.parsed_lon = _parse_lat_lon(t.latitude, t.longitude)

    tracks = _build_movement_tracks(status_filter=db_status)
    return render(request, 'home/spotted_thiefs.html', {
        'thiefs': thiefs,
        'total_active_alerts': total_active_alerts,
        'selected_status': selected_status,
        'tracks': tracks,
        'tracks_json': json.dumps(tracks),
    })


def detectionsMapApi(request):
    """Return JSON movement tracks and waypoints for live map updates."""
    if not _require_login(request):
        return JsonResponse({'error': 'Unauthorized'}, status=401)
    status_filter = request.GET.get('status', 'Wanted').strip()
    if status_filter == 'All':
        status_filter = ''
    tracks = _build_movement_tracks(status_filter=status_filter)
    return JsonResponse({'success': True, 'tracks': tracks})


def foundThief(request, thief_id):
    if not _require_login(request):
        return redirect(index)
    from .models import CriminalLastSpotted, Criminal
    thief = get_object_or_404(CriminalLastSpotted, pk=thief_id)
    spotted_updated = CriminalLastSpotted.objects.filter(
        aadhar_no=thief.aadhar_no
    ).update(status='Found')
    criminal_updated = Criminal.objects.filter(
        aadhar_no=thief.aadhar_no
    ).update(status='Found')
    _invalidate_encodings_cache()
    if spotted_updated or criminal_updated:
        messages.success(request, f"Suspect {thief.name} marked as Apprehended.")
    else:
        messages.error(request, "Failed to update suspect apprehension status")
    return redirect(spottedCriminals)


def exportDetections(request):
    if not _require_login(request):
        return redirect(index)
    from .models import CriminalLastSpotted

    status_filter = request.GET.get('status', '').strip()
    qs = CriminalLastSpotted.objects.order_by('-created_at')
    if status_filter:
        qs = qs.filter(status=status_filter)

    response = HttpResponse(content_type='text/csv')
    filename = f"criminal_detections_{timezone.now().strftime('%Y%m%d_%H%M%S')}.csv"
    response['Content-Disposition'] = f'attachment; filename="{filename}"'

    writer = csv.writer(response)
    writer.writerow([
        'Detection ID', 'Suspect Name', 'Aadhar UID', 'Jurisdiction / Address',
        'Status', 'Latitude', 'Longitude', 'Detected At (UTC)', 'Evidence Picture'
    ])
    for row in qs.iterator():
        writer.writerow([
            row.pk,
            row.name,
            row.aadhar_no,
            row.address,
            row.status,
            row.latitude,
            row.longitude,
            row.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            row.picture,
        ])
    return response


# ---------------------------------------------------------------------------
# Admin Maintenance & Dashboard
# ---------------------------------------------------------------------------

def clearDatabase(request):
    if not _require_login(request):
        return redirect(index)
    from .models import Criminal, CriminalLastSpotted

    if not _is_admin_user(request):
        messages.error(request, 'Only admin can clear the database.')
        return redirect('/success')

    if request.method == 'POST':
        deleted_files = 0
        for c in Criminal.objects.all():
            try:
                p = _abs_media_path(c.picture)
                if os.path.isfile(p):
                    os.remove(p)
                    deleted_files += 1
            except Exception:
                pass
        Criminal.objects.all().delete()
        CriminalLastSpotted.objects.all().delete()
        _invalidate_encodings_cache()

        for subdir in ('results', 'evidence'):
            target_dir = os.path.join(settings.MEDIA_ROOT, subdir)
            if os.path.isdir(target_dir):
                for name in os.listdir(target_dir):
                    try:
                        os.remove(os.path.join(target_dir, name))
                    except Exception:
                        pass

        request.session.pop('last_scan_result', None)
        request.session.pop('last_video_result', None)
        messages.success(request, f"Database cleared. Removed {deleted_files} files and all records.")
        return redirect('/success')

    messages.info(request, 'Submit the Clear Database form to confirm.')
    return redirect('/success')


def success(request):
    if not _require_login(request):
        return redirect(index)
    from .models import User, Criminal, CriminalLastSpotted
    try:
        user = User.objects.get(id=request.session['id'])
    except Exception:
        messages.error(request, 'Session invalid or user not found. Please log in again.')
        return redirect(index)

    total_criminals = Criminal.objects.count()
    wanted_criminals = Criminal.objects.filter(status='Wanted').count()
    cleared_criminals = total_criminals - wanted_criminals
    active_detections = CriminalLastSpotted.objects.filter(status='Wanted').count()
    total_officers = User.objects.count()

    last_scan_result = request.session.pop('last_scan_result', None)
    last_video_result = request.session.pop('last_video_result', None)

    return render(request, 'home/welcome.html', {
        "user": user,
        "total_criminals": total_criminals,
        "wanted_criminals": wanted_criminals,
        "cleared_criminals": cleared_criminals,
        "active_detections": active_detections,
        "total_officers": total_officers,
        "last_scan_result": last_scan_result,
        "last_video_result": last_video_result,
    })


# ---------------------------------------------------------------------------
# Forensic Photo & Video Analysis
# ---------------------------------------------------------------------------

def detectImage(request):
    if not _require_login(request):
        return redirect(index)
    if request.method != 'POST' or 'image' not in request.FILES:
        return redirect('/success')

    import face_recognition

    myfile = request.FILES['image']
    fs = FileSystemStorage()
    filename = fs.save(myfile.name, myfile)
    img_path = fs.path(filename)

    unknown_image = _load_rgb_image(img_path)
    if os.path.isfile(img_path):
        try:
            os.remove(img_path)
        except Exception:
            pass
    if unknown_image is None:
        messages.error(request, "Could not load uploaded image. Please upload a valid JPG, PNG, or HEIC.")
        return redirect('/success')

    try:
        tolerance = float(request.POST.get('tolerance', 0.55))
        tolerance = max(0.35, min(0.70, tolerance))
    except (TypeError, ValueError):
        tolerance = 0.55

    known = _get_known_face_encodings()
    face_locations = face_recognition.face_locations(unknown_image)
    face_encodings = face_recognition.face_encodings(unknown_image, face_locations)

    face_results = [_match_face_encoding(enc, known, tolerance=tolerance) for enc in face_encodings]

    pil_image = _annotate_pil_image(Image.fromarray(unknown_image), face_locations, face_results)

    results_dir = os.path.join(settings.MEDIA_ROOT, 'results')
    os.makedirs(results_dir, exist_ok=True)
    base_name = os.path.splitext(os.path.basename(img_path))[0]
    out_name = f"{base_name}_{int(time.time())}_annotated.jpg"
    out_path = os.path.join(results_dir, out_name)

    latitude = str(request.POST.get('latitude') or '12.9716° N').strip()[:64]
    longitude = str(request.POST.get('longitude') or '77.5946° E').strip()[:64]

    try:
        pil_image.save(out_path, format='JPEG')
        annotated_url = f"/media/results/{out_name}"
        for m in face_results:
            if m.get('matched') and m.get('is_wanted'):
                _log_wanted_sighting(
                    m,
                    latitude=latitude,
                    longitude=longitude,
                    picture_override=f"media/results/{out_name}",
                )
        request.session['last_scan_result'] = {
            'image_url': annotated_url,
            'total_faces': len(face_results),
            'matched_count': sum(1 for r in face_results if r['matched']),
            'matches': face_results,
            'tolerance': tolerance,
        }
        messages.success(
            request,
            f"Biometric scan complete: {len(face_results)} face(s) detected, "
            f"{sum(1 for r in face_results if r['matched'])} matched in registry."
        )
    except Exception as e:
        messages.error(request, f"Processed, but failed to save result: {e}")

    return redirect('/success')


def detectVideo(request):
    if not _require_login(request):
        return redirect(index)
    if request.method != 'POST' or 'video' not in request.FILES:
        return redirect('/success')

    import cv2
    import numpy as np
    import face_recognition

    myfile = request.FILES['video']
    fs = FileSystemStorage()
    filename = fs.save(myfile.name, myfile)
    video_path = fs.path(filename)

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        messages.error(request, "Could not open uploaded video file. Please upload a valid MP4/MOV/AVI clip.")
        return redirect('/success')

    try:
        tolerance = float(request.POST.get('tolerance', 0.55))
        tolerance = max(0.35, min(0.70, tolerance))
    except (TypeError, ValueError):
        tolerance = 0.55

    latitude = str(request.POST.get('latitude') or '12.9716° N').strip()[:64]
    longitude = str(request.POST.get('longitude') or '77.5946° E').strip()[:64]

    known = _get_known_face_encodings()
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    if fps <= 0:
        fps = 25.0
    frame_step = max(1, int(round(fps)))  # Sample 1 frame per second
    max_sampled_frames = 60

    results_dir = os.path.join(settings.MEDIA_ROOT, 'results')
    os.makedirs(results_dir, exist_ok=True)

    sightings = []
    seen_aadhars = {}
    frames_scanned = 0
    frame_idx = 0

    try:
        while frames_scanned < max_sampled_frames:
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ret, frame_bgr = cap.read()
            if not ret or frame_bgr is None:
                break

            frames_scanned += 1
            timestamp_sec = int(frame_idx / fps)
            ts_label = f"{timestamp_sec // 60:02d}:{timestamp_sec % 60:02d}"

            # Downscale large frames for fast inference
            h, w = frame_bgr.shape[:2]
            if max(h, w) > 720:
                scale = 720.0 / max(h, w)
                frame_bgr = cv2.resize(frame_bgr, (int(w * scale), int(h * scale)))

            frame_rgb = np.ascontiguousarray(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB), dtype=np.uint8)
            face_locations = face_recognition.face_locations(frame_rgb, model="hog")
            if face_locations:
                face_encodings = face_recognition.face_encodings(frame_rgb, face_locations)
                frame_results = [_match_face_encoding(enc, known, tolerance=tolerance) for enc in face_encodings]

                matched_in_frame = [r for r in frame_results if r['matched']]
                for m in matched_in_frame:
                    aadhar = m['aadhar_no']
                    if aadhar not in seen_aadhars or m['confidence'] > seen_aadhars[aadhar]['confidence']:
                        pil_img = _annotate_pil_image(Image.fromarray(frame_rgb), face_locations, frame_results)
                        snap_name = f"video_{int(time.time())}_f{frame_idx}.jpg"
                        pil_img.save(os.path.join(results_dir, snap_name), format='JPEG')
                        entry = {
                            'name': m['name'],
                            'aadhar_no': aadhar,
                            'status': m['status'],
                            'is_wanted': m['is_wanted'],
                            'confidence': m['confidence'],
                            'timestamp': ts_label,
                            'snapshot_url': f"/media/results/{snap_name}",
                        }
                        seen_aadhars[aadhar] = entry
                        if m['is_wanted']:
                            _log_wanted_sighting(
                                m,
                                latitude=latitude,
                                longitude=longitude,
                                picture_override=f"media/results/{snap_name}",
                            )

            frame_idx += frame_step
    finally:
        cap.release()
        if os.path.isfile(video_path):
            try:
                os.remove(video_path)
            except Exception:
                pass

    sightings = sorted(seen_aadhars.values(), key=lambda x: x['confidence'], reverse=True)
    request.session['last_video_result'] = {
        'filename': os.path.basename(video_path),
        'frames_scanned': frames_scanned,
        'sightings': sightings,
        'tolerance': tolerance,
    }
    messages.success(
        request,
        f"CCTV video scan complete ({frames_scanned} sampled frames): {len(sightings)} unique suspect(s) matched."
    )
    return redirect('/success')


# ---------------------------------------------------------------------------
# Native OpenCV & In-Browser Live Optical Surveillance
# ---------------------------------------------------------------------------

WEBCAM_PROC = None


def detectWithWebcam(request):
    if not _require_login(request):
        return redirect(index)

    import subprocess
    import sys
    global WEBCAM_PROC

    if WEBCAM_PROC is not None and WEBCAM_PROC.poll() is None:
        messages.info(request, "Webcam surveillance window is already running! Press 'q' inside the window to close it.")
        return redirect('/live_surveillance')

    script_path = os.path.join(settings.BASE_DIR, 'run_webcam.py')
    try:
        env = os.environ.copy()
        env['OPENCV_AVFOUNDATION_SKIP_AUTH'] = '1'
        WEBCAM_PROC = subprocess.Popen([sys.executable, script_path], env=env)
        messages.success(request, "Native surveillance window launched! Switch to the camera window or press 'q' to stop.")
    except Exception as e:
        messages.error(request, f"Failed to launch camera window: {e}")

    return redirect('/live_surveillance')


def liveSurveillance(request):
    if not _require_login(request):
        return redirect(index)
    from .models import Criminal, CriminalLastSpotted
    wanted_count = Criminal.objects.filter(status="Wanted").count()
    total_count = Criminal.objects.count()
    recent_spotted = CriminalLastSpotted.objects.order_by('-created_at')[:8]
    return render(request, 'home/live_surveillance.html', {
        'wanted_count': wanted_count,
        'total_count': total_count,
        'recent_spotted': recent_spotted,
    })


@csrf_exempt
def scanWebcamFrame(request):
    if not _require_login(request):
        return JsonResponse({'error': 'Unauthorized'}, status=401)
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid method'}, status=405)

    import base64
    import io
    import json
    import numpy as np
    import face_recognition

    try:
        data = json.loads(request.body.decode('utf-8'))
        image_data = data.get('image', '')
        if ',' in image_data:
            image_data = image_data.split(',')[1]

        try:
            tolerance = float(data.get('tolerance', 0.55))
            tolerance = max(0.35, min(0.70, tolerance))
        except (TypeError, ValueError):
            tolerance = 0.55

        latitude = str(data.get('latitude') or '12.9716° N').strip()[:64]
        longitude = str(data.get('longitude') or '77.5946° E').strip()[:64]
        auto_snapshot = bool(data.get('auto_snapshot', True))

        image_bytes = base64.b64decode(image_data)
        pil_image = Image.open(io.BytesIO(image_bytes)).convert('RGB')

        max_dim = 640
        if pil_image.width > max_dim or pil_image.height > max_dim:
            pil_image.thumbnail((max_dim, max_dim))

        frame_rgb = np.ascontiguousarray(np.array(pil_image, dtype=np.uint8))

        face_locations = face_recognition.face_locations(frame_rgb, model="hog")
        if not face_locations:
            return JsonResponse({'success': True, 'detections': []})

        face_encodings = face_recognition.face_encodings(frame_rgb, face_locations)
        known = _get_known_face_encodings()

        detections = []
        frame_results = []
        for (top, right, bottom, left), face_encoding in zip(face_locations, face_encodings):
            res = _match_face_encoding(face_encoding, known, tolerance=tolerance)
            frame_results.append(res)
            detections.append({
                'box': {'top': top, 'right': right, 'bottom': bottom, 'left': left},
                'matched': res['matched'],
                'name': res.get('name', 'Unknown'),
                'status': res.get('status', 'Unregistered'),
                'aadhar_no': res.get('aadhar_no', ''),
                'address': res.get('address', ''),
                'picture': res.get('picture', ''),
                'is_wanted': res.get('is_wanted', False),
                'confidence': res.get('confidence', 0),
                'snapshot_url': '',
            })

        # Save evidence snapshot & log wanted matches (throttled per 15s)
        wanted_indices = [i for i, r in enumerate(frame_results) if r['matched'] and r['is_wanted']]
        if wanted_indices:
            evidence_rel = None

            def _build_evidence_snapshot():
                nonlocal evidence_rel
                if evidence_rel is not None or not auto_snapshot:
                    return evidence_rel
                try:
                    evidence_dir = os.path.join(settings.MEDIA_ROOT, 'evidence')
                    os.makedirs(evidence_dir, exist_ok=True)
                    snap_name = f"intercept_{int(time.time() * 1000)}.jpg"
                    annotated = _annotate_pil_image(pil_image.copy(), face_locations, frame_results)
                    annotated.save(os.path.join(evidence_dir, snap_name), format='JPEG')
                    evidence_rel = f"media/evidence/{snap_name}"
                except Exception:
                    evidence_rel = None
                return evidence_rel

            for idx in wanted_indices:
                logged, saved_pic = _log_wanted_sighting(
                    frame_results[idx],
                    latitude=latitude,
                    longitude=longitude,
                    picture_override=evidence_rel,
                    snapshot_builder=_build_evidence_snapshot,
                )
                if logged and saved_pic:
                    detections[idx]['snapshot_url'] = f"/{saved_pic}"

        return JsonResponse({
            'success': True,
            'detections': detections,
            'frame_width': pil_image.width,
            'frame_height': pil_image.height,
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)
