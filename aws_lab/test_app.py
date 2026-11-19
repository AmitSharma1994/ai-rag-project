import io
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
import app

class Context:
    aws_request_id = 'test-request'
    def get_remaining_time_in_millis(self):
        return 27000

class CloudTests(unittest.TestCase):
    def event(self, question):
        return {'httpMethod':'POST', 'path':'/ask', 'body':json.dumps({'question':question})}

    @patch.dict(os.environ, {'DOCUMENT_BUCKET':'test-bucket', 'MODE':'demo'})
    def test_s3_to_langchain_excerpts(self):
        class S3:
            def get_object(self, Bucket, Key):
                return {'Body':io.BytesIO((ROOT/'data'/Key.split('/')[-1]).read_bytes())}
        with patch.object(app.boto3, 'client', return_value=S3()):
            result = app.handler(self.event('How many annual leave days are available?'), Context())
        self.assertEqual(result['statusCode'],200)
        body=json.loads(result['body'])
        self.assertIn('24',body['answer'])
        self.assertIn('leave.txt:1',body['sources'])

    def test_invalid_request_does_not_call_aws(self):
        with patch.object(app.boto3,'client') as client:
            self.assertEqual(app.handler(self.event(' '),Context())['statusCode'],400)
            self.assertEqual(app.handler(self.event(123),Context())['statusCode'],400)
            self.assertEqual(app.handler({'httpMethod':'GET'},Context())['statusCode'],404)
            client.assert_not_called()

    def test_error_redaction(self):
        with patch.object(app, 'retrieve', side_effect=RuntimeError('sensitive provider detail')):
            result=app.handler(self.event('annual leave'),Context())
        self.assertEqual(result['statusCode'],503)
        self.assertNotIn('sensitive',result['body'])

    def test_no_evidence_skips_model(self):
        with patch.dict(os.environ, {'MODE':'bedrock'}), patch.object(app.boto3,'client') as client:
            self.assertIn('Insufficient',app.generate({'question':'unknown','hits':[]}))
            client.assert_not_called()

    def test_time_budget(self):
        context=Context()
        context.get_remaining_time_in_millis=lambda: 5000
        with patch.object(app,'retrieve',return_value={'question':'q','hits':[]}), patch.object(app,'generate') as generate:
            result=app.handler(self.event('q'),context)
        self.assertEqual(result['statusCode'],503)
        generate.assert_not_called()

    def test_bedrock_response_adapter(self):
        with patch.dict(os.environ, {'MODE':'bedrock','MODEL_ID':'example.test-v1'}), \
             patch.object(app.boto3,'client'), patch('langchain_aws.ChatBedrockConverse') as model:
            model.return_value.invoke.return_value=Mock(content=[{'type':'text','text':'24 days [leave.txt:1]'}])
            result=app.generate({'question':'annual leave','hits':[{'id':'leave.txt:1','text':'24 days'}]})
            self.assertEqual(result,'24 days [leave.txt:1]')
            self.assertEqual(model.call_args.kwargs['max_tokens'],256)
            model.return_value.invoke.assert_called_once()

    @patch.dict(os.environ, {'DOCUMENT_BUCKET':'test-bucket','MODE':'demo'})
    def test_oversized_document_rejected(self):
        with patch.object(app.boto3,'client') as client:
            client.return_value.get_object.return_value={'Body':io.BytesIO(b'a'*(app.MAX_BYTES+1))}
            result=app.handler(self.event('annual leave'),Context())
            self.assertEqual(result['statusCode'],503)

if __name__ == '__main__':
    unittest.main()
