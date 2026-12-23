import io
import json
import os
import shutil
import tempfile
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, Client, override_settings
from .models import User, Criminal, CriminalLastSpotted
from .views import _build_map_url


class FeatureIntegrationTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._temp_media = tempfile.mkdtemp()
        cls._override = override_settings(MEDIA_ROOT=cls._temp_media)
        cls._override.enable()

    @classmethod
    def tearDownClass(cls):
        cls._override.disable()
        shutil.rmtree(cls._temp_media, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.client = Client()
        # Legacy plaintext user to verify seamless bcrypt auto-upgrade
        self.admin = User.objects.create(
            first_name='JNNCE',
            last_name='Admin',
            email='jnnce@gmail.com',
            password='admin123',
        )

    def _login_admin(self):
        return self.client.post('/login', {
            'login_email': 'jnnce@gmail.com',
            'login_password': 'admin123',
        })

    def _make_image_file(self, name='test.jpg'):
        buf = io.BytesIO()
        Image.new('RGB', (120, 120), color=(40, 80, 120)).save(buf, format='JPEG')
        buf.seek(0)
        return SimpleUploadedFile(name, buf.read(), content_type='image/jpeg')

    def test_login_upgrades_plaintext_password_to_bcrypt(self):
        resp = self._login_admin()
        self.assertRedirects(resp, '/success')
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.password.startswith('$2'))

        # Verify subsequent login succeeds with bcrypt hash
        self.client.get('/logout')
        resp2 = self._login_admin()
        self.assertRedirects(resp2, '/success')

    def test_officer_provisioning_and_revocation(self):
        self._login_admin()
        resp = self.client.post('/save_user', {
            'first_name': 'Suresh',
            'last_name': 'Gowda',
            'email': 'suresh@vcsb.example',
            'password': 'securepassword123',
        })
        self.assertRedirects(resp, '/view_users')
        officer = User.objects.get(email='suresh@vcsb.example')
        self.assertTrue(officer.password.startswith('$2'))

        list_resp = self.client.get('/view_users')
        self.assertEqual(list_resp.status_code, 200)
        self.assertContains(list_resp, 'suresh@vcsb.example')

        del_resp = self.client.post(f'/delete_user/{officer.pk}/')
        self.assertRedirects(del_resp, '/view_users')
        self.assertFalse(User.objects.filter(pk=officer.pk).exists())

    def test_criminal_crud_and_found_thief_fix(self):
        self._login_admin()
        img = self._make_image_file('suspect.jpg')
        resp = self.client.post('/save_citizen', {
            'name': 'Test Suspect',
            'aadhar_no': '123456789012',
            'address': 'Sector 14, Vanguard Metro',
            'image': img,
        })
        self.assertRedirects(resp, '/view_citizens')
        criminal = Criminal.objects.get(aadhar_no='123456789012')

        # Edit dossier
        edit_page = self.client.get(f'/edit_citizen/{criminal.pk}/')
        self.assertEqual(edit_page.status_code, 200)

        edit_resp = self.client.post(f'/edit_citizen/{criminal.pk}/', {
            'name': 'Updated Suspect',
            'aadhar_no': '123456789012',
            'address': 'Sector 22, Vanguard Metro',
            'status': 'Wanted',
        })
        self.assertRedirects(edit_resp, '/view_citizens')
        criminal.refresh_from_db()
        self.assertEqual(criminal.name, 'Updated Suspect')
        self.assertEqual(criminal.status, 'Wanted')

        # Create spotted alert and mark apprehended via found_thief (regression test for Person -> Criminal)
        spotted = CriminalLastSpotted.objects.create(
            name=criminal.name,
            aadhar_no=criminal.aadhar_no,
            address=criminal.address,
            picture=criminal.picture,
            status='Wanted',
            latitude='12.9716',
            longitude='77.5946',
        )
        found_resp = self.client.get(f'/found_thief/{spotted.pk}/')
        self.assertRedirects(found_resp, '/spotted_criminals')
        spotted.refresh_from_db()
        criminal.refresh_from_db()
        self.assertEqual(spotted.status, 'Found')
        self.assertEqual(criminal.status, 'Found')

        # Export CSV
        csv_resp = self.client.get('/export_detections')
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn('text/csv', csv_resp['Content-Type'])
        self.assertIn('Updated Suspect', csv_resp.content.decode('utf-8'))

        # Delete dossier
        del_resp = self.client.post(f'/delete_citizen/{criminal.pk}/')
        self.assertRedirects(del_resp, '/view_citizens')
        self.assertFalse(Criminal.objects.filter(pk=criminal.pk).exists())

    def test_dashboard_stats_and_map_url_helper(self):
        self._login_admin()
        Criminal.objects.create(
            name='Alpha', aadhar_no='111122223333', address='HQ', picture='', status='Wanted'
        )
        resp = self.client.get('/success')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['total_criminals'], 1)
        self.assertEqual(resp.context['wanted_criminals'], 1)

        self.assertEqual(
            _build_map_url('12.9716° N', '77.5946° E'),
            'https://www.google.com/maps?q=12.9716,77.5946',
        )

    def test_detect_image_and_video_endpoints(self):
        self._login_admin()
        img = self._make_image_file('scan.jpg')
        img_resp = self.client.post('/detectImage', {'image': img, 'tolerance': '0.55'}, follow=True)
        self.assertRedirects(img_resp, '/success')
        self.assertContains(img_resp, 'Biometric Photo Match Result')

        # Generate a tiny 1-second synthetic MP4 video and scan it
        import cv2
        import numpy as np
        tmp = tempfile.NamedTemporaryFile(suffix='.mp4', delete=False)
        tmp.close()
        try:
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            writer = cv2.VideoWriter(tmp.name, fourcc, 10.0, (160, 120))
            for _ in range(10):
                writer.write(np.zeros((120, 160, 3), dtype=np.uint8))
            writer.release()
            with open(tmp.name, 'rb') as f:
                vid_upload = SimpleUploadedFile('clip.mp4', f.read(), content_type='video/mp4')
            vid_resp = self.client.post('/detectVideo', {'video': vid_upload, 'tolerance': '0.55'}, follow=True)
            self.assertRedirects(vid_resp, '/success')
            self.assertContains(vid_resp, 'CCTV Video Analysis Report')
        finally:
            if os.path.exists(tmp.name):
                os.remove(tmp.name)

    def test_live_surveillance_and_scan_frame_auth_and_payload(self):
        self._login_admin()
        page = self.client.get('/live_surveillance')
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'toleranceSlider')
        self.assertContains(page, 'autoSnapshotCheck')

        buf = io.BytesIO()
        Image.new('RGB', (160, 120), color=(20, 20, 20)).save(buf, format='JPEG')
        import base64
        b64 = 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode('utf-8')
        api_resp = self.client.post(
            '/api/scan_frame',
            data=json.dumps({
                'image': b64,
                'latitude': '12.97160',
                'longitude': '77.59460',
                'tolerance': 0.55,
                'auto_snapshot': True,
            }),
            content_type='application/json',
        )
        self.assertEqual(api_resp.status_code, 200)
        self.assertEqual(api_resp.json().get('success'), True)

    def test_movement_tracks_and_embedded_map(self):
        self._login_admin()
        # Create 3 sightings: two at location A (collapsed into 1 dot with count=2) and one at location B
        CriminalLastSpotted.objects.create(
            name='Tracker Suspect', aadhar_no='999888777666', address='Spot A',
            picture='', status='Wanted', latitude='12.9716° N', longitude='77.5946° E'
        )
        CriminalLastSpotted.objects.create(
            name='Tracker Suspect', aadhar_no='999888777666', address='Spot A',
            picture='', status='Wanted', latitude='12.9716° N', longitude='77.5946° E'
        )
        CriminalLastSpotted.objects.create(
            name='Tracker Suspect', aadhar_no='999888777666', address='Spot B',
            picture='', status='Wanted', latitude='14.61082', longitude='75.63565'
        )

        page = self.client.get('/spotted_criminals')
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'detectionsMap')
        self.assertContains(page, 'Locate on Map')
        self.assertContains(page, 'Google Maps')

        api_resp = self.client.get('/api/detections_map?status=Wanted')
        self.assertEqual(api_resp.status_code, 200)
        payload = api_resp.json()
        self.assertTrue(payload['success'])
        self.assertEqual(len(payload['tracks']), 1)
        waypoints = payload['tracks'][0]['waypoints']
        self.assertEqual(len(waypoints), 2)
        self.assertEqual(waypoints[0]['count'], 2)
        self.assertFalse(waypoints[0]['is_latest'])
        self.assertTrue(waypoints[1]['is_latest'])
        self.assertAlmostEqual(waypoints[1]['lat'], 14.61082, places=4)

        all_page = self.client.get('/spotted_criminals?status=All')
        self.assertEqual(all_page.status_code, 200)
        all_api = self.client.get('/api/detections_map?status=All')
        self.assertEqual(all_api.status_code, 200)
        self.assertEqual(len(all_api.json()['tracks']), 1)
