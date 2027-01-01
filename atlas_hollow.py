"""Atlas Hollow entry point."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from studio import main,run_bytes,server
if __name__=='__main__':raise SystemExit(main())
