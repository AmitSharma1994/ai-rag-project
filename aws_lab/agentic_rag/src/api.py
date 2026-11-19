"""IAM-authenticated asynchronous jobs API; caller identity is never taken from JSON."""
import base64
import hashlib
import json
import logging
import os
import re
import time
import boto3
from botocore.exceptions import ClientError

LOG = logging.getLogger(__name__)

def response(code, data):
    return {'statusCode': code, 'headers': {'Content-Type': 'application/json', 'Cache-Control': 'no-store'},
            'body': json.dumps(data, default=str)}

def handle(event, table, sqs):
    owner = event.get('requestContext', {}).get('identity', {}).get('userArn')
    if not owner:
        return response(403, {'error': 'AWS_IAM caller identity required.'})
    method, path = event.get('httpMethod'), event.get('resource')
    if method == 'POST' and path == '/jobs':
        try:
            raw = event.get('body') or ''
            if not isinstance(raw, str) or len(raw) > 16000:
                raise ValueError('Body too large or invalid.')
            if event.get('isBase64Encoded'):
                raw = base64.b64decode(raw, validate=True).decode('utf-8')
            data = json.loads(raw)
            if not isinstance(data, dict) or set(data) != {'question', 'request_id'}:
                raise ValueError('Provide only question and request_id.')
            question, request = data['question'], data['request_id']
            if not isinstance(question, str) or not question.strip() or len(question) > 2000:
                raise ValueError('Question must be nonblank and at most 2000 characters.')
            if not isinstance(request, str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,64}', request):
                raise ValueError('request_id must be 8–64 letters, digits, hyphens or underscores.')
        except (ValueError, UnicodeError) as exc:
            return response(400, {'error': str(exc)})
        job_id = hashlib.sha256((owner + '\n' + request).encode()).hexdigest()[:32]
        now = int(time.time())
        job = {'job_id': job_id, 'owner': owner, 'question': question, 'status': 'QUEUE_PENDING',
               'created_at': now, 'expires_at': now + 7*86400, 'attempts': 0}
        try:
            table.put_item(Item=job, ConditionExpression='attribute_not_exists(job_id)')
        except ClientError as exc:
            if exc.response['Error']['Code'] != 'ConditionalCheckFailedException':
                raise
            job = table.get_item(Key={'job_id': job_id}, ConsistentRead=True)['Item']
            if job['question'] != question or job.get('expires_at', 0) <= now:
                return response(409, {'error': 'Request ID already used with another question or expired; choose a new ID.'})
        if job['status'] == 'QUEUE_PENDING':
            # If send fails, retry same request ID; persisted QUEUE_PENDING allows re-enqueue.
            sqs.send_message(QueueUrl=os.environ['QUEUE_URL'], MessageBody=json.dumps({'job_id': job_id}))
            try:
                table.update_item(Key={'job_id': job_id}, UpdateExpression='SET #s=:queued',
                    ConditionExpression='#s=:pending', ExpressionAttributeNames={'#s': 'status'},
                    ExpressionAttributeValues={':queued': 'QUEUED', ':pending': 'QUEUE_PENDING'})
            except ClientError as exc:
                if exc.response['Error']['Code'] != 'ConditionalCheckFailedException':
                    raise
        return response(202, {'job_id': job_id, 'instruction': 'Poll GET /jobs/{job_id}; re-use request_id only for submission retry.'})
    if method == 'GET' and path == '/jobs/{job_id}':
        job_id = (event.get('pathParameters') or {}).get('job_id', '')
        if not re.fullmatch(r'[a-f0-9]{32}', job_id):
            return response(400, {'error': 'Invalid job ID.'})
        job = table.get_item(Key={'job_id': job_id}, ConsistentRead=True).get('Item', {})
        if job.get('owner') != owner or job.get('expires_at', 0) <= int(time.time()):
            return response(404, {'error': 'Job not found.'})
        return response(200, {'job_id': job_id, 'status': job['status'], 'error_type': job.get('error_type'),
                              'result': json.loads(job['result_json']) if 'result_json' in job else None})
    return response(404, {'error': 'Route not found.'})

def handler(event, context):
    try:
        return handle(event, boto3.resource('dynamodb').Table(os.environ['JOBS_TABLE']), boto3.client('sqs'))
    except Exception as exc:
        LOG.error('request_id=%s error_type=%s', getattr(context, 'aws_request_id', 'unknown'), type(exc).__name__)
        return response(503, {'error': 'Service unavailable. For submission retries use the same request_id.'})
