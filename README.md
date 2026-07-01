---
title: Hermes Agent
emoji: 🤖
colorFrom: purple
colorTo: indigo
sdk: docker
pinned: false
---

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
