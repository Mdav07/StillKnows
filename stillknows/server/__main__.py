"""python -m stillknows.server [--host H] [--port P]"""
import argparse

import uvicorn

parser = argparse.ArgumentParser(prog="python -m stillknows.server")
parser.add_argument("--host", default="127.0.0.1")
parser.add_argument("--port", type=int, default=8000)
args = parser.parse_args()
uvicorn.run("stillknows.server.app:app", host=args.host, port=args.port)
