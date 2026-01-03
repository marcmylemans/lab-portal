import os
from dataclasses import dataclass
from google_auth_oauthlib.flow import Flow
from google.oauth2 import id_token
from google.auth.transport import requests as grequests

GOOGLE_CLIENT_ID = os.environ["GOOGLE_CLIENT_ID"]
GOOGLE_CLIENT_SECRET = os.environ["GOOGLE_CLIENT_SECRET"]
GOOGLE_REDIRECT_URI = os.environ["GOOGLE_REDIRECT_URI"]

SCOPES = ["openid", "email", "profile"]

@dataclass
class GoogleUser:
    email: str
    sub: str
    name: str | None

def build_flow(state: str | None = None) -> Flow:
    client_config = {
        "web": {
            "client_id": GOOGLE_CLIENT_ID,
            "client_secret": GOOGLE_CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [GOOGLE_REDIRECT_URI],
        }
    }
    return Flow.from_client_config(
        client_config,
        scopes=SCOPES,
        state=state,
        redirect_uri=GOOGLE_REDIRECT_URI,
    )

def get_auth_url() -> tuple[str, str]:
    flow = build_flow()
    url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    return url, state

def exchange_code_for_user(code: str, state: str | None = None) -> GoogleUser:
    flow = build_flow(state=state)

    # ✅ Allow Google to return equivalent scopes in different order/aliases
    flow.fetch_token(code=code, include_client_id=True)

    creds = flow.credentials
    req = grequests.Request()
    claims = id_token.verify_oauth2_token(creds.id_token, req, GOOGLE_CLIENT_ID)

    return GoogleUser(
        email=claims["email"],
        sub=claims["sub"],
        name=claims.get("name"),
    )
