"""Invoke your deployed API using SigV4 and an AWS profile; no embedded access keys."""
import argparse
import json
from urllib.parse import urlparse
import urllib.request
import urllib.error
import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--url', required=True)
    p.add_argument('--region', required=True)
    p.add_argument('--profile', required=True)
    p.add_argument('--question', default='How many annual leave days are available?')
    args = p.parse_args()
    url = urlparse(args.url)
    if url.scheme != 'https' or not url.hostname or '.execute-api.' not in url.hostname or not url.hostname.endswith(('.amazonaws.com', '.amazonaws.com.cn')):
        p.error('Supply the HTTPS API Gateway URL from this stack output.')
    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    credentials = session.get_credentials()
    if credentials is None:
        p.error('No profile credentials available; log in to AWS first.')
    data = json.dumps({'question': args.question}).encode()
    signed = AWSRequest(method='POST', url=args.url, data=data, headers={'Content-Type': 'application/json'})
    SigV4Auth(credentials.get_frozen_credentials(), 'execute-api', args.region).add_auth(signed)
    request = urllib.request.Request(args.url, data=data, headers=dict(signed.headers), method='POST')
    try:
        with urllib.request.urlopen(request, timeout=35) as response:
            print(response.status)
            print(response.read().decode())
    except urllib.error.HTTPError as exc:
        print(f'HTTP {exc.code}: {exc.read().decode()}')
        raise SystemExit(1)

if __name__ == '__main__':
    main()
