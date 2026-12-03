import base64
from datetime import datetime, timezone
import httpx
from app.config import Settings


class GitHubIntegrationError(RuntimeError):
    pass


class GitHubService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.headers = {
            "Authorization": f"Bearer {settings.github_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    async def push_ontology_change(
        self,
        file_path: str,
        content: str,
        reviewer: str,
        comment: str,
        change_id: int,
        repo_override: str | None = None,
    ) -> str:
        """Creates or updates an ontology file in GitHub and returns the commit SHA."""
        repo = repo_override or self.settings.github_repo
        url = f"{self.settings.github_api_base}/repos/{repo}/contents/{file_path.lstrip('/')}"

        async with httpx.AsyncClient(headers=self.headers, timeout=20.0) as client:
            # 1. Check if file exists to retrieve its current blob SHA
            existing_sha: str | None = None
            get_resp = await client.get(url, params={"ref": self.settings.github_branch})
            if get_resp.status_code == 200:
                existing_sha = get_resp.json().get("sha")
            elif get_resp.status_code != 404:
                raise GitHubIntegrationError(
                    f"Failed to inspect {file_path} in {repo}: {get_resp.status_code} {get_resp.text}"
                )

            # 2. Build commit payload with embedded audit metadata
            approved_at = datetime.now(timezone.utc).isoformat()
            commit_message = (
                f"chore(ontology): approve change #{change_id} ({file_path})\n\n"
                f"Approved-By: {reviewer}\n"
                f"Approved-At: {approved_at}\n"
                f"Comment: {comment}"
            )
            encoded_content = base64.b64encode(content.encode("utf-8")).decode("ascii")

            payload: dict[str, str] = {
                "message": commit_message,
                "content": encoded_content,
                "branch": self.settings.github_branch,
            }
            if existing_sha:
                payload["sha"] = existing_sha

            # 3. Push change to GitHub
            put_resp = await client.put(url, json=payload)
            if put_resp.status_code not in (200, 201):
                raise GitHubIntegrationError(
                    f"GitHub push failed for {repo}: {put_resp.status_code} {put_resp.text}"
                )

            return put_resp.json()["commit"]["sha"]
