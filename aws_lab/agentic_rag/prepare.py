"""Stage only application files, no credentials, data, or virtual environment."""
from pathlib import Path
import shutil
root = Path(__file__).resolve().parent
dest = root/'build'/'app'
dest.mkdir(parents=True, exist_ok=True)
for path in (root/'src').iterdir():
    if path.suffix == '.py' or path.name == 'requirements.txt':
        shutil.copy2(path, dest/path.name)
shutil.copy2(root.parents[1]/'lab.py', dest/'lab.py')
print(f'Application staged at {dest}')
