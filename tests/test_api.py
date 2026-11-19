import importlib.util
import unittest

AVAILABLE = all(importlib.util.find_spec(name) is not None for name in ['fastapi', 'httpx'])

@unittest.skipUnless(AVAILABLE, 'Install requirements.txt to test the optional API')
class ApiTests(unittest.TestCase):
    def setUp(self):
        from fastapi.testclient import TestClient
        from api import app
        self.client = TestClient(app)

    def test_health_and_answer(self):
        self.assertEqual(self.client.get('/health').status_code, 200)
        result = self.client.post('/ask', json={'question': 'How many annual leave days are available?'})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()['evidence'][0]['source'], 'leave.txt')

    def test_validation(self):
        self.assertEqual(self.client.post('/ask', json={'question': ''}).status_code, 422)
        self.assertEqual(self.client.post('/ask', json={'question': '   '}).status_code, 400)
        self.assertEqual(self.client.post('/ask', json={'question': 'calculate: 1/0'}).status_code, 400)
        self.assertEqual(self.client.post('/ask', json={'question': 'calculate: __import__("os")'}).status_code, 400)

    def test_calculator(self):
        result = self.client.post('/ask', json={'question': 'calculate: (5000 + 800) * 3'})
        self.assertEqual(result.json()['answer'], 17400)
