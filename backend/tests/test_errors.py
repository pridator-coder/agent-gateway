"""Unit tests for error handling: what a client sees when things go wrong.

Run from the backend folder:  python -m pytest -v
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient

from app.middleware import RequestContextMiddleware

ORIGIN = "http://localhost:5173"


def make_app() -> FastAPI:
    # A tiny app wired the same way as main.py: our middleware inside CORS.
    app = FastAPI()
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(CORSMiddleware, allow_origins=[ORIGIN], expose_headers=["X-Request-ID"])

    @app.get("/crash")
    def crash():
        raise RuntimeError("database password is hunter2")  # an internal detail

    @app.get("/missing")
    def missing():
        raise HTTPException(status_code=404, detail="Tool call not found")

    @app.get("/fine")
    def fine():
        return {"ok": True}

    return app


# raise_server_exceptions=False: behave like a real server, not re-raise into the test.
client = TestClient(make_app(), raise_server_exceptions=False)


def test_a_crash_becomes_a_clean_json_500():
    response = client.get("/crash")
    assert response.status_code == 500
    body = response.json()
    assert "Something went wrong" in body["detail"]
    assert body["request_id"] == response.headers["x-request-id"]


def test_a_crash_never_shows_internal_details():
    response = client.get("/crash")
    assert "hunter2" not in response.text
    assert "RuntimeError" not in response.text
    assert "Traceback" not in response.text


def test_a_crash_still_has_cors_headers_so_the_browser_can_read_it():
    response = client.get("/crash", headers={"Origin": ORIGIN})
    assert response.headers["access-control-allow-origin"] == ORIGIN


def test_the_caller_can_read_the_request_id_header():
    response = client.get("/fine", headers={"Origin": ORIGIN})
    assert "x-request-id" in response.headers["access-control-expose-headers"].lower()


def test_ordinary_http_errors_are_left_alone():
    response = client.get("/missing")
    assert response.status_code == 404
    assert response.json() == {"detail": "Tool call not found"}
    assert "x-request-id" in response.headers


def test_a_crash_is_logged_with_its_traceback_and_request_id(caplog):
    response = client.get("/crash")
    record = next(r for r in caplog.records if r.getMessage() == "unhandled error")
    assert record.exc_info is not None  # the traceback is in the log
    assert record.path == "/crash"
    assert response.headers["x-request-id"]