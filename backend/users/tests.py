from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from users.models import Patient, Prediction, MedicalReport
from io import BytesIO
from PIL import Image

User = get_user_model()


class AuthenticationTestCase(TestCase):
    """Test that protected endpoints require authentication."""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="testuser",
            password="testpass123"
        )
        self.patient = Patient.objects.create(
            name="Test Patient",
            age=30,
            gender="Male"
        )

    def get_jwt_token(self):
        """Get JWT access token for the test user."""
        response = self.client.post(
            "/api/token/",
            {"username": "testuser", "password": "testpass123"},
            format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.data["access"]

    def test_anonymous_predict_disease_rejected(self):
        """Anonymous requests to predict_disease should return 401."""
        response = self.client.post(
            "/api/predict/",
            {"symptoms": ["fever", "cough"]},
            format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_authenticated_predict_disease_works(self):
        """Authenticated requests to predict_disease should work."""
        token = self.get_jwt_token()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        response = self.client.post(
            "/api/predict/",
            {"symptoms": ["fever", "cough"]},
            format="json"
        )
        # Should not be 401 (could be 200 or 400 based on symptoms)
        self.assertNotEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_anonymous_dashboard_stats_rejected(self):
        """Anonymous requests to dashboard_stats should return 401."""
        response = self.client.get("/api/dashboard/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_authenticated_dashboard_stats_works(self):
        """Authenticated requests to dashboard_stats should work."""
        token = self.get_jwt_token()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        response = self.client.get("/api/dashboard/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("patients", response.data)

    def test_anonymous_transcribe_audio_rejected(self):
        """Anonymous requests to transcribe_audio should return 401."""
        response = self.client.post("/api/transcribe/", {})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_anonymous_prediction_trend_rejected(self):
        """Anonymous requests to prediction_trend should return 401."""
        response = self.client.get("/api/prediction-trend/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_authenticated_prediction_trend_works(self):
        """Authenticated requests to prediction_trend should work."""
        token = self.get_jwt_token()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        response = self.client.get("/api/prediction-trend/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_anonymous_analyze_report_rejected(self):
        """Anonymous requests to analyze_report should return 401."""
        # Create a simple test image
        img = Image.new('RGB', (100, 100), color='red')
        img_bytes = BytesIO()
        img.save(img_bytes, format='PNG')
        img_bytes.seek(0)

        response = self.client.post(
            "/api/analyze-report/",
            {
                "report": img_bytes,
                "patient_id": self.patient.id,
                "language": "en"
            },
            format="multipart"
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_authenticated_analyze_report_validation_works(self):
        """Authenticated requests to analyze_report should pass validation (not 401)."""
        token = self.get_jwt_token()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        # Create a simple test image
        img = Image.new('RGB', (100, 100), color='red')
        img_bytes = BytesIO()
        img.save(img_bytes, format='PNG')
        img_bytes.seek(0)

        response = self.client.post(
            "/api/analyze-report/",
            {
                "report": img_bytes,
                "patient_id": self.patient.id,
                "language": "en"
            },
            format="multipart"
        )
        # Should not be 401 - could be 200, 400, or 500 based on OCR
        self.assertNotEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_analyze_report_validation_unchanged(self):
        """Report analysis validation behavior should remain unchanged."""
        token = self.get_jwt_token()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        # Test missing report
        response = self.client.post(
            "/api/analyze-report/",
            {
                "patient_id": self.patient.id,
                "language": "en"
            },
            format="multipart"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)

        # Test missing patient_id
        img = Image.new('RGB', (100, 100), color='red')
        img_bytes = BytesIO()
        img.save(img_bytes, format='PNG')
        img_bytes.seek(0)

        response = self.client.post(
            "/api/analyze-report/",
            {
                "report": img_bytes,
                "language": "en"
            },
            format="multipart"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)

        # Test invalid patient_id
        response = self.client.post(
            "/api/analyze-report/",
            {
                "report": img_bytes,
                "patient_id": 99999,
                "language": "en"
            },
            format="multipart"
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

        # Test invalid file type
        txt_bytes = BytesIO(b"This is not an image")
        response = self.client.post(
            "/api/analyze-report/",
            {
                "report": txt_bytes,
                "patient_id": self.patient.id,
                "language": "en"
            },
            format="multipart"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_anonymous_medical_reports_rejected(self):
        """Anonymous requests to medical_reports should return 401."""
        response = self.client.get("/api/medical-reports/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_authenticated_medical_reports_works(self):
        """Authenticated requests to medical_reports should work."""
        token = self.get_jwt_token()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        response = self.client.get("/api/medical-reports/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsInstance(response.data, list)

    def test_anonymous_text_to_speech_rejected(self):
        """Anonymous requests to text_to_speech should return 401."""
        response = self.client.post(
            "/api/tts/",
            {"text": "Hello", "language": "en"},
            format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_authenticated_text_to_speech_works(self):
        """Authenticated requests to text_to_speech should not return 401."""
        token = self.get_jwt_token()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        response = self.client.post(
            "/api/tts/",
            {"text": "Hello", "language": "en"},
            format="json"
        )
        # Could be 200, 500 (if TTS env not available), but not 401
        self.assertNotEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_viewsets_still_require_auth(self):
        """PatientViewSet and PredictionViewSet should still require auth."""
        response = self.client.get("/api/patients/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        response = self.client.get("/api/predictions/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        token = self.get_jwt_token()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        response = self.client.get("/api/patients/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        response = self.client.get("/api/predictions/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)