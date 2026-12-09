"""Unit tests for FeedsClient."""

import io
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
import responses
from nisystemlink.clients.core import HttpConfiguration
from nisystemlink.clients.feeds import FeedsClient

BASE_URL = "https://example.com"
FEED_ID = "feed-123"
UPLOAD_URL = f"{BASE_URL}/nifeed/v1/feeds/{FEED_ID}/packages"
PACKAGE_RESPONSE = {
    "id": "pkg-123",
    "fileName": "sample.nipkg",
    "feedId": FEED_ID,
}


@pytest.fixture
def client() -> FeedsClient:
    """Create a FeedsClient configured against a mock server."""
    return FeedsClient(HttpConfiguration(server_uri=BASE_URL, api_key="test-key"))


class TestFeedsClientUpload:
    @pytest.mark.parametrize(
        ("overwrite", "expected_query_value"),
        [(True, "True"), (False, "False")],
    )
    def test__upload_package_content__sends_should_overwrite_query_param(
        self,
        client: FeedsClient,
        overwrite: bool,
        expected_query_value: str,
    ):
        with responses.RequestsMock() as rsps:
            rsps.add(responses.POST, UPLOAD_URL, json=PACKAGE_RESPONSE, status=200)

            package_stream = io.BytesIO(b"package-bytes")
            result = client.upload_package_content(
                feed_id=FEED_ID,
                package=package_stream,
                overwrite=overwrite,
            )

            assert result.id == "pkg-123"
            assert len(rsps.calls) == 1
            call = rsps.calls[0]
            assert isinstance(call, responses.Call)
            request = call.request
            assert request.url is not None
            query_params = parse_qs(urlparse(request.url).query)
            assert query_params == {"shouldOverwrite": [expected_query_value]}
            assert request.body is not None
            body_bytes = (
                request.body.encode() if isinstance(request.body, str) else request.body
            )
            assert b'name="package"' in body_bytes
            assert b"package-bytes" in body_bytes

    @pytest.mark.parametrize(
        ("overwrite", "expected_query_value"),
        [(True, "True"), (False, "False")],
    )
    def test__upload_package__sends_should_overwrite_query_param_and_closes_file(
        self,
        client: FeedsClient,
        tmp_path: Path,
        overwrite: bool,
        expected_query_value: str,
    ):
        package_file = tmp_path / "sample.nipkg"
        package_file.write_bytes(b"file-package-bytes")

        with responses.RequestsMock() as rsps:
            rsps.add(responses.POST, UPLOAD_URL, json=PACKAGE_RESPONSE, status=200)

            result = client.upload_package(
                feed_id=FEED_ID,
                package_file_path=str(package_file),
                overwrite=overwrite,
            )

            assert result.id == "pkg-123"
            assert len(rsps.calls) == 1
            call = rsps.calls[0]
            assert isinstance(call, responses.Call)
            request = call.request
            assert request.url is not None
            query_params = parse_qs(urlparse(request.url).query)
            assert query_params == {"shouldOverwrite": [expected_query_value]}
            assert request.body is not None
            body_bytes = (
                request.body.encode() if isinstance(request.body, str) else request.body
            )
            assert b'name="package"' in body_bytes
            assert b"file-package-bytes" in body_bytes

        # On Windows, unlinking the file immediately would fail if upload_package
        # leaked an open file handle.
        package_file.unlink()
