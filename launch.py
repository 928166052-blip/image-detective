import asyncio
import json
import sys
import urllib.request as web
import webbrowser

import uvicorn
import server
from server import app, BASE, HOST, PORT, DATA, stop_token, shutdown

if "--test-db" in sys.argv:
    server.DB = DATA / "acceptance.sqlite"

opener = web.build_opener(web.ProxyHandler({}))
token_file = DATA / ".stop"


def alive():
    try:
        with opener.open(BASE + "/api/info", timeout=1) as r:
            return json.load(r)["app"] == "Image Detective"
    except Exception:
        return False


async def main():
    if "--stop" in sys.argv:
        if alive():
            req = web.Request(
                BASE + "/api/stop",
                data=b"",
                headers={"X-Detective": "1", "X-Stop": token_file.read_text()},
            )
            opener.open(req, timeout=4).close()
            for _ in range(50):
                if not alive():
                    break
                await asyncio.sleep(0.1)
        print("工作台已停止" if not alive() else "请在工作台窗口按 Ctrl+C")
        return
    if not alive():
        from key_store import load_keys

        load_keys()
        server = uvicorn.Server(
            uvicorn.Config(
                app,
                host=HOST,
                port=PORT,
                access_log=False,
                log_level="warning",
                proxy_headers=False,
                timeout_graceful_shutdown=3,
            )
        )
        task = asyncio.create_task(server.serve())
        while not server.started:
            if task.done():
                await task
                return
            await asyncio.sleep(0.1)
        token_file.write_text(stop_token)
        print("寻图 Image Detective   " + BASE + "   按 Ctrl+C 退出", flush=True)
        if "--quiet" not in sys.argv:
            webbrowser.open(BASE)
        while not task.done() and not shutdown.is_set():
            await asyncio.sleep(0.2)
        server.should_exit = True
        await task
    elif "--quiet" not in sys.argv:
        webbrowser.open(BASE)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
