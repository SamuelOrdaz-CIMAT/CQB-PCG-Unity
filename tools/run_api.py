"""Local desktop service, with explicit bind address and no development reloader."""
from pathlib import Path
import argparse
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from api.app import create_app

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=5000)
    args=parser.parse_args()
    create_app().run(host='127.0.0.1',port=args.port,debug=False,use_reloader=False)
