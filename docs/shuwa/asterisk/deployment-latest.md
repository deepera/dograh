# Asterisk SIP gateway — deployment

**Deployed:** 2026-08-14 · **Round:** 0005 · **Status:** live, carrying calls from the Cloco DID
to voice agent 11.

This is the record of a deployment that was built, broken, fixed and then verified with real
calls. Every number and log line below is measured on this machine, not copied from a vendor
document — where the reference manual and the machine disagreed, the machine is what is written
here, and the disagreement is called out.

Secrets are not in this file. They live in `deploy/asterisk/.env`, which is git-ignored; the
`.env.example` beside it lists every field with the credential values stripped.

## Summary

| | |
|---|---|
| What it does | Translates a phone call (SIP/RTP from the carrier) into the WebSocket audio stream dograh speaks. It makes no other decisions. |
| Source | The `asterisk` submodule, pinned at tag **22.9.0**. Built from source: `chan_websocket` carries the media and does not exist before 22.6, and Debian bookworm ships 20. |
| Deployment | `deploy/asterisk/` — `docker compose`, `network_mode: host`, config rendered from templates at container start. |
| Image | `asterisk-dograh:22.9.0`, ~1.5 GB, single stage on `debian:bookworm-slim`. |
| Container | `asterisk-asterisk-1` |
| Public number | `05030660219` (Cloco) → extension `8000` → dograh workflow **11** |
| Host | `54.199.251.142` public / `10.100.0.67` private — the same instance that runs `deploy/shuwa`. |

## Architecture: two connections, opposite directions

```
caller → Cloco SBC 202.234.184.135 → Asterisk (host network) ⇄ dograh
                                        ▲                  │
                        control plane ──┘                  └── media plane
                        dograh dials IN to :8088           Asterisk dials OUT
```

Almost every failure in this deployment came from confusing these two, so they are worth stating
separately.

**Control plane — dograh dials in.** dograh's `ari_manager` opens an ARI WebSocket to Asterisk's
`:8088` with BasicAuth, and re-reads its configuration every **60 seconds**, restarting the
connection when anything changed. It registers the Stasis application, which is why
`ari show apps` being empty always means "dograh has not connected", never "Asterisk is broken".

**Media plane — Asterisk dials out.** Per call, `chan_websocket` opens a WebSocket to dograh's
`/api/v1/telephony/ws/ari` and streams ulaw both ways. It is created fresh for each call, so a
misconfiguration here produces a call that rings, answers, and stays silent — the connection fails
after the caller is already on the line.

Four fields must agree across the two systems, and a mismatch in any of them is silent:

| `deploy/asterisk/.env` | dograh Telephony configuration |
|---|---|
| `ARI_APP_NAME` | App Name — also the ARI username **and** the `Stasis()` argument in the dialplan |
| `ARI_APP_PASSWORD` | App Password — a shared secret typed into both sides, **not** a dograh `dgr_` API key |
| `WS_CLIENT_NAME` | WS Client Name — also the section name in `websocket_client.conf` |
| (the host's address) | ARI Endpoint — see *The ARI endpoint must be the private IP* below |

The real phone number never appears in dograh. dograh maps the **extension** `8000` to a workflow;
Asterisk's dialplan is what turns the DID into `8000`.

## Deploying

```bash
cd deploy/asterisk
make init         # writes .env from .env.example
$EDITOR .env      # EXTERNAL_IP and ARI_APP_PASSWORD are the only values that are yours
make build        # builds the image, then recreates the container
make verify       # ARI app, SIP endpoints, dialplan, listening socket
```

`make build` takes roughly 15 minutes on a cold cache — it compiles Asterisk with bundled jansson
and pjproject. The Dockerfile fails the build if `chan_websocket.so` is absent afterwards, so a
menuselect that silently dropped the module cannot reach production.

Configuration is **rendered at container start**, not bind-mounted per file. `docker-entrypoint.sh`
runs `envsubst` over `/etc/asterisk/templates/*.conf.template` with an **explicit variable list**,
which matters: Asterisk's own `${EXTEN}` lives in `extensions.conf` and must survive substitution.
Rendering also keeps the ARI password and the public IP out of git.

Bind-mount the **directory**, never individual files: Compose binds a file by inode, so editing a
bind-mounted file in place leaves the container reading the old inode, and the config you are
looking at is not the config that is running.

### The `.env` fields

Only `EXTERNAL_IP` and `ARI_APP_PASSWORD` are per-machine; the rest are correct as they ship.

- `EXTERNAL_IP` — the host's **public** IP. It becomes `external_signaling_address` and
  `external_media_address`, so SIP advertises it rather than the private `10.100.0.67`. Wrong value
  → the call connects and carries no audio.
- `SIP_DID` — the DID, used as `contact_user` on the trunk endpoint. Without it every call
  disconnects at **32 seconds** (the carrier's re-INVITE has nowhere to go). Verified absent as a
  problem here: a 74-second call completed normally.
- `SIP_TRUNK_IP_1` / `_2` — the carrier's SBCs, matched by `identify`. An IP trunk never registers,
  so `pjsip show endpoints` reporting `Unavailable` is correct and not a fault.
- `TEST_EXTENSION_PASSWORD` — optional softphone extension `6001`. Empty disables it entirely; the
  entrypoint writes an empty file rather than an endpoint with a blank password.

## AWS security group

UFW is **inactive** on this host, so the security group is the only filter. Docker's iptables rules
would bypass UFW anyway for published ports, but Asterisk uses host networking, so this is simply a
host with no local firewall.

| Port | Protocol | Source | Notes |
|---|---|---|---|
| 5060 | UDP | `202.234.184.135/32`, `202.234.184.136/32` | SIP signalling. Two rules, not a range. |
| 10000–20000 | UDP | `0.0.0.0/0` | RTP. The carrier's media IPs are not contractually fixed; narrow it if Cloco will name a network. |
| 8088 | TCP | **do not open** | See below. |
| 22 | TCP | as before | unchanged |

Outbound needs 80/443 during the build. It does **not** need anything for the media plane, because
that stays on loopback.

## Three traps this deployment actually hit

Each of these was found by a failing call, not by review. They are recorded with the symptom first,
because the symptom is what you will have.

### 1. `wss://` can never work with our wildcard certificate

**Symptom:** the call answers, the caller hears silence, and dograh logs
`ChannelDestroyed … cause=3 (No route to destination)` about a second in.

**Cause:** Asterisk compares certificate names with `strcasecmp` — `main/tcptls.c`, function
`check_tcptls_cert_name`, and it is used for both the CN and the SAN path. It implements no wildcard
matching at all. Our certificate is `*.chiachair.com`, so it can never satisfy
`dograh.chiachair.com`, and the TLS handshake fails before the WebSocket exists:

```
ERROR tcptls.c:255 handle_tcptls_connection: Certificate common name from peer
      '54.199.251.142:443' did not match (dograh.chiachair.com)
WARNING res_websocket_client.c:333: Websocket connection to
      wss://dograh.chiachair.com/api/v1/telephony/ws/ari failed after 4 tries
```

**Fix, co-located:** don't use TLS or the public hostname. dograh's API publishes on
`127.0.0.1:8000` and Asterisk runs with host networking, so the media plane goes over loopback:

```
DOGRAH_WS_URI=ws://127.0.0.1:8000/api/v1/telephony/ws/ari
```

No TLS handshake per call, no hairpin through the public IP, nothing added to the security group,
and no certificate to expire.

**Fix, separate host:** `wss://dograh.chiachair.com/api/v1/telephony/ws/ari` with
`verify_server_hostname = no`, which the template already carries. The certificate chain is still
verified; only the name check — the one Asterisk cannot do correctly — is skipped. The entrypoint
derives `tls_enabled` from the URI scheme so the two can never disagree.

**Also:** the host must be `dograh.chiachair.com`. `shuwa.chiachair.com` serves the AICall demo app
and returns 404 for this path, which produces the same silent call for a different reason. The
reference manual names the wrong host here.

### 2. The ARI endpoint must be the private IP

**Symptom:** `ari show apps` is empty; dograh logs a connection attempt every 60 seconds and never
succeeds.

**Cause:** the endpoint was `http://54.199.251.142:8088`. A container on this host reaching the
host's own public IP hairpins out to the internet gateway and back, so it only works for ports the
security group opens — and 8088 must not be open. Verified from the dograh api container:

```
54.199.251.142:8088  -> TimeoutError
10.100.0.67:8088     -> connected
```

**Fix:** `http://10.100.0.67:8088`. dograh picked it up on its next 60-second refresh:

```
[ARI org=2] Config 1 changed for org 2, reconnecting...
[ARI org=2] WebSocket connected to http://10.100.0.67:8088
```

The control plane then never leaves the instance, and 8088 stays closed to the internet. Note that
hairpinning itself works — `https://dograh.chiachair.com` resolves to the public IP and is reachable
from both bridged and host-network containers, because 443 *is* published. The failure was the
closed port, not the hairpin.

### 3. `make build` did not recreate the container

**Symptom:** a fix to `docker-entrypoint.sh` appears to do nothing, twice.

**Cause:** the entrypoint is baked into the image (`COPY --from=deploy`), so editing it needs a
rebuild — but `make build` only built. The container went on running the old image. Templates under
`config/` are bind-mounted and *do* take effect on `make restart`; the entrypoint does not. Those
two facts together are the whole trap.

**Fix:** `make build` now recreates the container, matching `deploy/shuwa`'s target.

## Verifying, in the order that isolates faults

Each step assumes the one before it passed. This ordering is what let the media-plane bug above be
found without a phone.

**1. The modules exist.**

```bash
make cli ARGS="module show like websocket"   # chan_websocket.so, res_websocket_client.so Running
```

**2. Config rendered as intended** — substitution happened, and `${EXTEN}` did not.

```bash
make cli ARGS="dialplan show from-external"
#   '8000' => Stasis(test@zhhhr.com)          <- ARI_APP_NAME substituted
#   '_X.'  => NoOp(Inbound ${EXTEN} -> 8000)  <- Asterisk's own variable preserved
```

**3. The control plane is up** — this is dograh's side, not ours.

```bash
make cli ARGS="ari show apps"       # must list the App Name
```

**4. A synthetic call, with no carrier and no phone.** This exercises the entire path from the
dialplan through Stasis, the media WebSocket, and dograh's pipeline:

```bash
make cli ARGS="channel originate Local/8000@from-external application Wait 25"
docker logs shuwa-api-1 --since 60s | grep -E "Stasis|bridge|run "
```

A healthy run reads: `StasisStart` → `Created external media channel` → `Bridge … created with
channels` → `WebSocket connected for ari provider` → `Starting pipeline`. Trap #1 was caught
precisely here — the bridge queued and the external channel died a second later.

**5. A real call.** Then read the CDR, which records every call Asterisk saw:

```bash
docker compose exec -T asterisk cat /var/log/asterisk/cdr-csv/Master.csv
make cli ARGS="pjsip show channelstats"     # during the call: Rx/Tx counts, loss, jitter
```

Measured on the calls of 2026-08-14, agent 11: a 74-second call showed **3331 packets received,
3325 sent, 0 lost, 0.009 jitter**, and two concurrent calls ran cleanly.

## Diagnosing a call that does not arrive

The single most useful fact, established by experiment rather than assumption:

> **Any SIP packet that reaches Asterisk produces a log line, accepted or not.** An INVITE from an
> unknown source logs `No matching endpoint found`. So silence in the log means the packet never
> arrived — it does not mean Asterisk ignored it.

Confirm that on any given day with a probe from an address Asterisk does not know:

```bash
# expect: 401 Unauthorized, plus a "No matching endpoint found" line in the log
python3 - <<'EOF'
import socket
msg = (b"OPTIONS sip:asterisk SIP/2.0\r\nVia: SIP/2.0/UDP 10.100.0.67:15060;branch=z9hG4bK-probe\r\n"
       b"From: <sip:probe@10.100.0.67>;tag=p1\r\nTo: <sip:asterisk@10.100.0.67>\r\n"
       b"Call-ID: probe@10.100.0.67\r\nCSeq: 1 OPTIONS\r\nMax-Forwards: 70\r\nContent-Length: 0\r\n\r\n")
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("0.0.0.0", 15060)); s.settimeout(4)
s.sendto(msg, ("10.100.0.67", 5060))
data, addr = s.recvfrom(2048)
print(addr, data.decode(errors="replace").splitlines()[0])
EOF
```

For the full SIP trace including source addresses — verbose, and it writes caller phone numbers to
the log, so turn it off afterwards:

```bash
make cli ARGS="pjsip set logger on"
make cli ARGS="pjsip set logger off"
```

Security-group drops happen at the ENI, before the instance, so neither Asterisk nor `tcpdump` sees
them. When you need to distinguish "never sent" from "dropped at the ENI", a raw socket on the host
records every UDP packet on 5060 whatever its source, and its silence during a failed call is
evidence the packet was dropped upstream. `tcpdump` is not installed on this host.

## Open item: two calls that never arrived

On 2026-08-14 the first test call worked (03:07:04, answered, agent spoke, caller hung up at 5.3s),
the next two failed, and the two after that worked — including two concurrently.

The two failures produced **no packet, no log line, no CDR row**. By the rule above, they never
reached the instance. Every packet this deployment has ever received, signalling and media, came
from **202.234.184.135**; `202.234.184.136` has never been seen.

Two candidates remain, and they are distinguished by evidence we do not hold locally:

1. **The security group rule for `202.234.184.136/32`** is missing or mistyped, and Cloco round-robins
   between its SBCs. This would fail exactly this way — silently, with nothing to log.
2. **The rules were still propagating.** They were added minutes before the first test, and
   everything since has worked, which fits.

Ask Cloco for the complete list of SBC source addresses either way; two were given, and a third
would fail identically.

## Operational notes

- **Docker log rotation is configured** (`max-size 50m`, `max-file 3`). Asterisk is verbose, and
  with the PJSIP logger on it is very verbose.
- **The sample-config noise at start-up is not a fault.** `cdr_custom`, `cel_sqlite3_custom` and the
  AEL samples fail to load because `make samples` installs configs for modules we do not use. Filter
  them out before reading the log for real errors.
- **`pjsip show endpoints` shows the trunk as `Unavailable`.** An IP-identified trunk never
  registers. This is normal and says nothing about whether calls work.
- **dograh's concurrency cap** is per-organisation and logged on every call
  (`Acquired concurrent call slot … active_calls=1/10`). Two concurrent calls have been verified.
- **Restarting Asterisk drops calls in progress** and takes ~10 seconds to be ready; dograh
  reconnects on its own within 60 seconds.
