"""Launch the local review dashboard."""
import os
import threading
import time
import urllib.request
import webbrowser
import uvicorn

port = int(os.getenv("CODELENS_PORT", "8765"))
url = f"http://127.0.0.1:{port}"


def open_browser():
    for _ in range(60):
        time.sleep(0.25)
        try:
            with urllib.request.urlopen(url + "/api/config", timeout=1) as response:
                if b'"model"' in response.read():
                    webbrowser.open(url)
                    break
        except OSError:
            continue


if __name__ == "__main__":
    if not os.getenv("CODELENS_NO_BROWSER"):
        threading.Thread(target=open_browser, daemon=True).start()
    uvicorn.run("codelens.app:app", host="127.0.0.1", port=port, access_log=False)
