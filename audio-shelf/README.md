# Original audio for Slack

One private Slack channel, one worker and one persistent queue. Post a reviewed original YouTube URL as a top-level message, optionally prefixed with `!audio `. The bot replies and uploads a verified stereo 44.1 kHz PCM16 WAV to the same thread. There is no inbound HTTP listener.

Only list reviewed originals, authorized recordings or verified public-domain material you may process and return. Each video needs explicit review. A channel name alone cannot establish rights. No automatic enrollment, cookies, sign-in workarounds, live streams, track-tagged media, playlists or arbitrary download hosts. Provider failures stop the job. Unlike the desktop workflow, personal exclusions are configuration, and this edition uses one cached file per video. It does not import desktop databases or credentials.

## Run tests before connecting anything

From this directory, with Docker Compose v2, Git with SSH signing support, OpenSSH and Python 3.12 on the host:

```sh
python3 -B -m unittest -v test_update
docker build -t audio-test .
docker run --rm --network=none audio-test python -m unittest -v test_worker
```

The fixture synthesizes one second of 16 kHz mono FLAC. It mocks Slack and the provider transport and runs the yt-dlp FFmpeg postprocessor. Tests cover 44,100 output frames, truncation, authorization, duplicates and uncertain uploads. Update unit tests use local Git, disposable SSH keys and simulated Docker operations. After building audio-test, run `python3 -B verify_switch.py` for an isolated Compose replacement, failed health check, rollback and queue persistence test. It uses a unique temporary volume and network-disabled fixture worker. CI never needs a deployment secret. Use a dedicated Linux container host, or a Linux environment with Docker Desktop integration.

## One-time owner setup

1. Review the entire release tree and passing tests. Keep an owner-controlled directory outside Git containing the audited `compose.yaml`, `update.py`, `owner.pub`, `receipt.json` and a private `settings/` directory. Restrict access to the service account. Do not enable on a running workspace until a deliberate cutover. Never run two consumers with the same app.
2. Use an authorized Socket Mode app subscribed to `message.groups` and invited to the private channel. Bot scopes are `groups:history`, `chat:write` and `files:write`. The app token needs `connections:write`. Have your local secret manager supply files `settings/bot` and `settings/app` readable by container UID 10001. Compose mounts these as files. It does not encrypt host files. Keep them out of builds, Git and logs. No automatic import from desktop credential stores.
3. Supply private `settings/config.json` using this schema, replacing each placeholder. Use a separate deployment and volume per channel. Never repurpose a ledger for another channel.

```json
{
  "schema": 1,
  "team": "<workspace>",
  "channel": "<channel>",
  "users": ["<approved sender>"],
  "preferences": {"exclude": [], "excluded_channels": []},
  "approved": {
    "<video key>": {"handle": "<uploader handle>", "channel_id": "<source channel>", "basis": "original"}
  }
}
```

   The private approved map is a durable owner-maintained rights register. Keep entries across upgrades. Legacy original entries without a basis remain valid. For basis `authorized` or `public-domain`, include a nonempty `evidence` reference to your review of the underlying work and recording. The software requires that record and rechecks source identity and metadata even on a cache hit. It cannot validate legal status itself. Remove a record to revoke access and restart after configuration changes. Empty approval allows submissions but no remote downloads. **Optional preferences** start empty. Edit only `preferences.exclude` for case-insensitive words or phrases and `preferences.excluded_channels` for exact channel IDs. Remove entries or use empty arrays to clear them. There is no URL preference blocklist. **Required external verification** uses the separate approved map. They never grant rights.

   To convert your own supplied WAV, FLAC, MP3 or Ogg file without any external lookup, mount one input and an empty writable output directory. The local command requires neither Slack nor a video ID. Keep both paths outside the repository. Give UID 10001 write access to the output directory.

   ```sh
   docker run --rm --network=none --read-only --tmpfs /tmp -v "$INPUT:/input:ro" -v "$OUTPUT_DIR:/result" audio-test python worker.py --supplied /input /result/audio.wav
   ```

4. Pin exactly one trusted owner SSH public key out of band in Git allowed-signers format in `owner.pub` (one line beginning with `owner ssh-ed25519 ` followed by the public key data). Keep the signing key off the worker. The owner creates a protected, linear `audio-approved` branch. Require review and passing checks, restrict pushes to the owner, disable force pushes and forbid bypass. **Do not sign a release until reviewing the entire diff from the last release**, including Dockerfile and dependencies. A signed tip approves its complete tree.
5. Bootstrap a known-good release once from that reviewed checkout. Set HOST to the absolute trusted directory and BASELINE to the exact reviewed 40-character commit. Run only after authorizing the initial Slack connection.

```sh
test "$(git rev-parse HEAD)" = "$BASELINE" || exit 1
test -z "$(git status --porcelain)" || exit 1
git -c gpg.format=ssh -c gpg.ssh.allowedSignersFile="$HOST/owner.pub" verify-commit "$BASELINE" || exit 1
docker build -t "original-audio:$BASELINE" . || exit 1
docker run --rm --network=none "original-audio:$BASELINE" python -m unittest -v || exit 1
cd "$HOST" || exit 1
export SETTINGS_DIR="$HOST/settings" REVISION="$BASELINE"
docker compose up --no-build -d --wait --wait-timeout 75 || exit 1
printf '{"current":"%s"}\n' "$BASELINE" > receipt.json
python3 -B update.py
```

Run that last command under a trusted host supervisor with restart on failure. The poller needs Docker access. Never mount the Docker socket into the worker.

## Subsequent releases

Contributors propose changes through PRs. After CI and full review, the owner signs the approved tip with Git SSH signing (`git -c gpg.format=ssh commit -S --allow-empty -m "Approve audio release"` with the owner signing key configured) and advances the protected branch to that exact tested tip. The poller fetches only that branch every 15 minutes. It verifies the pinned signer and ancestry before checking out the audio directory, builds without deployment settings and reruns worker tests without a network. A failed test leaves the worker alone. Only image contents update automatically. Changes to host trust, Compose or the updater require separate owner review and installation.

The host lock serializes updates. SIGTERM drains the current job before replacement. A stuck job can delay upgrades indefinitely. The old image stays local. Compose waits for the Slack connection after auth and channel checks. Failed health checks restore the old image and record the rejected revision. Interrupted switches recover on the next poll. Inspect `receipt.json` and Compose status. Keep the previous image and back up the stopped jobs volume before schema changes. Version 1 accepts only empty or v1 ledgers. Use a separately approved migration and restore plan for incompatible changes. Never run `down -v` during upgrades.

SQLite commits each eligible timestamp before acknowledgment. A worker claims queued jobs serially. Failed, interrupted (working) and uncertain uploads are never automatically replayed. Check the original thread before manually submitting a new message. Slack events during a disconnected interval may be missed. The volume holds identifiers and WAV files until the operator removes them. Restrict access and plan retention. Socket readiness is a startup check, not proof of upload delivery.

## Dependencies

Python (PSF License), [Slack SDK](https://github.com/slackapi/python-slack-sdk) (MIT), [yt-dlp](https://github.com/yt-dlp/yt-dlp) (Unlicense for project code, see bundled notices) and [FFmpeg](https://ffmpeg.org/legal.html) (Debian build includes GPL components). Source only. Preserve upstream notices and meet source obligations if redistributing binaries or images. Python wheels are pinned by version and SHA-256. If Debian retires the pinned FFmpeg package, review and test a replacement before signing. The Python image tag is versioned but mutable.

## Release flags and read-only checks

[features.json](features.json) is the complete public display schema and default set. Only two Boolean keys are accepted. `show_progress` controls the initial thread reply. `show_output_format` adds format details to that reply. The updater fetches the file with the signed release tree, packages it in the image and runs tests that validate the keys and types before replacement. There is no separate network fetch or executable configuration. A private top-level `"features": {"show_progress": false}` in config.json overrides the corresponding release default. Personal words, phrases and channel preferences stay in the private preferences object. Restart the worker after editing private settings.

With the running service and revision variables set, use `docker compose exec -T worker python worker.py --check "$URL"` to inspect effective display flags and a reason without network access, queue writes or Slack messages. Invalid means malformed input. Blocked means a missing or incomplete review. Pending means the review is recorded but live validation still applies. No feature flag changes authorization, access controls or provider behavior.
