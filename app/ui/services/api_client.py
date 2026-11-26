import json

import requests

from app.core.config import settings

# OCR on CPU reads every line of both documents; a run can take minutes.
RUN_TIMEOUT_SECONDS = 900
SHORT_TIMEOUT_SECONDS = 60

ImageFile = tuple[str, bytes, str]  # (name, bytes, mime type)


class APIClientError(Exception):
    """Raised when an API call fails."""


class PipelineAPIClient:
    def __init__(self, base_url: str | None = None):
        self.base_url = (base_url or settings.API_URL).rstrip("/")

    def _request(self, method: str, path: str, timeout: float, **kwargs):
        try:
            response = requests.request(
                method, f"{self.base_url}{path}", timeout=timeout, **kwargs
            )
        except requests.exceptions.ConnectionError as exc:
            raise APIClientError(
                f"Cannot connect to API at {self.base_url}. "
                "Ensure the FastAPI server is running."
            ) from exc
        except requests.exceptions.Timeout as exc:
            raise APIClientError(f"Request timed out after {timeout} seconds.") from exc
        if not response.ok:
            try:
                detail = response.json().get("detail", response.text)
            except ValueError:
                detail = response.text
            raise APIClientError(f"API Error ({response.status_code}): {detail}")
        return response.json()

    def get_options(self) -> dict:
        return self._request("GET", "/options", SHORT_TIMEOUT_SECONDS)

    def get_templates(self, document: str) -> list[str]:
        return self._request("GET", f"/templates/{document}", SHORT_TIMEOUT_SECONDS)[
            "templates"
        ]

    def get_template(self, document: str, name: str) -> dict:
        return self._request(
            "GET", f"/templates/{document}/{name}", SHORT_TIMEOUT_SECONDS
        )

    def rectify(self, image: ImageFile, page_shape: str) -> dict:
        return self._request(
            "POST",
            "/templates/rectify",
            SHORT_TIMEOUT_SECONDS,
            files={"image": image},
            data={"page_shape": page_shape},
        )

    def save_template(self, template: dict) -> dict:
        return self._request("POST", "/templates", SHORT_TIMEOUT_SECONDS, json=template)

    def run(
        self,
        options: dict,
        id_image: ImageFile | None = None,
        land_image: ImageFile | None = None,
    ) -> dict:
        files = {}
        if id_image:
            files["id_image"] = id_image
        if land_image:
            files["land_image"] = land_image
        return self._request(
            "POST",
            "/run",
            RUN_TIMEOUT_SECONDS,
            data={"options": json.dumps(options)},
            files=files or None,
        )
