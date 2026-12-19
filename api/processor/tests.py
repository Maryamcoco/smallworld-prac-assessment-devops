from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from processor.models import ProcessingTask

User = get_user_model()


class ProcessingAPITests(APITestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(username="alice", password="StrongPassword123!")
        self.user_b = User.objects.create_user(username="bob", password="StrongPassword123!")
        self.token_a = Token.objects.create(user=self.user_a)
        self.token_b = Token.objects.create(user=self.user_b)

        self.process_url = reverse("api-process")

    def _auth_headers(self, token):
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def test_unauthenticated_request_rejected(self):
        response = self.client.post(
            self.process_url,
            {"email": "test@example.com", "message": "hello"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_invalid_input_rejected(self):
        response = self.client.post(
            self.process_url,
            {"email": "not-an-email", "message": ""},
            format="json",
            **self._auth_headers(self.token_a),
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)
        self.assertIn("message", response.data)

    @patch("processor.views.process_message_task.delay")
    def test_successful_task_submission_and_owner_status(self, mock_delay):
        response = self.client.post(
            self.process_url,
            {"email": "synthetic@example.com", "message": "Verify this payload"},
            format="json",
            **self._auth_headers(self.token_a),
        )
        self.assertEqual(response.status_code, status.HTTP_202_ACCEPTED)
        self.assertIn("task_id", response.data)
        mock_delay.assert_called_once_with(response.data["task_id"])

        status_url = reverse("api-status", kwargs={"task_id": response.data["task_id"]})
        status_response = self.client.get(status_url, **self._auth_headers(self.token_a))
        self.assertEqual(status_response.status_code, status.HTTP_200_OK)
        self.assertEqual(status_response.data["email"], "synthetic@example.com")

    def test_second_user_cannot_access_another_users_task(self):
        task = ProcessingTask.objects.create(
            owner=self.user_a,
            email="private@example.com",
            message="Confidential synthetic message",
        )
        status_url = reverse("api-status", kwargs={"task_id": task.task_id})

        response = self.client.get(status_url, **self._auth_headers(self.token_b))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
