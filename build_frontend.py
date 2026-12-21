"""Copy the dependency-free frontend into dist/ for the built run mode."""
import shutil
from pathlib import Path

root = Path(__file__).resolve().parent
output = root / 'dist'
output.mkdir(exist_ok=True)
for name in ('index.html', 'styles.css', 'app.js', 'extended.js'):
    shutil.copyfile(root / 'static' / name, output / name)
print('Frontend built in dist/. Run python app.py --built')
