"""HTTP client for communicating with nerditd."""

from __future__ import annotations

from collections.abc import AsyncIterator

import httpx

from nerdit.config.defaults import DEFAULT_HOST, DEFAULT_PORT


class NerditClient:
    """Async HTTP client wrapping the nerditd REST API."""

    def __init__(
        self,
        host: str = DEFAULT_HOST,
        port: int = DEFAULT_PORT,
        token: str | None = None,
    ) -> None:
        self._base_url = f"http://{host}:{port}"
        self._headers: dict[str, str] = {}
        if token:
            self._headers["Authorization"] = f"Bearer {token}"

    def _client(self, **kwargs) -> httpx.AsyncClient:
        """Create an httpx.AsyncClient with auth headers."""
        return httpx.AsyncClient(headers=self._headers, **kwargs)

    async def health(self) -> dict:
        """Call ``GET /health`` and return the parsed JSON response."""
        async with self._client() as client:
            resp = await client.get(f"{self._base_url}/health", timeout=5.0)
            resp.raise_for_status()
            return resp.json()

    async def list_gpus(self) -> list[dict]:
        """Fetch all GPUs from the daemon."""
        async with self._client() as client:
            resp = await client.get(f"{self._base_url}/gpus", timeout=5.0)
            resp.raise_for_status()
            return resp.json()

    async def create_job(
        self,
        script_path: str,
        *,
        name: str | None = None,
        gpu_count: int = 1,
        priority: int = 5,
        image: str | None = None,
        max_retries: int = 3,
        volumes: dict[str, str] | None = None,
        tags: list[str] | None = None,
        preemptible: bool = False,
        max_runtime: str | None = None,
        time_window: str | None = None,
    ) -> dict:
        """Submit a new job via ``POST /jobs``."""
        payload: dict = {
            "script_path": script_path,
            "gpu_count": gpu_count,
            "priority": priority,
            "max_retries": max_retries,
        }
        if name:
            payload["name"] = name
        if image:
            payload["image"] = image
        if volumes:
            payload["volumes"] = volumes
        if tags:
            payload["tags"] = tags
        if preemptible:
            payload["preemptible"] = True
        if max_runtime:
            payload["max_runtime"] = max_runtime
        if time_window:
            payload["time_window"] = time_window

        async with self._client() as client:
            resp = await client.post(f"{self._base_url}/jobs", json=payload, timeout=10.0)
            resp.raise_for_status()
            return resp.json()

    async def upload_job(
        self,
        zip_bytes: bytes,
        script_name: str,
        *,
        name: str | None = None,
        gpu_count: int = 1,
        priority: int = 5,
        image: str | None = None,
        max_retries: int = 3,
        volumes: dict[str, str] | None = None,
        tags: list[str] | None = None,
        preemptible: bool = False,
        max_runtime: str | None = None,
        time_window: str | None = None,
    ) -> dict:
        """Upload a ZIP archive and create a job on the remote daemon."""
        import json

        files = {"archive": ("scripts.zip", zip_bytes, "application/zip")}
        data: dict[str, str] = {
            "script_name": script_name,
            "gpu_count": str(gpu_count),
            "priority": str(priority),
            "max_retries": str(max_retries),
        }
        if name:
            data["name"] = name
        if image:
            data["image"] = image
        if volumes:
            data["volumes"] = json.dumps(volumes)
        if tags:
            data["tags"] = json.dumps(tags)
        if preemptible:
            data["preemptible"] = "true"
        if max_runtime:
            data["max_runtime"] = max_runtime
        if time_window:
            data["time_window"] = time_window

        async with self._client() as client:
            resp = await client.post(
                f"{self._base_url}/jobs/upload",
                files=files,
                data=data,
                timeout=120.0,
            )
            resp.raise_for_status()
            return resp.json()

    async def list_jobs(self, status: str | None = None) -> list[dict]:
        """List jobs, optionally filtered by status."""
        params = {}
        if status:
            params["status"] = status

        async with self._client() as client:
            resp = await client.get(f"{self._base_url}/jobs", params=params, timeout=5.0)
            resp.raise_for_status()
            return resp.json()

    async def get_job(self, job_id: str) -> dict:
        """Fetch a single job by ID."""
        async with self._client() as client:
            resp = await client.get(f"{self._base_url}/jobs/{job_id}", timeout=5.0)
            resp.raise_for_status()
            return resp.json()

    async def stop_job(self, job_id: str) -> dict:
        """Request the daemon to stop a job."""
        async with self._client() as client:
            resp = await client.post(f"{self._base_url}/jobs/{job_id}/stop", timeout=10.0)
            resp.raise_for_status()
            return resp.json()

    async def get_logs(self, job_id: str, since_id: int = 0) -> list[dict]:
        """Fetch log entries for a job since a given ID."""
        async with self._client() as client:
            resp = await client.get(
                f"{self._base_url}/jobs/{job_id}/logs",
                params={"since_id": since_id},
                timeout=5.0,
            )
            resp.raise_for_status()
            return resp.json()

    async def stream_logs(self, job_id: str) -> AsyncIterator[dict]:
        """Consume SSE log stream from the daemon. Yields parsed event dicts."""
        import httpx_sse

        timeout = httpx.Timeout(5.0, read=None)  # no read timeout for SSE
        async with self._client(timeout=timeout) as client:
            async with httpx_sse.aconnect_sse(
                client, "GET", f"{self._base_url}/jobs/{job_id}/logs/stream"
            ) as sse:
                async for event in sse.aiter_sse():
                    import json

                    if event.event == "done":
                        yield {"event": "done", "data": json.loads(event.data)}
                        return
                    if event.event == "log":
                        yield {"event": "log", "data": json.loads(event.data)}

    async def cleanup(self) -> dict:
        """Request the daemon to stop all active jobs."""
        async with self._client() as client:
            resp = await client.post(f"{self._base_url}/cleanup", timeout=10.0)
            resp.raise_for_status()
            return resp.json()


def get_configured_client() -> NerditClient:
    """Create a NerditClient from ~/.nerdit/config.toml settings.

    If [client].remote_host is set, connects to the remote daemon with token.
    Otherwise falls back to localhost (v0.1 compat).
    """
    from nerdit.config.settings import get_client_config

    host, port, token = get_client_config()
    return NerditClient(host=host, port=port, token=token)
