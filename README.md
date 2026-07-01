# Hermes Agent on a Hugging Face Space

A persistent Hermes chat agent, running as a Docker Space, with a Hub-native
Storage Bucket for chat history, secrets that never touch disk, and a
process supervisor that keeps it alive across crashes.

## First, two things worth knowing up front

**"Runs in the background even after I log out" is already true by
default.** A Space is a server-side container on Hugging Face's
infrastructure — it has nothing to do with your browser session. Whether
you're logged into huggingface.co or not, the container keeps running.
Nothing here needed to be built for that part.

**The thing that actually stops a Space is inactivity, not logout.** On the
free `cpu-basic` tier (which is exactly your 16GB RAM / 2 vCPU spec — that's
the standard free allocation, not something you need to request), a Space
auto-sleeps after **48 hours with no incoming requests**, and this timeout
is *not* configurable on that tier. Two ways to deal with that, pick one:

| Option | How | Trade-off |
|---|---|---|
| **A. Keep it warm with traffic** | Use the included `.github/workflows/keepalive.yml` — a GitHub Action that pings your Space URL every 10 min | Free, but it's a workaround: you're relying on inbound traffic resetting the clock, not a real "never sleep" guarantee |
| **B. Upgrade hardware** | Any paid hardware tier defaults to *never* auto-stopping (you'd pause it manually), and lets you set a custom sleep timer via `set_space_sleep_time()` | Costs money, but is the actual supported "always on" mechanism |

I've included A since you said this is for testing. Swap in B later by
requesting upgraded hardware in Space settings if this becomes long-term.

## Architecture

```
┌─────────────────────────── Space container ───────────────────────────┐
│  supervisord                                                          │
│   └─ webapp  (autorestart=true)                                       │
│        Gradio chat UI  →  agent.py (llama.cpp + Hermes GGUF)          │
│                        →  storage.py (sqlite chat log)                │
│                                                                        │
│  /data  ← mounted read-write Storage Bucket (see below)               │
│           chat_history.sqlite3, cached model weights                  │
└─────────────────────────────────────────────────────────────────────────┘
        ▲
        │  env vars only, injected at container start, never on disk
   HF Space Secrets & Variables
```

## Setup

### 1. Create the Space
- New Space → **SDK: Docker** → **Visibility: Public** (fine — code being
  public never exposes secrets; see "Security model" below).
- Default hardware (`cpu-basic`, 16GB/2vCPU) is fine as-is.

### 2. Create a Storage Bucket and attach it — this is your "mount"
Hugging Face now has native Storage Buckets: S3-like object storage that
you attach to a Space as a **read-write volume**. The platform mounts it
using the Space's own permissions — there's no access key to create,
store, or leak, because there's no external credential involved at all.

```bash
# create the bucket (choose public or private -- see note below)
hf buckets create your-username/hermes-agent-data

# attach it to your Space, mounted at /data
hf spaces volumes set your-username/your-space-name \
    -v hf://buckets/your-username/hermes-agent-data:/data
```
(Or do both from the Hub UI: bucket creation at `huggingface.co/new-bucket`,
then Space → Settings → Storage → attach bucket, mount path `/data`.)

That's it — `/data` now persists across every restart, redeploy, or crash,
because it isn't local container disk anymore.

> **Public vs. private bucket — read this part.** Making the *Space repo*
> (your code) public is exactly what you asked for and is totally safe.
> Making the *bucket* public is a separate decision: that bucket will hold
> your `chat_history.sqlite3`, so a public bucket means your conversations
> are readable by anyone at `huggingface.co/buckets/your-username/...` —
> **directly, via the bucket's own Hub page, regardless of the app login
> you're about to set up in step 3.** The login gate only controls who can
> *use the chat* (i.e. generate new messages); it has no effect on who can
> browse a bucket that's already public, since that's a separate Hub
> feature the Space app doesn't control. If "nobody but me can see this"
> is really the goal, the bucket needs to be **private** — the login alone
> doesn't get you there. Public repo + private bucket + app login is a
> clean, coherent combination that gets you everything you described.

### 3. Set secrets and variables

**Update from earlier: this is no longer "zero required."** Adding login
protection (see below) means two secrets are now strongly recommended,
though the app still runs safely without them (see "App login").

Space → Settings → **Variables and secrets**:

**Secrets** (hidden, write-only — even you can't read them back once set,
only overwrite them):
- `APP_USERNAME` + `APP_PASSWORD` — your login for the chat UI. Recommended,
  see "App login" below for what happens if you skip this.
- `HF_TOKEN` — add this *only if* you later point `MODEL_REPO` at a
  model that requires accepting a license/gate first. Not needed today.

**Variables** (visible, non-sensitive config — all optional, defaults
already baked into `agent.py`):
- `MODEL_REPO`, `MODEL_FILE`
- `N_THREADS`, `N_CTX`, `MAX_TOKENS`, `TEMPERATURE` — tuning knobs, see below

### 4. Push the code
This step needs *your own personal* HF access token — a different thing
from Space Secrets above. It authenticates the `git push` itself and never
enters the running container:
```bash
huggingface-cli login   # paste a token from huggingface.co/settings/tokens (Write access)

git init
git remote add space https://huggingface.co/spaces/your-username/your-space-name
git add .
git commit -m "Hermes agent"
git push space main     # uses the login above
```

## App login — keeping the chat itself gated
`app/auth.py` puts a login wall in front of the Gradio app itself, on top
of whatever the repo/bucket visibility is. It checks, in order:

1. **`APP_USERS` secret** — `"user1:pass1,user2:pass2"` if you want to
   hand out separate logins to a few people.
2. **`APP_USERNAME` + `APP_PASSWORD` secrets** — a single stable login.
   This is what I'd set.
3. **Nothing set → fails closed, not open.** It generates a random
   password on each container start, prints it once to your Space's own
   runtime logs (Settings → Logs, or `hf spaces logs your-space -f`), and
   requires that to log in. It's never written to `/data`, the bucket, or
   the repo — it only ever exists in memory and in that one log line. The
   trade-off: it changes every restart, so you'd be checking logs each
   time. Set the secrets in option 2 to avoid that.

Either way, the agent is never reachable without *some* credential, even
before you configure anything. This is the "basic but real" tier of
protection — Gradio's own docs are upfront that it's a simple login wall
(no rate limiting, no lockout after failed attempts, no MFA), which is
the right amount of friction for keeping a public testing Space from being
found and used by strangers, not something I'd rely on for, say, a Space
handling other people's data at scale.

## Restart behavior — what survives, what doesn't
| | Survives a restart? |
|---|---|
| Chat history (`/data/chat_history.sqlite3`) | ✅ — lives in the bucket |
| Cached model weights (`/data/models`) | ✅ — same reason, also means faster warm restarts |
| Secrets (`HF_TOKEN`, etc.) | ✅ persist as Space config, but are re-injected fresh as env vars each start — **never** written to `/data` or the repo |
| Anything else on disk (`/app`, `/tmp`, etc.) | ❌ wiped and rebuilt from the image every time — which is exactly what you want for anything secret-adjacent |

## Security model, summarized
- Secrets live only in Space Settings → encrypted, injected as env vars at
  runtime, **write-only** via the API (you can rotate them, never retrieve
  them back).
- `agent.py`, `storage.py`, and `auth.py` read secrets via `os.environ`
  only, never log a secret's value except the one intentional case in
  `auth.py` (the generated fallback password, printed only when you
  haven't set real credentials — see "App login"), and never write
  anything sensitive to `/data` or the repo.
- The bucket mount only ever receives the chat DB and model weight files —
  nothing in this code path touches an env var when writing to `/data`.
- `.gitignore` blocks `.env`, `*.key`, `*.pem` from ever being committed.
- `scripts/secret_scan.sh` is an optional pre-commit guard — wire it up
  with `cp scripts/secret_scan.sh .git/hooks/pre-commit`. Hugging Face also
  runs its own Secrets Scanner on every push and will warn you if it finds
  a hard-coded credential regardless.

## Resource tuning for 16GB RAM / 2 vCPU
The defaults are already sized for this box:
- **Model**: Hermes-2-Pro-Llama-3-8B, Q4_K_M GGUF quant (~4.9GB) — good
  quality/size balance for 16GB total.
- `N_THREADS=2` matches your vCPU count exactly.
- `N_CTX=4096` leaves comfortable headroom (model + KV cache + Gradio + OS
  fits well under 16GB). Push it to 8192 if you need longer context — still
  safe on this box, just uses more RAM per session.
- Expect modest throughput (rough ballpark: a few tokens/sec) — that's
  normal for CPU-only 8B inference on 2 cores, not a misconfiguration.
- Want a smaller/faster model instead? Set `MODEL_REPO` /`MODEL_FILE` to
  something like a Hermes GGUF at Q4 in the 2–4B range for snappier
  responses at lower quality.

## If you actually meant an *external* bucket (your own S3/R2/GCS)
Everything above uses Hugging Face's own native bucket storage, which is
the best fit here since it needs zero credentials. If you specifically
want to plug in a bucket you already own outside Hugging Face, that's a
different, more involved setup (HF Space containers generally don't expose
`/dev/fuse`, so a true filesystem mount isn't reliable there — it'd need
credential-based sync instead, via `rclone` or `boto3`, using Space Secrets
for the access keys). Say the word and I'll build that variant instead.

## Files
- `Dockerfile` — Docker SDK Space image
- `supervisord.conf` — process supervisor, autorestarts the app
- `app/main.py` — Gradio chat UI
- `app/agent.py` — Hermes model loading + inference (llama.cpp)
- `app/storage.py` — chat history persistence
- `app/auth.py` — login gate, fails closed by default
- `.github/workflows/keepalive.yml` — optional anti-sleep ping
- `scripts/secret_scan.sh` — optional pre-commit secret guard
