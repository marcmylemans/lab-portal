from dataclasses import dataclass
import requests
from .settings import settings

@dataclass
class GuacConn:
    connection_id: str
    open_url: str

class GuacClient:
    def __init__(self):
        if not (settings.GUAC_BASE_URL and settings.GUAC_ADMIN_USER and settings.GUAC_ADMIN_PASS):
            raise RuntimeError("Guacamole not configured")

        self.base = settings.GUAC_BASE_URL.rstrip("/")
        self.user = settings.GUAC_ADMIN_USER
        self.pw = settings.GUAC_ADMIN_PASS
        self.ds = settings.GUAC_DATASOURCE

        self._token = None

    def login(self) -> str:
        r = requests.post(
            f"{self.base}/api/tokens",
            data={"username": self.user, "password": self.pw},
            timeout=10,
        )
        r.raise_for_status()
        self._token = r.json()["authToken"]
        return self._token

    def _h(self) -> dict:
        if not self._token:
            self.login()
        return {"Guacamole-Token": self._token}

    def create_rdp_connection(self, name: str, hostname: str, port: int = 3389) -> GuacConn:
        payload = {
            "name": name,
            "protocol": "rdp",
            "parameters": {
                "hostname": hostname,
                "port": str(port),
                # set security options if needed:
                # "ignore-cert": "true",
            },
            "attributes": {"max-connections": "1", "max-connections-per-user": "1"},
        }

        r = requests.post(
            f"{self.base}/api/session/data/{self.ds}/connections",
            headers=self._h(),
            json=payload,
            timeout=10,
        )
        r.raise_for_status()
        conn_id = str(r.json()["identifier"])

        # user opens guac UI and selects connection; you can deep-link to the client:
        open_url = f"{self.base}/#/client/{conn_id}"
        return GuacConn(connection_id=conn_id, open_url=open_url)
