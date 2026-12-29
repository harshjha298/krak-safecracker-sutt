# KRAK starter client. Python 3.9+, nothing to install.
#
#   python client.py
#
# Plays random guesses in a practice run and saves the clips to clips/.
# Get a token from your dashboard. Paste it when asked, or set KRAK_TOKEN.
# The token is like a password, so don't share it or put it in your code.
#
#
# RUNS
#
#   client.start_run("practice")    as many as you want
#   client.start_run("official")    uses up one of your official runs
#   client.resume_run(kind)         your open run. Never starts a new one
#   client.get_run(run_id)          any of your runs, open or finished
#   client.list_runs()              all your runs, newest first, as dicts
#   client.get_competition()        start and end times, and settings such as
#                                   the code length and guesses per safe
#
# You can have one official run open at a time. If you have an open run,
# start_run gives you that one instead of starting another.
#
#   run.id, run.kind, run.n_safes
#   run.state                       "active" or "finished"
#   run.score                       None until the run is finished
#   run.safes                       a list with a dict for each safe:
#                                     safe_no, attempts_used, attempts_left,
#                                     state     "active", "opened" or "spent"
#                                     guesses   what you sent, oldest first
#   run.finish()                    ends the run early. You can't undo this, and
#                                   an official run still counts as used
#
# run.safes doesn't change while you guess. run.resume() refreshes it.
#
#
# GUESSES
#
#   result = run.guess(safe_no, code)
#
# Safes are numbered from 1. The code is a string, so "048213" and not 48213.
#
#   result.wav                      the recording, as the bytes of a wav file
#   result.opened                   True if the code was right
#   result.attempts_used            guesses used on this safe
#   result.attempts_left            guesses left on this safe
#   result.clip_info                a dict of details about the recording, such as
#                                   safe_brand, the brand of this safe
#
# Sending the same code to the same safe again is free, and gives you the same
# recording. If you guess too fast, the client waits and tries again for you.
#
#
# PAUSE AND RESUME
#
# The portal saves every guess as you make it, so you can stop at any time, even
# if your program crashes. There is no limit on how long you pause, but a run
# that's still open when the competition ends is scored as it stands.
#
#   run.pause()                     guess() raises an error until you resume
#   run.resume()                    carry on
#
# After closing your program, get the run back and go through your old guesses,
# so that your search knows what it knew before:
#
#   run = client.resume_run("official")
#   for safe in run.safes:
#       if safe["state"] != "active":
#           continue
#       for code in safe["guesses"]:
#           result = run.guess(safe["safe_no"], code)    # free
#           ...                     # give it to your model and search again
#       ...                         # then carry on with new guesses
#
#
# ERRORS
#
# When the portal refuses something, you get a KrakError. e.code says why:
#
#   unauthorized                    the token is wrong, or you replaced it
#   invalid_request                 such as a code with the wrong length
#   safe_opened, attempts_spent     this safe is done, go to the next one
#   run_finished                    this run is over
#   no_runs_left                    you have used all your official runs
#   not_started, paused, ended      the competition isn't running right now
#   not_ready                       the recordings aren't loaded yet
#   moved                           the address leads somewhere else. The message
#                                   says where, and your token isn't sent there
#
# Using a paused run, or resume_run without an open run, is a RuntimeError.
# If the connection drops, the client tries a few more times and then raises an
# OSError. start_run and finish don't try again by themselves. start_run is safe
# to call again, because it finds the run if it did start.
#
#
# To use it from your own code:
#
#   from client import KrakClient
#   client = KrakClient(url, token)
#   run = client.start_run("practice")   # "official" uses up one of your runs!
#   result = run.guess(1, "048213")      # safe 1
#   result.wav                           # bytes of the wav file
#   result.clip_info["safe_brand"]       # the brand of this safe

import argparse
import base64
import getpass
import http.client
import json
import os
import random
import ssl
import threading
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

DEFAULT_URL = "https://krak.bits-sutechteam.org"
MAX_TRIES = 6
# Python from python.org on a Mac comes without certificates, but the Mac has its own here
SYSTEM_CERTIFICATES = "/etc/ssl/cert.pem"
CERTIFICATE_HELP = (
    "Python couldn't check the site's security certificate. If your Wi-Fi needs you to sign in, do that first. "
    "On a Mac, open Applications, then your Python folder, and run Install Certificates.command."
)


class KrakError(Exception):
    def __init__(self, status, code, message):
        super().__init__(f"{message} ({status} {code})")
        self.status = status
        self.code = code  # e.g. "attempts_spent", "run_finished"


@dataclass
class GuessResult:
    opened: bool
    attempts_used: int
    attempts_left: int
    wav: bytes
    clip_info: dict


class KrakClient:
    def __init__(self, url, token):
        self.url = url.rstrip("/")
        self.token = token
        self._local = threading.local()  # each thread keeps its own connection open

    def get_competition(self):
        return self._request("GET", "/competition")

    def list_runs(self):
        # newest first, as plain dicts without the safes
        return self._request("GET", "/runs")["runs"]

    def get_run(self, run_id):
        return Run(self, self._request("GET", f"/runs/{run_id}"))

    def _open_run(self, kind):
        for run in self.list_runs():
            if run["kind"] == kind and run["state"] == "active":
                return self.get_run(run["id"])
        return None

    def resume_run(self, kind):
        # Picks up your open run. Unlike start_run, it never starts a new one.
        run = self._open_run(kind)
        if run is None:
            raise RuntimeError(f"You have no open {kind} run to resume.")
        return run

    def start_run(self, kind):
        # Carries on with your open run of this kind, if you have one.
        run = self._open_run(kind)
        if run is not None:
            return run
        # No retry: if the reply got lost, the run may have started anyway,
        # and trying again could burn a second official run.
        return Run(self, self._request("POST", "/runs", {"kind": kind}, retry=False))

    def _request(self, method, path, body=None, retry=True):
        data = None if body is None else json.dumps(body).encode()

        delay = 1
        for i in range(MAX_TRIES):
            last_try = i == MAX_TRIES - 1
            wait = delay
            try:
                reply, content = self._send(method, path, data, new_connection=not retry)
            except ssl.SSLCertVerificationError:
                raise OSError(CERTIFICATE_HELP) from None  # trying again won't help
            except (OSError, http.client.HTTPException):
                if last_try or not retry:
                    raise
            else:
                if reply.status < 300:
                    return json.loads(content)
                if reply.status < 400:
                    raise self._moved(reply)
                rate_limited = reply.status == 429
                server_error = reply.status >= 500
                if last_try or not (rate_limited or (server_error and retry)):
                    raise _parse_error(reply.status, content)
                if rate_limited:
                    retry_after = reply.getheader("Retry-After", "")
                    if retry_after.isdigit():
                        wait = int(retry_after)
            time.sleep(wait)
            delay = min(delay * 2, 15)

    def _send(self, method, path, data, new_connection=False):
        # Opening a connection takes longer than a guess, so keep one open.
        connection = getattr(self._local, "connection", None)
        self._local.connection = None
        if connection is not None and new_connection:
            connection.close()
            connection = None
        kept = connection is not None
        if not kept:
            connection = self._connect()
        headers = {"Authorization": "Bearer " + self.token, "Content-Type": "application/json"}
        try:
            connection.request(method, urllib.parse.urlsplit(self.url).path + "/api" + path, data, headers)
            reply = connection.getresponse()
            content = reply.read()
        except (OSError, http.client.HTTPException):
            connection.close()
            if kept:  # it was probably closed while your model was thinking
                return self._send(method, path, data, new_connection=True)
            raise
        self._local.connection = connection
        return reply, content

    def _connect(self):
        address = urllib.parse.urlsplit(self.url)
        if address.scheme == "http":
            return http.client.HTTPConnection(address.netloc, timeout=30)
        context = ssl.create_default_context()
        if not context.cert_store_stats()["x509_ca"] and os.path.exists(SYSTEM_CERTIFICATES):
            context.load_verify_locations(SYSTEM_CERTIFICATES)
        proxy = urllib.request.getproxies().get("https")
        if not proxy or urllib.request.proxy_bypass(address.hostname):
            return http.client.HTTPSConnection(address.netloc, timeout=30, context=context)
        proxy = urllib.parse.urlsplit(proxy if "://" in proxy else "http://" + proxy)
        connection = http.client.HTTPSConnection(proxy.hostname, proxy.port or 80, timeout=30, context=context)
        connection.set_tunnel(address.hostname, address.port or 443)
        return connection

    def _moved(self, reply):
        # Don't follow it: that would send your token to the new address.
        place = urllib.parse.urlsplit(urllib.parse.urljoin(self.url, reply.getheader("Location", "")))
        return KrakError(reply.status, "moved", f"This address leads to {place.scheme}://{place.netloc}. "
                         "If that's the portal, use it as the address.")


class Run:
    def __init__(self, client, data):
        self._client = client
        self.paused = False
        self._load(data)

    def _load(self, data):
        self.id = data["id"]
        self.kind = data["kind"]
        self.state = data["state"]
        self.n_safes = data["n_safes"]
        self.score = data["score"]  # None until the run is finished
        self.safes = data["safes"]  # as they were when the run was loaded, with your past guesses

    def pause(self):
        # Every guess is already saved on the portal, so this only stops new ones.
        # A run that's still open when the competition ends is scored as it stands.
        self.paused = True

    def resume(self):
        # Also refreshes safes, with every guess you've sent so far.
        self._load(self._client._request("GET", f"/runs/{self.id}"))
        self.paused = False

    def guess(self, safe, code):
        if self.paused:
            raise RuntimeError("This run is paused. Call run.resume() to carry on.")
        # code has to be a string, or you lose leading zeros.
        # Repeating a guess is free and gives you the same clip.
        data = self._client._request("POST", f"/runs/{self.id}/safes/{safe}/guess", {"guess": code})
        return GuessResult(
            opened=data["opened"],
            attempts_used=data["attempts_used"],
            attempts_left=data["attempts_left"],
            wav=base64.b64decode(data["audio_wav_b64"]),
            clip_info=data["clip_info"],
        )

    def finish(self):
        # Ends the run early, unopened safes are marked on their last guess. Returns the final run with its score.
        return self._client._request("POST", f"/runs/{self.id}/finish", retry=False)


def _parse_error(status, content):
    try:
        err = json.loads(content)["error"]
        return KrakError(status, err["code"], err["message"])
    except (ValueError, KeyError, TypeError):
        return KrakError(status, "error", "The server gave an unexpected answer.")


def play_randomly(client, guesses_per_safe, out_dir):
    # This is the part to replace with your model and search.
    code_len = client.get_competition()["settings"]["code_len"]
    run = client.start_run("practice")
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"Practice run {run.id}, {run.n_safes} safes")

    for safe in run.safes:
        if safe["state"] != "active":
            continue
        n = safe["safe_no"]
        for _ in range(min(guesses_per_safe, safe["attempts_left"])):
            code = "".join(random.choices("0123456789", k=code_len))
            result = run.guess(n, code)

            wav_path = out_dir / f"run{run.id}_safe{n}_{code}.wav"
            wav_path.write_bytes(result.wav)
            print(f"Safe {n}: {code}, {result.attempts_left} attempts left")

            if result.opened:
                print(f"Safe {n} is open!")
                break

    print(f"Clips saved in {out_dir}. Run this again to carry on with the same run.")


def ask_token():
    token = getpass.getpass("API token (hidden as you type): ")
    if "\x16" in token:  # the old Windows console types Ctrl+V as a character instead of pasting
        token = getpass.getpass("Ctrl+V doesn't paste here. Right-click to paste your token, then press Enter: ")
    return token


def main():
    parser = argparse.ArgumentParser(description="Make random guesses in a practice run.")
    parser.add_argument("--url", default=os.environ.get("KRAK_URL", DEFAULT_URL))
    parser.add_argument("--guesses", type=int, default=3, help="guesses per safe (default 3)")
    parser.add_argument("--out", type=Path, default=Path("clips"), help="where to save the clips")
    args = parser.parse_args()
    if not args.url.startswith(("http://", "https://")):
        parser.error("the address must start with http:// or https://, as shown on your dashboard")

    token = os.environ.get("KRAK_TOKEN") or ask_token()
    client = KrakClient(args.url, token.strip())
    try:
        play_randomly(client, args.guesses, args.out)
    except KrakError as e:
        raise SystemExit(f"The portal said: {e}")
    except OSError as e:
        raise SystemExit(f"Couldn't reach {args.url}: {e}")


if __name__ == "__main__":
    main()
