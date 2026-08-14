# Round 0005 Summary

## Description

Stand up an Asterisk SIP gateway so a phone call on the Cloco DID reaches voice agent 11, and record how it was done. The reference manual proposed a binary drop; this is built from source, deployed with Compose, and verified with real calls.

The deployment lives in the workspace repository (`deploy/asterisk/` and the new `asterisk` submodule). This repository's share is the document and this log — the dograh-side changes were rows in the running database, not code.

## Work done

- **`docs/shuwa/asterisk/deployment-latest.md`** — the deployment reference: architecture, the four fields that must agree with dograh, the security-group table, the three traps that were actually hit, a fault-isolating verification order, and how to diagnose a call that never arrives.
- **The deployment itself**, in the workspace repository: the `asterisk` submodule pinned at tag 22.9.0, `deploy/asterisk/` (Dockerfile, entrypoint, six config templates, `compose.yaml`, `Makefile`, `.env.example`), and the `Telephony` section added to the root `AGENTS.md`.
- **dograh configuration** (data, in the live database): extension `8000` → workflow 11, and the ARI endpoint moved to `http://10.100.0.67:8088`.

## Verification

A synthetic call first — `channel originate Local/8000@from-external` — which exercises the dialplan, Stasis, the media WebSocket and dograh's pipeline with no carrier and no phone. That is what caught the certificate bug before the number was live.

Then real calls, measured rather than reported working:

```
03:07:04  07076599410   answered, agent spoke (bot.wav rms 2282), caller hung up at 5.3s
03:13:54  07076599410   74s, 3331 RTP packets rx / 3325 tx, 0 lost, jitter 0.009
03:13:55  08047803450   ~65s, concurrent with the above
```

The 32-second carrier disconnect the manual warns about did not occur, which is what a 74-second call establishes.

## The three faults, and why each was invisible

- **`wss://` can never work with our certificate.** Asterisk compares certificate names with `strcasecmp` (`main/tcptls.c`, `check_tcptls_cert_name`, used for both the CN and the SAN path) and implements no wildcard matching, so `*.chiachair.com` cannot satisfy `dograh.chiachair.com`. The call answers and the caller hears silence, because the media WebSocket is built per call, after the caller is already on the line. Fixed by keeping the media plane on loopback (`ws://127.0.0.1:8000/...`), which is available because Asterisk runs with host networking.
- **The ARI endpoint was the host's own public IP.** Hairpinning works — but only for ports the security group opens, and 8088 must not be one. Measured from the api container: public IP times out, `10.100.0.67` connects.
- **`make build` did not recreate the container.** The entrypoint is baked into the image while the templates are bind-mounted, so an entrypoint fix needs a rebuild *and* a recreate. Two fixes appeared to do nothing before this was noticed.

## Deliberately not done

**The ARI endpoint was not changed when asked, and that was the right call.** Making it before an Asterisk existed would have disconnected dograh from Jo's VPS within 60 seconds and taken the live number down with no replacement. It was made once the gateway was up and verified.

## Outstanding

**Two calls that never arrived**, between the first working call and the ones that followed. No packet, no log line, no CDR row — so they never reached the instance. Everything ever received, signalling and media, came from `202.234.184.135`; `202.234.184.136` has never been seen. Either the security-group rule for the second SBC is wrong, or the rules were still propagating minutes after being added. Everything since has worked, including two concurrent calls, which favours the second. Cloco should be asked for the complete list of source addresses either way.

Also left running for the retest, and to be turned off: the PJSIP logger (verbose, and it writes caller numbers into the log) and a raw-socket watcher on 5060.

## Notes for future reference

- **Any SIP packet that reaches Asterisk produces a log line, accepted or not.** An INVITE from an unknown source logs `No matching endpoint found`. So silence in the log means the packet never arrived — it does not mean Asterisk ignored it. Established with a control probe from an unknown address, not assumed, and it is what turned "two calls failed" into a question about the security group in one step.
- **Security-group drops happen at the ENI**, so neither Asterisk nor a packet capture on the instance sees them. The absence of evidence has to be interpreted, which is exactly why the control probe was worth running.
- **A wrong host in a URL and a wrong certificate produce the identical symptom** — a call that answers and stays mute. Both were live possibilities here (`shuwa.chiachair.com` 404s the media path; the certificate is a wildcard), and only reading Asterisk's own error separated them.
- **Verify in an order that isolates faults**, and get a synthetic call working before involving a carrier. `channel originate Local/8000@from-external` exercises everything except the SIP leg, which meant the only unknown left at cutover was the carrier.
- **Render configuration at container start rather than bind-mounting files.** Compose binds a file by inode, so editing one in place leaves the container reading the old inode. Rendering also keeps the ARI password and the public IP out of git.
- **`envsubst` needs an explicit variable list.** Asterisk's own `${EXTEN}` lives in `extensions.conf` and must survive substitution.
- **An IP-identified trunk shows as `Unavailable`** and always will — it never registers. It says nothing about whether calls work.
