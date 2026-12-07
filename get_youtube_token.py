"""Run once on your Mac to get the YouTube refresh token for the Dark History channel.

  pip3 install google-auth-oauthlib
  python3 get_youtube_token.py

It asks for the OAuth client ID and client secret (Google Cloud > APIs & Services >
Credentials > your Desktop OAuth client). A browser window opens: sign in with the
Google account that owns the Dark History channel, pick that channel, click
Advanced > Go to <app name>, then Allow.
"""
from getpass import getpass

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]

client_id = input("Paste the OAuth client ID and press Enter: ").strip()
secret = getpass("Paste the client secret (hidden) and press Enter: ").strip()
config = {
    "installed": {
        "client_id": client_id,
        "client_secret": secret,
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
        "redirect_uris": ["http://localhost:8080/"],
    }
}
flow = InstalledAppFlow.from_client_config(config, SCOPES)
creds = flow.run_local_server(port=8080, access_type="offline", prompt="consent")

print("\nAdd these 3 GitHub secrets:")
print("YT_CLIENT_ID      =", client_id)
print("YT_CLIENT_SECRET  = the same secret you just pasted")
print("YT_REFRESH_TOKEN  =", creds.refresh_token)
print("\nDo not share the secret or the refresh token with anyone.")
