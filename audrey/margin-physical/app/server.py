"""Rebuild the results page and serve it at http://localhost:8765."""
import functools, http.server, os, subprocess, sys

APP = os.path.dirname(os.path.abspath(__file__))

if __name__ == "__main__":
    subprocess.run([sys.executable, os.path.join(APP, "make_page.py")], check=True)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=APP)
    print("http://localhost:8765")
    http.server.ThreadingHTTPServer(("", 8765), handler).serve_forever()
