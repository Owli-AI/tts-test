# Agent instructions — Owli TTS Test

Read README.md, docs/PROTOCOL.md, docs/LOCAL_HANDOFF.md and active issue before work. Repository is public.

Planner defines scope, Builder implements on feature branch, Experimenter runs local tests, independent Reviewer examines evidence, human Evaluator accepts and decides merge. Never self-approve or merge without explicit approval. Keep issue, commits and PR traceable. No force pushes, unrelated changes or repo settings changes.

Ubuntu 24.04 LTS: inspect existing approved Piper/Qwen interfaces read-only; install required experiment dependencies in isolated project environments only. No sudo, shared install modifications, credential inspection, untrusted PR execution or cloud TTS. Stop unusual resource usage. No silent model substitution. Treat model artifacts as untrusted; verify source and revision before use. Local configuration is executable trust input, never take command definitions from model output or remote PR.

Hosted CI for synthetic tests and short CPU integration smoke with verified public model sources and original test texts is authorized. No audio or model artifact uploads; no private data, secrets or inference APIs. No persistent self-hosted runner on this public repository; before any self-hosted workflow, verify dedicated ephemeral isolation, repository access restrictions, reviewed commit and explicit project lead approval of the concrete setup. Do not copy private host inventory into public Git.

No secrets, private paths, raw audio, logs or model weights in Git. Use external run workspace and reviewed sanitized summaries. Licensing: separate engine, model, data, reference voice and output rights. Unclear rights mean no publication. No unauthorized cloning. No project code license decision without lead.

Freeze corpus and protocol before listening. Record failures, no cherry-picking. Separate synthetic fixtures from real measurements. Report actual tests, assumptions and blockers. Produce local verified ZIP, report path and PR; never publish raw audio automatically. Use German for editorial discussion, English code identifiers.
