import pytest
from fastapi.testclient import TestClient

EMPLOYER_ENDPOINTS = [
    ("GET", "/api/jobs"),
    ("POST", "/api/jobs"),
    ("GET", "/api/jobs/1"),
    ("PATCH", "/api/jobs/1"),
    ("DELETE", "/api/jobs/1"),
    ("POST", "/api/jobs/1/rescore"),
    ("GET", "/api/jobs/1/applications"),
    ("POST", "/api/jobs/1/cvs"),
    ("GET", "/api/applications/1"),
    ("PATCH", "/api/applications/1/status"),
    ("POST", "/api/applications/1/notes"),
    ("POST", "/api/applications/1/retry"),
    ("DELETE", "/api/notes/1"),
    ("GET", "/api/candidates/1/cv"),
    ("DELETE", "/api/candidates/1"),
]

CV_CHECK_ENDPOINTS = [
    ("GET", "/api/cv-checks"),
    ("POST", "/api/cv-checks"),
    ("GET", "/api/cv-checks/1"),
    ("DELETE", "/api/cv-checks/1"),
    ("POST", "/api/cv-checks/1/retry"),
]

ADMIN_ENDPOINTS = [
    ("GET", "/api/users"),
    ("GET", "/api/audit"),
]


@pytest.mark.parametrize(("method", "path"), ADMIN_ENDPOINTS)
def test_member_forbidden_on_admin_endpoints(
    seeker_client: TestClient, method: str, path: str
) -> None:
    response = seeker_client.request(method, path)

    assert response.status_code == 403, response.text


@pytest.mark.parametrize(("method", "path"), EMPLOYER_ENDPOINTS + CV_CHECK_ENDPOINTS)
def test_admin_forbidden_on_member_endpoints(
    admin_client: TestClient, method: str, path: str
) -> None:
    response = admin_client.request(method, path)

    assert response.status_code == 403, response.text


@pytest.mark.parametrize("path", ["/api/jobs", "/api/cv-checks"])
def test_member_uses_both_sides(seeker_client: TestClient, path: str) -> None:
    response = seeker_client.get(path)

    assert response.status_code == 200, response.text
    assert response.json() == []
