"""Package the two completed Linux SAM builds for console upload."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
root = Path(__file__).resolve().parent
for name, output in [('Worker','worker.zip'),('JobsApi','api.zip')]:
    source = root/'.aws-sam'/'build'/name
    required = ['worker.py','api.py','cloud_tools.py','lab.py','langgraph','langchain_aws','boto3']
    if not all((source/item).exists() for item in required):
        raise SystemExit('Run prepare.py and sam build --use-container before packaging.')
    files = [p for p in source.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    if any(p.suffix == '.pyd' for p in files):
        raise SystemExit('Windows native dependency found; rebuild with Linux container.')
    if sum(p.stat().st_size for p in files) >= 250*1024*1024:
        raise SystemExit('Uncompressed ZIP reaches Lambda size limit; inspect dependencies or use an image.')
    target = root/'build'/output
    with ZipFile(target,'w',ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path,path.relative_to(source).as_posix())
    print(target)
