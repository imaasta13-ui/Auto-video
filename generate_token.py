"""One-time helper script to generate token.json for the YOUTUBE_TOKEN GitHub Secret.

Usage:
    1. Download OAuth Desktop App JSON from Google Cloud Console and save it as:
       client_secret.json
    2. Install requirements:
       pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client
    3. Run:
       python generate_token.py
    4. Copy the entire contents of generated `token.json` into GitHub Secret:
       YOUTUBE_TOKEN
    5. Copy the entire contents of `client_secret.json` into GitHub Secret:
       YOUTUBE_CLIENT_SECRET

NOTE: Don't push client_secret.json or token.json to GitHub! (.gitignore blocks them.)
"""

from __future__ import annotations

import argparse
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate YouTube OAuth token.json")
    parser.add_argument(
        "--client-secret",
        default="client_secret.json",
        help="Path to client_secret.json downloaded from Google Cloud Console",
    )
    parser.add_argument(
        "--output",
        default="token.json",
        help="Where to save generated token JSON",
    )
    args = parser.parse_args()

    secret_path = Path(args.client_secret)
    if not secret_path.exists():
        raise SystemExit(
            f"Error: '{secret_path}' nahi mili.\n"
            "Google Cloud Console se Desktop App OAuth JSON download karke "
            f"'{secret_path}' naam se save karein."
        )

    flow = InstalledAppFlow.from_client_secrets_file(str(secret_path), SCOPES)
    # access_type='offline' aur prompt='consent' se hamesha refresh_token milta hai.
    creds = flow.run_local_server(
        creds = http://flow.run_local_server(port=8080, prompt="consent", access_type="offline")
        access_type="offline",
        prompt="consent",
    )

    out_path = Path(args.output)
    out_path.write_text(creds.to_json(), encoding="utf-8")

    print("\n" + "=" * 60)
    print(f"SUCCESS! '{out_path}' ban gayi hai.")
    print("=" * 60)
    print("Ab GitHub repo me jayein:")
    print("  Settings -> Secrets and variables -> Actions -> New repository secret")
    print(f"  1) Name: YOUTUBE_CLIENT_SECRET  | Value: '{secret_path}' ka poora JSON")
    print(f"  2) Name: YOUTUBE_TOKEN          | Value: '{out_path}' ka poora JSON")
    print("\nDHYAN RAHE: In files ko git commit/push KABHI na karein!")


if __name__ == "__main__":
    main()
