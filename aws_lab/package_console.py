"""Create a console-upload ZIP from a completed Linux SAM build; creates no AWS resources."""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent

def package(source, output):
    source, output = Path(source).resolve(), Path(output).resolve()
    for required in ['app.py', 'lab.py', 'langchain_aws', 'langchain_core', 'boto3']:
        if not (source / required).exists():
            raise ValueError(f'Missing {required}. Run prepare.py then sam build --use-container first.')
    if output.is_relative_to(source):
        raise ValueError('ZIP output must be outside its source folder.')
    files = [p for p in source.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    if any(p.suffix.lower() == '.pyd' for p in files):
        raise ValueError('Windows native libraries detected. Rebuild using the Linux SAM container.')
    total = sum(p.stat().st_size for p in files)
    if total >= 250 * 1024 * 1024:
        raise ValueError('Uncompressed package reaches the Lambda ZIP limit; reduce dependencies or use an image.')
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, 'w', ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.relative_to(source).as_posix())
    with ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise ValueError('ZIP verification failed.')
        assert 'app.py' in archive.namelist() and 'lab.py' in archive.namelist()
    return {'file': str(output), 'files': len(files), 'uncompressed_mib': round(total/1024/1024, 2),
            'zip_mib': round(output.stat().st_size/1024/1024, 2)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=HERE/'.aws-sam'/'build'/'AskFunction')
    parser.add_argument('--output', type=Path, default=HERE/'build'/'manual-lambda.zip')
    args = parser.parse_args()
    try:
        print(package(args.source, args.output))
    except ValueError as exc:
        parser.exit(1, str(exc) + '\n')

if __name__ == '__main__':
    main()
