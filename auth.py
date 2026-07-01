import os
import secrets


def resolve_auth():
    """
    Returns whatever gr.launch(auth=...) expects: either a single
    (username, password) tuple or a list of such tuples.

    Priority:
      1. APP_USERS secret  -- "user1:pass1,user2:pass2" for multiple logins
      2. APP_USERNAME + APP_PASSWORD secrets -- single login
      3. Nothing set -- fail CLOSED, not open. Generates a random
         per-session password so the app is never accidentally exposed,
         and never writes it anywhere -- it only ever exists in memory
         and in this process's own stdout (i.e. your Space's own logs).
    """
    users_env = os.environ.get("APP_USERS")
    if users_env:
        pairs = []
        for entry in users_env.split(","):
            entry = entry.strip()
            if ":" in entry:
                u, p = entry.split(":", 1)
                if u.strip() and p.strip():
                    pairs.append((u.strip(), p.strip()))
        if pairs:
            return pairs

    username = os.environ.get("APP_USERNAME")
    password = os.environ.get("APP_PASSWORD")
    if username and password:
        return (username, password)

    # Nothing configured. Fail closed: still require a login, but generate
    # a temporary credential instead of leaving the agent open to the
    # public internet by default.
    username = username or "admin"
    password = secrets.token_urlsafe(16)
    print(
        "[auth] No APP_USERNAME/APP_PASSWORD or APP_USERS secret is set.\n"
        "[auth] Generated a temporary login for THIS SESSION ONLY "
        "(changes every restart, stored nowhere -- only printed here, "
        "to your own Space's runtime logs):\n"
        f"[auth]   username: {username}\n"
        f"[auth]   password: {password}\n"
        "[auth] Set APP_USERNAME + APP_PASSWORD (or APP_USERS) as Space "
        "Secrets for a stable login instead of reading this every restart."
    )
    return (username, password)
