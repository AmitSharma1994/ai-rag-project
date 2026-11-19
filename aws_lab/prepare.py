"""Stage only approved application files; never upload the entire workspace."""
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
target = HERE / 'build' / 'app'
target.mkdir(parents=True, exist_ok=True)
for source in [HERE / 'src' / 'app.py', HERE / 'src' / 'requirements.txt', HERE.parent / 'lab.py']:
    shutil.copy2(source, target / source.name)
print(f'Staged app.py, lab.py and requirements.txt in {target}')
