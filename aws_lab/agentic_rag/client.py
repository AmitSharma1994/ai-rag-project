"""Signed asynchronous API client. Prints request_id before sending so retries can reuse it."""
import argparse
import json
import urllib.request
import urllib.error
from urllib.parse import urlparse
import uuid
import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['submit','status'])
    parser.add_argument('--url',required=True,help='API base URL ending /lab')
    parser.add_argument('--region',required=True)
    parser.add_argument('--profile',required=True)
    parser.add_argument('--question')
    parser.add_argument('--job-id')
    parser.add_argument('--request-id')
    args=parser.parse_args()
    parsed=urlparse(args.url)
    if parsed.scheme!='https' or not parsed.hostname or '.execute-api.' not in parsed.hostname or not parsed.hostname.endswith(('.amazonaws.com','.amazonaws.com.cn')):
        parser.error('Supply this stack\'s HTTPS API Gateway base URL.')
    session=boto3.Session(profile_name=args.profile,region_name=args.region)
    credentials=session.get_credentials()
    if credentials is None: parser.error('Log in to your AWS profile first.')
    if args.action=='submit':
        if not args.question: parser.error('--question is required')
        request_id=args.request_id or str(uuid.uuid4())
        print('request_id:',request_id,flush=True)
        data=json.dumps({'question':args.question,'request_id':request_id}).encode()
        url=args.url.rstrip('/')+'/jobs'; method='POST'
    else:
        if not args.job_id: parser.error('--job-id is required')
        data=None; url=args.url.rstrip('/')+'/jobs/'+args.job_id; method='GET'
    signed=AWSRequest(method=method,url=url,data=data,headers={'Content-Type':'application/json'})
    SigV4Auth(credentials.get_frozen_credentials(),'execute-api',args.region).add_auth(signed)
    request=urllib.request.Request(url,data=data,headers=dict(signed.headers),method=method)
    try:
        with urllib.request.urlopen(request,timeout=25) as response: print(response.read().decode())
    except urllib.error.HTTPError as exc:
        print(exc.code,exc.read().decode()); raise SystemExit(1)

if __name__=='__main__': main()
