
import os
import time
import base64
import requests
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional, Tuple, Callable

try:
    import fitbit
    FITBIT_AVAILABLE = True
except ImportError:
    FITBIT_AVAILABLE = False
    print("⚠️ Fitbit library not installed. Run: pip install fitbit")


def _safe_json(r: requests.Response):
    """Best-effort response body for error messages."""
    try:
        return r.json()
    except Exception:
        return r.text[:300]


class FitbitHelper:
    """
    Enhanced Fitbit helper with:
    - Automatic token refresh (via set_tokens/expires_at or manual refresh)
    - Exponential backoff on 429 / 5xx
    - UTC timestamp normalization
    - Partial sync support (continues if one metric fails)
    """

    def __init__(self):
        self.client_id = os.getenv("FITBIT_CLIENT_ID")
        self.client_secret = os.getenv("FITBIT_CLIENT_SECRET")
        self.redirect_uri = os.getenv("FITBIT_REDIRECT_URI", "http://localhost:8000/fitbit/callback")
        self.scopes = os.getenv("FITBIT_SCOPES", "activity heartrate sleep profile").split()

        if not self.client_id or not self.client_secret:
            print("⚠️ Fitbit credentials not configured")
            self.configured = False
            return

        self.configured = True

        # Token state
        self.access_token: Optional[str] = None
        self.refresh_token: Optional[str] = None
        self.expires_at: Optional[datetime] = None  # UTC timestamp

        self.client: Optional["fitbit.Fitbit"] = None
        print("✅ Fitbit helper configured")

    # ------------------------------------------------------------
    # Low-level helpers
    # ------------------------------------------------------------
    def _headers(self) -> dict:
        """Auth + JSON headers."""
        h = {"Content-Type": "application/json"}
        if self.access_token:
            h["Authorization"] = f"Bearer {self.access_token}"
        return h

    def _http_with_retry(
        self,
        method: str,
        url: str,
        *,
        params: Dict | None = None,
        json: Dict | None = None,
        data: Dict | None = None,
        headers: Dict | None = None,
        timeout: int = 15,
        max_retries: int = 3,
    ) -> Tuple[bool, Dict]:
        """HTTP call with backoff for subscribe/unsubscribe/token endpoints."""
        hdrs = self._headers()
        if headers:
            hdrs.update(headers)

        backoff = 1.0
        last_exc = None

        for _attempt in range(max_retries):
            try:
                resp = requests.request(
                    method.upper(),
                    url,
                    params=params,
                    json=json,
                    data=data,
                    headers=hdrs,
                    timeout=timeout,
                )

                if 200 <= resp.status_code < 300:
                    try:
                        return True, resp.json()
                    except Exception:
                        return True, {}

                if resp.status_code == 429:
                    retry_after = resp.headers.get("Retry-After")
                    wait = float(retry_after) if retry_after else backoff
                    time.sleep(wait)
                    backoff *= 2.0
                    continue

                if 500 <= resp.status_code < 600:
                    time.sleep(backoff)
                    backoff *= 2.0
                    continue

                return False, {"status": resp.status_code, "body": _safe_json(resp)}

            except requests.RequestException as e:
                last_exc = e
                time.sleep(backoff)
                backoff *= 2.0

        if last_exc:
            return False, {"error": str(last_exc)}
        return False, {"error": "Unknown error after retries"}

    def _call_with_retry(self, fn: Callable, max_retries: int = 3) -> Tuple[bool, Optional[object], int]:
        """
        Retry wrapper for Fitbit SDK callables (e.g., self.client.activities).
        Returns (success, result, retries_used).
        """
        backoff = 1.0
        for attempt in range(max_retries):
            try:
                return True, fn(), attempt
            except fitbit.exceptions.HTTPTooManyRequests as e:  # type: ignore[attr-defined]
                # Honor Retry-After when available
                retry_after = getattr(e, "retry_after", None)
                wait = float(retry_after) if retry_after else backoff
                time.sleep(wait)
                backoff *= 2.0
            except Exception:
                # transient failure
                time.sleep(backoff)
                backoff *= 2.0
        return False, None, max_retries

    # ------------------------------------------------------------
    # Tokens & client
    # ------------------------------------------------------------
    def _init_client(self):
        """Initialize Fitbit client with current tokens."""
        if not FITBIT_AVAILABLE:
            return
        if not self.access_token or not self.refresh_token:
            return

        try:
            self.client = fitbit.Fitbit(
                self.client_id,
                self.client_secret,
                access_token=self.access_token,
                refresh_token=self.refresh_token,
                system=fitbit.Fitbit.METRIC,
            )
        except Exception as e:
            print(f"❌ Client init error: {str(e)}")

    def set_tokens(self, access_token: str, refresh_token: str, expires_in: Optional[int] = None):
        """Set current tokens (from OAuth or client) and prepare client."""
        self.access_token = access_token
        self.refresh_token = refresh_token
        if expires_in is None:
            expires_in = 3600
        self.expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
        self._init_client()
        print(f"✅ Tokens set (expires at {self.expires_at.isoformat()})")

    def _refresh_token(self) -> dict:
        """Refresh access token using refresh token. Returns new token data dict."""
        if not self.refresh_token:
            print("❌ No refresh token available")
            return {"success": False, "error": "No refresh token available"}

        try:
            print("🔄 Refreshing Fitbit token...")
            credentials = f"{self.client_id}:{self.client_secret}"
            b64_creds = base64.b64encode(credentials.encode("ascii")).decode("ascii")

            headers = {
                "Authorization": f"Basic {b64_creds}",
                "Content-Type": "application/x-www-form-urlencoded",
            }
            data = {"grant_type": "refresh_token", "refresh_token": self.refresh_token}

            ok, body = self._http_with_retry(
                "POST",
                "https://api.fitbit.com/oauth2/token",
                headers=headers,
                data=data,
                # use form, not JSON
                json=None,
            )
            if not ok:
                print(f"❌ Token refresh failed: {body}")
                return {"success": False, "error": body}

            # Store old tokens for logging
            old_access = self.access_token[:10] + "..." if self.access_token else "None"
            old_refresh = self.refresh_token[:10] + "..." if self.refresh_token else "None"

            self.access_token = body["access_token"]
            self.refresh_token = body["refresh_token"]
            expires_in = body.get("expires_in", 3600)
            self.expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

            self._init_client()
            print(f"✅ Token refreshed (expires at {self.expires_at.isoformat()})")
            print(f"🔄 Token refresh: {old_access} -> {self.access_token[:10]}...")
            print(f"🔄 Refresh token: {old_refresh} -> {self.refresh_token[:10]}...")

            # Return new token data for persistence
            return {
                "success": True,
                "access_token": self.access_token,
                "refresh_token": self.refresh_token,
                "expires_at": self.expires_at,
            }

        except Exception as e:
            print(f"❌ Token refresh exception: {str(e)}")
            return {"success": False, "error": str(e)}

    # ------------------------------------------------------------
    # OAuth helpers
    # ------------------------------------------------------------
    def get_authorization_url(self, state: Optional[str] = None) -> str:
        if not self.configured:
            raise Exception("Fitbit not configured")

        from urllib.parse import urlencode

        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": " ".join(self.scopes),
            "prompt": "consent",
        }
        if state:
            params["state"] = state
        return f"https://www.fitbit.com/oauth2/authorize?{urlencode(params)}"

    def exchange_code_for_token(self, code: str) -> Dict:
        try:
            credentials = f"{self.client_id}:{self.client_secret}"
            b64_creds = base64.b64encode(credentials.encode("ascii")).decode("ascii")

            headers = {
                "Authorization": f"Basic {b64_creds}",
                "Content-Type": "application/x-www-form-urlencoded",
            }
            data = {"grant_type": "authorization_code", "code": code, "redirect_uri": self.redirect_uri}

            ok, token_data = self._http_with_retry(
                "POST",
                "https://api.fitbit.com/oauth2/token",
                headers=headers,
                data=data,
                json=None,
                timeout=20,
            )
            if not ok:
                return {"success": False, "error": token_data}

            self.set_tokens(
                token_data["access_token"],
                token_data["refresh_token"],
                token_data.get("expires_in", 3600),
            )

            return {
                "success": True,
                "access_token": self.access_token,
                "refresh_token": self.refresh_token,
                "expires_in": token_data.get("expires_in", 3600),
                "user_id": token_data.get("user_id"),
            }

        except Exception as e:
            return {"success": False, "error": str(e)}

    # ------------------------------------------------------------
    # Data sync (uses Fitbit SDK + callable retry)
    # ------------------------------------------------------------
    def _needs_refresh(self) -> bool:
        """Refresh if token about to expire (<60s)."""
        if not self.expires_at:
            return False
        remaining = (self.expires_at - datetime.now(timezone.utc)).total_seconds()
        if remaining <= 60:
            refresh_result = self._refresh_token()
            return refresh_result.get("success", False)
        return False

    def sync_all_data(self) -> Dict:
        if not self.client:
            return {
                "synced": {},
                "errors": ["Client not initialized"],
                "rate_limit_retries": 0,
                "refreshed_token": False,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        synced: Dict[str, object] = {}
        errors = []
        total_retries = 0

        token_refreshed = self._needs_refresh()
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        # Steps
        def _steps():
            activities = self.client.activities(date=today)
            return activities.get("summary", {}).get("steps", 0)

        ok, steps, r1 = self._call_with_retry(_steps)
        total_retries += r1
        if ok:
            synced["steps"] = steps
        else:
            errors.append("Failed to fetch steps")

        # Heart Rate (resting)
        def _hr():
            hr_data = self.client.activities(date=today)
            return hr_data.get("summary", {}).get("restingHeartRate")

        ok, hr, r2 = self._call_with_retry(_hr)
        total_retries += r2
        if ok and hr:
            synced["heart_rate"] = hr
        else:
            errors.append("Failed to fetch heart rate (may not be available)")

        # Sleep (hours)
        def _sleep():
            sleep_data = self.client.sleep(date=today)
            if sleep_data.get("sleep"):
                minutes = sleep_data["sleep"][0].get("minutesAsleep", 0)
                return round(minutes / 60, 1) if minutes else 0
            return 0

        ok, sleep_hours, r3 = self._call_with_retry(_sleep)
        total_retries += r3
        if ok and sleep_hours:
            synced["sleep"] = sleep_hours
        else:
            errors.append("Failed to fetch sleep (may not be synced yet)")

        return {
            "synced": synced,
            "errors": errors,
            "rate_limit_retries": total_retries,
            "refreshed_token": token_refreshed,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    # ------------------------------------------------------------
    # Subscriptions / Webhooks
    # ------------------------------------------------------------
    def subscribe(
        self,
        collection: str = "activities",
        subscription_id: str = "default",
        subscriber_id: Optional[str] = None,
    ) -> dict:
        """Create a subscription so Fitbit will POST notifications to your webhook."""
        if not self.access_token:
            return {"success": False, "error": "No access token set"}

        url = f"https://api.fitbit.com/1/user/-/{collection}/apiSubscriptions/{subscription_id}.json"
        params = {"subscriberId": subscriber_id} if subscriber_id else None
        ok, body = self._http_with_retry("POST", url, params=params)
        if ok:
            return {"success": True, "data": body}
        return {"success": False, "error": body}

    def unsubscribe(
        self,
        collection: str = "activities",
        subscription_id: str = "default",
        subscriber_id: Optional[str] = None,
    ) -> dict:
        """Remove an existing subscription."""
        if not self.access_token:
            return {"success": False, "error": "No access token set"}

        url = f"https://api.fitbit.com/1/user/-/{collection}/apiSubscriptions/{subscription_id}.json"
        params = {"subscriberId": subscriber_id} if subscriber_id else None
        ok, body = self._http_with_retry("DELETE", url, params=params)
        if ok:
            return {"success": True}
        return {"success": False, "error": body}

    def handle_webhook_notifications(self, notifications: list[dict]) -> dict:
        """
        Lightweight handler: when Fitbit POSTs notifications, trigger one sync for the current user.
        (Batch-safe; ignores granular types.)
        """
        try:
            result = self.sync_all_data()
            return {"success": True, "sync_result": result}
        except Exception as e:
            return {"success": False, "error": str(e)}


