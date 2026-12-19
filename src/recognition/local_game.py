"""Local Live Client lookup. Never log player identities or persist the response."""
import json
import ssl
from http.client import HTTPSConnection, HTTPException


def own_champion(data):
    active = data.get('activePlayer') or {}
    players = data.get('allPlayers') or []
    for field in ('riotId', 'summonerName'):
        value = active.get(field)
        if not value:
            continue
        matches = [p for p in players if p.get(field) == value]
        if len(matches) == 1:
            return matches[0].get('championName')
        if matches:
            return None


def lookup_local():
    # Riot's loopback certificate is self-signed. Direct connection only, no redirects.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    conn = HTTPSConnection('127.0.0.1', 2999, timeout=1, context=context)
    try:
        conn.request('GET', '/liveclientdata/allgamedata')
        response = conn.getresponse()
        if response.status == 200:
            name = own_champion(json.loads(response.read(2**20)))
            if isinstance(name, str):
                return name
    except (OSError, HTTPException, ValueError, AttributeError, TypeError):
        return None
    finally:
        conn.close()
