"""Read HView communication status from the command line."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'reports' / 'satec-pq'))
from hview_reader import main

if __name__ == '__main__':
    main()
