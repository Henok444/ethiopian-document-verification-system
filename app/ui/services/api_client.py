import requests

from app.core.config import settings

# OCR on CPU reads every line of both documents; a request can take minutes.
REQUEST_TIMEOUT_SECONDS = 900


class APIClientError(Exception):
    """Raised when an API call fails."""


class VerificationAPIClient:
    def __init__(self, base_url: str | None = None):
        self.base_url = (base_url or settings.API_URL).rstrip("/")

    def verify_loan(
        self,
        id_image: tuple[str, bytes, str],
        land_image: tuple[str, bytes, str],
        land_language: str,
        id_language: str | None = None,
        use_id_template: bool = False,
        woreda: str | None = None,
    ) -> dict:
        """POST both documents to /verify/loan. Images are (name, bytes, mime type)."""
        data = {"land_language": land_language, "use_id_template": use_id_template}
        if id_language:
            data["id_language"] = id_language
        if woreda:
            data["woreda"] = woreda

        try:
            response = requests.post(
                f"{self.base_url}/verify/loan",
                files={"id_image": id_image, "land_image": land_image},
                data=data,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except requests.exceptions.ConnectionError as exc:
            raise APIClientError(
                f"Cannot connect to API at {self.base_url}. "
                "Ensure the FastAPI server is running."
            ) from exc
        except requests.exceptions.Timeout as exc:
            raise APIClientError(
                f"Verification timed out after {REQUEST_TIMEOUT_SECONDS} seconds."
            ) from exc

        if not response.ok:
            try:
                detail = response.json().get("detail", response.text)
            except ValueError:
                detail = response.text
            raise APIClientError(f"API Error ({response.status_code}): {detail}")

        return response.json()
