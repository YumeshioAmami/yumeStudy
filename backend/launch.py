import argparse

import uvicorn

from backend.main import app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", required=True, type=int)
    options = parser.parse_args()
    uvicorn.run(app, host=options.host, port=options.port)
