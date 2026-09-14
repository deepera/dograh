# Round 0013: The pipecat branch is named after the dograh-shuwa version

## User Prompts

### Rename the pipecat branch

I think we should change the pipcat branch name (both local and remote) to match the dograh-shuwa version such as shuwa-0.0.8.

## Assistant Summary

The pipecat fork's branch `shuwa/minimax-japanese` is renamed `shuwa-0.0.8`, the dograh-shuwa version whose round (0012) last changed pipecat; `.gitmodules` records the new name (provenance only — the pin is the commit) and `AGENTS.md` states the convention: a round that changes pipecat again renames the branch to its own version, locally and on the fork. The local rename is done; the remote side is the user's push (`git push -u origin shuwa-0.0.8`, then delete `shuwa/minimax-japanese` on the fork). Nothing deployed changes; the version stays shuwa-0.0.8.
