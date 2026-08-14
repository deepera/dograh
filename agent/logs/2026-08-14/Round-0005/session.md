# Round 0005: Deploy Asterisk as the SIP gateway to the voice agents

## User Prompts

### Initialize the round

Initialize a new round directory in this project.

### Understand and rewrite the requirements for the asterisk deployment

First, read the issue description (`tmp/issue-d.md`, in Chinese) and let me know the answer to the following questions:

1. Is asterisk an open source project? What is the github repository for it?
2. Is it possible to deploy asterisk from the github repository instead of the reference binary file?
3. Do we need to modify the code of this project to deploy asterisk?

*Answered: yes (GPLv2, `github.com/asterisk/asterisk`); yes, building from source is required rather than optional because `chan_websocket` needs ≥ 22.6 and Debian bookworm ships 20; and no — the fork already carries the ARI provider, the `ari_manager` and the `/ws/ari` endpoint, so the dograh side is configuration only.*

### Create the submodule and the deployment

Ok. I would like to create another submodule `asterisk` in the workspace root along with `dograh` and `dograh-shuwa`. Then create `deploy/asterisk` for the deployment of it in production using docker compose. Apply the configuration mentioned in the issue description and let me know what I need to do to complete the configuration enabling call voice agent 11 via the phone number.

### Confirm the dograh changes are configuration only

Does the dograh changes only update the configuration rather than the code?

*Answer: yes. Two changes, both data: point extension 8000 at workflow 11, and set the ARI Endpoint to the new host.*

### Make the dograh changes

Go ahead and make the two dograh changes.

*Only the first was made. The second was held back deliberately: changing the ARI Endpoint before an Asterisk existed would have disconnected dograh from Jo's VPS within 60 seconds and broken the live number with nothing to replace it.*

### What to send Jo

What information do I need to send to Jo for the next step?

### Deployment status

Have we deployed asterisk along with the dograh-shuwa?

*No — everything built and verified locally, nothing running yet.*

### AWS network rules

I would like to configure AWS network rules before deployment. Let me know which ports to open.

*Answered with the table now in the deployment document: 5060/udp from the two carrier IPs, 10000–20000/udp from anywhere, 8088 not opened at all because the ARI endpoint can use the private IP when co-located.*

### Deploy

The rules are added. Deploy asterisk now.

### Diagnose the failed calls

Jo has just tested calling in. The first time it connects but the following two failed. Check the reasons.

### Write the deployment document for later reference

Based on the experiment, write a deployment document in `docs/shuwa/asterisk/deployment-latest.md` for later reference. Ask me to review it. Then you will update the document based on my feedback.

### Commit

Both Jo and I get connected. No problem now. Commit the round.

## Assistant Summary

The deployment itself lives in the workspace repository (`deploy/asterisk/`, plus the new `asterisk` submodule pinned at tag 22.9.0); this repository's share of the round is the deployment document and this log. The dograh-side changes were data in the running database, not code — no source file in this repository was modified.

Three faults were found by calls rather than by review, and all three are written up symptom-first in the document: the media plane could never have worked over `wss://` because Asterisk compares certificate names with `strcasecmp` and our certificate is a wildcard; the ARI endpoint pointed at the host's own public IP, which does not hairpin on a port the security group correctly does not open; and `make build` was building images the running container never picked up, which made two entrypoint fixes appear to do nothing.

The document also records the diagnostic rule that settled the failed-call question — every SIP packet that reaches Asterisk produces a log line, so silence in the log means the packet never arrived — established with a control probe rather than assumed.
