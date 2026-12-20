"""Local-only tunnel gate. Business API and database stay on this computer."""
from contextlib import asynccontextmanager
import os
import secrets
from urllib.parse import urlparse
import httpx
from fastapi import FastAPI, Request
from starlette.responses import JSONResponse, StreamingResponse


@asynccontextmanager
async def lifespan(app):
    key = os.environ.get("FARMCHAIN_PROXY_SECRET", "")
    if len(key) < 32:
        raise RuntimeError("Configure a private tunnel key before starting the gateway.")
    app.state.key = key.encode()
    app.state.backend = os.environ.get("FARMCHAIN_LOCAL_BACKEND", "http://127.0.0.1:8011").rstrip("/")
    target = urlparse(app.state.backend)
    if target.scheme != "http" or target.hostname != "127.0.0.1" or target.username or target.path or target.query or target.fragment or not target.port:
        raise RuntimeError("Gateway target must be a loopback backend.")
    async with httpx.AsyncClient(timeout=50, follow_redirects=False) as client:
        app.state.client = client
        yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.api_route("/{path:path}", methods=["GET", "HEAD", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"])
async def forward(path: str, request: Request):
    provided = request.headers.get("x-farmchain-proxy-key", "").encode()
    if not secrets.compare_digest(provided, request.app.state.key):
        return JSONResponse({"detail": "Tunnel access denied."}, status_code=403)
    if not path.startswith("api/"):
        return JSONResponse({"detail": "API route not found."}, status_code=404)
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > 11 * 1024 * 1024:
            return JSONResponse({"detail": "Upload too large."}, status_code=413)
    skip = {"host", "connection", "transfer-encoding", "content-length", "x-farmchain-proxy-key", "accept-encoding"}
    headers = {k: v for k, v in request.headers.items() if k.lower() not in skip}
    url = f"{request.app.state.backend}/{path}"
    if request.url.query:
        url += "?" + request.url.query
    client = request.app.state.client
    try:
        upstream = await client.send(client.build_request(request.method, url, headers=headers, content=bytes(body)), stream=True)
    except httpx.HTTPError:
        return JSONResponse({"detail": "Local backend is offline."}, status_code=503)

    async def stream():
        try:
            async for chunk in upstream.aiter_raw():
                yield chunk
        finally:
            await upstream.aclose()

    response = StreamingResponse(stream(), status_code=upstream.status_code)
    response.raw_headers = [(k, v) for k, v in upstream.headers.raw if k.decode().lower() not in {"connection", "transfer-encoding", "content-length"}]
    response.headers["Cache-Control"] = "no-store"
    return response
