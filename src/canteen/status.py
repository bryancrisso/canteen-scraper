import httpx
import structlog

from canteen.models import StatusLevel

log = structlog.get_logger()

_STATUS_TIMEOUT_SECONDS = 3.0


class PideckStatusPublisher:
    """Pushes pipeline status updates to a local pideck HTTP daemon."""

    def __init__(
        self,
        *,
        base_url: str,
        status_id: str,
        timeout: float = _STATUS_TIMEOUT_SECONDS,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.status_id = status_id
        self.timeout = timeout

    def push(self, *, value: str, level: StatusLevel, ttl: str) -> None:
        url = f"{self.base_url}/api/status"
        payload = {
            "id": self.status_id,
            "label": "CANTEEN",
            "value": value,
            "level": level,
            "ttl": ttl,
        }
        try:
            response = httpx.post(url, json=payload, timeout=self.timeout)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            log.warning(
                "pideck_status_push_failed",
                url=url,
                status_id=self.status_id,
                value=value,
                level=level,
                error=str(exc),
            )


class NoopStatusPublisher:
    """No-op status publisher used in dry-run mode or when PIDECK_URL is unset."""

    def push(self, *, value: str, level: StatusLevel, ttl: str) -> None:
        log.debug(
            "pideck_status_noop",
            value=value,
            level=level,
            ttl=ttl,
        )
