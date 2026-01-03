import os
from typing import Iterable
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

YOUTUBE_SCOPE = "https://www.googleapis.com/auth/youtube.channel-memberships.creator"

def build_youtube_client(refresh_token: str) -> object:
    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["GOOGLE_CLIENT_ID"],
        client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
        scopes=[YOUTUBE_SCOPE],
    )
    return build("youtube", "v3", credentials=creds, cache_discovery=False)

def list_member_channel_ids(youtube) -> set[str]:
    # members.list requires part=snippet :contentReference[oaicite:4]{index=4}
    members = set()
    req = youtube.members().list(part="snippet", maxResults=100)
    while req is not None:
        resp = req.execute()
        for item in resp.get("items", []):
            snippet = item.get("snippet", {})
            ch = snippet.get("memberDetails", {}).get("channelId")
            if ch:
                members.add(ch)
        req = youtube.members().list_next(req, resp)
    return members
