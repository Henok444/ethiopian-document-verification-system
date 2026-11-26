import requests

from app.core.config import settings

# OCR on CPU reads every line of both documents; a request can take minutes.
REQUEST_TIMEOUT_SECONDS = 900


class APIClientError(Exception):
    """Raised when an API call fails."""


class VerificationAPIClient:
    def __init__(self, base_url: str | None = None):
        self.base_url = (base_url or settings.API_URL).rstrip("/")

    def _request(self, method: str, path: str, timeout: float, **kwargs) -> dict:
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

    def get_kebeles(self) -> list[str]:
        """Kebeles that have an ID name template."""
        return self._request("GET", "/kebeles", timeout=10)["kebeles"]

    def verify_loan(
        self,
        id_image: tuple[str, bytes, str],
        land_image: tuple[str, bytes, str],
        land_language: str,
        kebele: str,
    ) -> dict:
        """POST both documents to /verify/loan. Images are (name, bytes, mime type)."""
        data = {"land_language": land_language, "kebele": kebele}
        return self._request(
            "POST",
            "/verify/loan",
            timeout=REQUEST_TIMEOUT_SECONDS,
            files={"id_image": id_image, "land_image": land_image},
            data=data,
        )
