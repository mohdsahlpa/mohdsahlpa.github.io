from django.test import Client, TestCase

from .models import Note


class NotesTests(TestCase):
    def test_save_and_escape(self):
        response = self.client.post("/", {"text": " <hello> "}, follow=True)
        self.assertEqual(Note.objects.get().text, "<hello>")
        self.assertContains(response, "&lt;hello&gt;")

    def test_invalid_notes(self):
        for text in ("  ", "a" * 121):
            self.assertEqual(self.client.post("/", {"text": text}).status_code, 400)
        self.assertFalse(Note.objects.exists())

    def test_https_form(self):
        browser = Client(enforce_csrf_checks=True, HTTP_HOST="localhost:8443",
                         HTTP_X_FORWARDED_PROTO="https")
        self.assertContains(browser.get("/"), "<strong>https</strong>")
        self.assertEqual(browser.post("/", {"text": "no token"}).status_code, 403)
        response = browser.post("/", {
            "text": "hello", "csrfmiddlewaretoken": browser.cookies["csrftoken"].value,
        }, HTTP_ORIGIN="https://localhost:8443")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Note.objects.filter(text="hello").exists())
