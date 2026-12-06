# csyn-consensus-prod — Tasks

Durable task state + cross-repo decision pointers for the Consensus ledger
**prod** workloads repo (split from `csyn-consensus-infra` under CONSPLIT2).

## Decision pointers
- [decision-pointer] CONSPLIT1 → owner: cs/cloud-syndicate-platform/docs/everforge-readiness/decisions/2026-06-16-split-consensus-infra-repo.md
- [decision-pointer] CONSPLIT2 (always-split: practice in csyn-consensus-infra; prod regulated in this repo) → owner: cs/cloud-syndicate-platform/docs/everforge-readiness/decisions/2026-06-20-always-split-consensus-repos.md · index: ~/.ai-decisions.md
- [decision-pointer] CONSVAL1 → owner: cs/cloud-syndicate-platform/docs/everforge-readiness/decisions/ (CONSVAL1)
- [decision-pointer] CONSVAL2 (multi-region validator expansion — EverForge managed-validator product, CS anchor customer; SG asia-southeast1 first, EU deferred; firm geo-nodes in ledger/prod/validators; public-data-only ⇒ outside FedRAMP boundary; extends CONSVAL1+TOPO2) → owner: cs/cloud-syndicate-platform/docs/everforge-readiness/decisions/2026-06-21-multi-region-validator-expansion.md · index: ~/.ai-decisions.md

## Public surfaces — A1 trust card + D2 health

- **Decision:** Ship **A1** then **D2**; defer **C**. **A is OpenTofu** in `cloud-syndicate-platform/shared/www`.
- **Prospect URL:** `https://validator1.cloudsyndicate.io/` — not an explorer per-key URL.
- **VHS / XRPScan:** ripple/validator-history-service#509 merged 2026-09-21. Re-check the master-key URL before treating the page as broken. Issue #503 may still be open.
- **Verify (re-run; do not freeze):**
  ```bash
  curl -sS -o /dev/null -w "%{http_code}\n" https://validator1.cloudsyndicate.io/
  curl -sS -o /dev/null -w "%{http_code}\n" https://validator1.cloudsyndicate.io/health.html
  curl -sS https://validator1.cloudsyndicate.io/status.json
  ```
- **C:** deferred

## Receive-brief (next session)

Do **not** start: xrpld 3.4.1 build, practice pin, prod recreate, publisher 1.0.3, another pass on the validator page copy, deleting `dev-rippled-pre-341-data-20260926-1505`, another `apply.yml` / `network-visibility.yml` dispatch for the external-visibility alert, or another apply / reset for `pr:81` (egress levers, live 2026-11-08). The prod rollback snapshot is `validator-pre-recreate-20261108-1837`; the 341 prod snaps were deleted 2026-11-08.

The one-week egress check is done (2026-11-16): levers stay on; the only open item is the optional relay attribution, which needs a named IAP approval. Logging is cut (2026-11-16): xrpld noise excluded (`pr:91`) and VPC Flow Logs off (`pr:92`), cost-table rows. The four idle dev lanes were parked in `csyn-consensus-infra` (#95). Region and CUD are done: the 3-year resource N2D CUD in us-south1 is ACTIVE (cost table row). Network tier: Standard since 2026-11-16 16:35Z (`pr:89`); the open item is the one-week egress cost check in the Egress levers section. 34.174.33.70 (Premium) stays reserved for rollback. 3.4.0 and older recreate snaps were deleted 2026-09-26. Practice VM `csyn-ldg-dev-rippled` was stopped (TERMINATED). The alert is the checked `pr:36` row under Next.

Public page copy is shipped in `cloud-syndicate-platform` (`pr:253`, `pr:254`, main `b146aa3`). Do not put Google Cloud or another infrastructure provider back on https://validator1.cloudsyndicate.io/. EverForge Consensus stays, as the managed service only. `health.html` was not rewritten.

Re-verify before acting:
```bash
curl -sS https://validator1.cloudsyndicate.io/status.json
gcloud logging read 'logName="projects/csyn-ldg-validator-prod/logs/gcplogs-docker-driver" AND jsonPayload.message:"Application starting. Version is"' --project=csyn-ldg-validator-prod --limit=1 --freshness=30d --format="value(timestamp,jsonPayload.message)"
gcloud compute snapshots list --project=csyn-ldg-validator-prod --format='table(name,status)'
gcloud compute instances describe csyn-ldg-dev-rippled --project=csyn-ldg-svc-rippled-dev --zone=us-south1-a --format='value(status)'
```

Leftover: the only prod snapshot is `validator-pre-recreate-20261108-1837` (pre-egress-levers rollback); re-list with `gcloud compute snapshots list --project=csyn-ldg-validator-prod`. `SingleAssetVault` (XLS-65) was not voted; LendingProtocol does not enable without it. `health.html` is unchanged. The external-visibility alert is closed under Next; do not start it.

## State (post-CONSPLIT2)
- This repo owns `ledger-workloads/validator-prod` + future prod/mainnet roots only.
- Practice/testnet in sibling `csyn-consensus-infra`.
- WIF + principalSet registered in substrate (ID 1275266028).
- Same `ledger-apply` SA (folder-scoped).
- State: `csyn-tf-state` + `ledger-workloads/validator-prod` prefix (no migration).

## Live validator validation — 2026-06-20 (Claude, read-only gcloud/REST evidence)
The mainnet validator was **already applied from the sibling repo before the split**
(state never migrated — `csyn-tf-state/ledger-workloads/validator-prod`, serial 29,
49 resources). It is **live and healthy**. CONSVAL1 shape + readiness rows verified:

- **Node IS validating mainnet** — Cloud Logging (gcplogs): `mode: proposing`,
  "Advancing accepted ledger to 105054543 with >= 28 validations"; logs fresh <10m.
  The dev #11 silent-log fix works (`[debug_logfile]=/dev/stdout` + `enable_gcplogs`).
- **VM (CONSVAL1):** `csyn-ldg-validator` RUNNING, n2d-highmem-8, us-south1-a,
  provisioningModel=STANDARD (never Spot), onHostMaintenance=MIGRATE, automaticRestart,
  Shielded (secureBoot+vTPM+integrity), confidential=absent (by design). ✓
- **Disks:** pd-ssd boot 20 / data 150, both CMEK = `ledger-validator-disk-hsm`. ✓
- **HSM crown-jewel:** disk key + secret key (`ledger-validator-secret-hsm`) both
  protectionLevel=**HSM**, ENABLED (keyring `everforge-validator-hsm-us-south1`,
  csyn-kms). Secret `validator-token` user-managed regional replica, HSM-CMEK. ✓
- **Signing surface:** `[validator_token]` NOT on disk — injected at boot from SM;
  node SA `csyn-ldg-validator-prod-sa` holds secretAccessor only (least-priv). ✓
- **rippled.cfg:** peer_private=1 (NOT relaxed like dev), admin RPC 127.0.0.1 only,
  network_id main, UNL statically pinned, 5 fixed hubs (zaphod added, PR #9), log_level info. ✓
- **Perimeter:** egress DENY-floor @65534 + only tcp:51235 (P2P) & tcp:443 (VIP);
  ingress only IAP-range→22 and P2P 0.0.0.0/0→51235. No public admin/RPC/WS. ✓
- **Reserved P2P EIPs** `csyn-ldg-validator-p2p` 34.174.33.70 (Premium, rollback anchor) and `csyn-ldg-validator-p2p-std` 34.0.146.147 (Standard); which one is attached: `gcloud compute addresses list --project=csyn-ldg-validator-prod --format='table(name,address,networkTier,status)'`. Monitoring: **12 alert policies in code**
  (10 live: down/secret-fail/stuck/poller-down/2×amendment/4×UNL; **+2 from PR #19** —
  `validator_not_proposing` PAGE + `validator_low_peers` WARNING — merged to `main`
  2026-06-30 but **NOT live until `apply.yml` is dispatched**). Channel pete@cloudsyn.net
  (verificationStatus None — confirm email verified).

### Known-deferred / gaps (not validator defects)
- **Poller (agreement monitoring) is STAGED** — `poller_image_digest=""`, no Cloud
  Run job. The 2 poller-derived alerts (agreement-degraded, poller-down) have no
  data; log-based alerts (down/stuck) are live. Deploy poller to close the gap.
- Notification channel email verification = None — confirm Pete's email is verified
  or alerts won't deliver.

## Repo operability — FIXED on branch `feat/modules-by-tag` (Claude 2026-06-20)
CONSPLIT2 split was incomplete; the controllable parts are now resolved:
- **Modules by tag.** `validator.tf` now git-sources `ledger-service` + `ledger-node`
  from the sibling `csyn-consensus-infra@v0.1.0` (tag cut at b0f422b; one home =
  sibling). ledger-service transitively pulls `service-project` from
  cloud-syndicate-platform@v0.1.0.
- **CI app-token** (plan.yml + apply.yml) now scopes BOTH `cloud-syndicate-platform`
  and `csyn-consensus-infra` (two git insteadOf rewrites, one installation token).
- **Lock restored.** `.terraform.lock.hcl` recovered from sibling pre-split history
  (google/google-beta 6.50.0, time 0.14.0) — not relocked under the mirror (rule #9).
- **DRIFT-CHECK CLEAN.** Local `tofu init` (modules resolve by tag; providers from
  the CS mirror, verified-checksum) + `tofu plan` → **"No changes. Your
  infrastructure matches the configuration."** across all 49 resources. Live == code.

## CI enablement — DONE + VERIFIED (2026-06-20)
- **Substrate applied (Pete-confirmed, flight-control).** PR #204
  (cloud-syndicate-platform) applied two bootstrap roots: `wif/` (6 add → creates
  `gh-csyn-consensus-prod-{plan,apply}` providers + SAs) and
  `bootstrap/org-foundation/` (1 add → the `ledger-apply` principalSet binding).
  Verified live: `ledger-apply` now trusts **both** csyn-consensus-infra AND
  csyn-consensus-prod.
- **All 4 GitHub secrets set** on csyn-consensus-prod: `WIF_PROVIDER_PLAN/APPLY`
  (from the new providers), `MODULE_READER_CLIENT_ID` (Iv23li…), `MODULE_READER_APP_PRIVATE_KEY`.
- **GitHub App** `csyn-module-reader` confirmed installed on the module repos.
- **END-TO-END CI GREEN.** PR #1 plan re-run → all jobs success; CI plan comment:
  **"No changes. Your infrastructure matches the configuration."** PR #1 MERGEABLE/CLEAN.

## Incident recovery — 2026-07-31 peer isolation (proposing restored)

**Symptom:** public agreement cliff (`12.38%` day on validations.xrpl.org / xrpscan
`agreement_1h → 0.00000`); sidecar `proposing=false peers=0`; mode `connected`.
**Not** amendment-blocked; `unl_active=1` throughout.

**Root cause:** thin `[ips_fixed]` peer set fully isolated (`peer_private=1`, no
discovery). Both live hub sessions dropped ~2026-07-31 03:35–05:35 UTC; node could
not rejoin. Contributing process debt: PR #23 peer curation **merged 2026-07-24 but
never applied**; VM last started **2026-06-18** so staged zaphod / distributedagreement
never loaded into the running daemon (`metadata ≠ live`).

**Recovery (ops, no new PR):**
1. Applied already-merged #23 via `apply.yml` run
   https://github.com/csyn-portfolio/csyn-consensus-prod/actions/runs/30667187410
   (success) → metadata `ips_fixed` = r.ripple.com, hub.xrpl-commons.org,
   hubs.xrpkuwait.com, zaphod.alloy.ee, hub.distributedagreement.com (sahyadri dropped).
2. Snapshot `validator-pre-recreate-20260731-2136` (data disk, READY).
3. `gcloud compute instances reset csyn-ldg-validator` (boot ~21:38 UTC).
4. Sync-soak: peers→2 within ~1m; `proposing=true` by ~21:44 UTC (~6 min post-boot).
   Sidecar: `ok proposing=true amendment_blocked=false peers=2`.

**Validation evidence (read-only):** Monitoring custom metrics + sidecar
`jsonPayload.message` + xrpscan API. SSH blocked in this session harness — on-box
`server_info`/`peers`/`validators` still recommended for peer identity inventory.

**Still open (structural):** CS-operated peer node for ≥8. Public multi-path pin
([PR #26](https://github.com/csyn-portfolio/csyn-consensus-prod/pull/26)): hostnames
+ measured extra IPs (IAP peers inventory 2026-07-31: 2 stable keys — Ripple +
DA; zaphod/kuwait flap post-handshake).

### Alerting follow-up (why the page felt "missing")
Email **did** deliver to `pete@cloudsyn.net` from `alerting-noreply@google.com`:
LOW PEERS open 2026-07-30 20:02 PDT; NOT PROPOSING open 21:29 PDT; many flappy
STUCK open/resolve pairs all day. Failures were noticeability, not delivery:
- not-proposing omitted `severity` → subject `[ALERT - No severity] proposing 5m-mean…`
- stuck at 15m flapped and buried the page
- Slack second path still gated on Pete token
Harden PR (#25): severity CRITICAL/WARNING + `PAGE:`/`WARN:` prefixes on
**condition display names** (default Monitoring subject form — do **not** set
`documentation.subject`, which can hide ALERT/RESOLVED); stuck → 30m WARNING.
Apply after merge.

## xrpld 3.2.1 upgrade (2026-08-01) — LIVE on prod

**Gate:** Claude r1 **MERGE-WITH-FIXES** (dual-gate; builder Grok) + incident recovery.
- Build: https://github.com/csyn-portfolio/csyn-consensus-infra/actions/runs/30714125224 — `sha256:e664d4c5…`, smoke `xrpld version 3.2.1`.
- Dev soak: svc-rippled-dev on 3.2.1 (SAME digest invariant).
- First prod attempt failed (corrupt overlay2 extract → `exec format error`); emergency 3.2.0 rollback; layerdb orphan purge + clean re-pull with size-proof; container cutover to 3.2.1.
- [x] Live cutover PASS (~4m): `proposing` + `pubkey_validator=nHUQEd51…` + peers≥9 + complete_ledgers advancing + `xrpld version 3.2.1`.
- [x] Snapshots taken at cutover: `validator-pre-321-{boot,data}-20260801-1917`
  (deleted 2026-08-05 after soak + keep-latest policy; see cost audit).
- [x] Metadata re-pin e664d4c5 — PR #31 merged + apply; staged == live; reboot-safe.
- [x] Final ops check 2026-08-01 ~20:53 UTC: proposing, peers 5–7, sidecar proposing=true, amendment_blocked=false.
- Lesson: after any image pull on COS, **assert binary sizes** (`bash`/`xrpld` non-trivial ELF) before cutover; purge orphan `layerdb` entries if pull fails mid-register.

## Scanner-invisibility investigation — 2026-08-04 (root cause NOT established)

**Trigger:** "the XRPL scanners are not seeing our validator." **Verdict: the
validator is healthy and validating; the two registries re-queried this session
(xrpscan, VHS) both fail to show it current; the reason is NOT established.**

> [!IMPORTANT]
> **Retraction.** The version of this entry merged in `pr:34` concluded the ongoing
> staleness was "specific to xrpscan's domain-verified non-UNL path." **That is
> withdrawn.** The withdrawal rests on **one** leg, re-queried this session: VHS
> returns no record for the key at all, and an ingest break inside xrpscan cannot
> account for a *different* registry that has no row to freeze. (xrpscan's own
> freeze is consistent with the withdrawn conclusion and is not evidence against
> it — it is the observation that conclusion was built on.) A third data point
> (bithomp, stale from an unrelated date) points the same way but comes from the
> **prior session and could not be re-executed here**, so it is not load-bearing.
> The cohort observations
> below are retained as measurements; the conclusion drawn from them is not.

**Rule (unchanged, and the one durable output):** a registry (`xrpscan`,
VHS/`data.xrpl.org`, bithomp, livenet) is INFORMATIONAL and cannot be a sole
PASS/FAIL gate. Never open an incident, and never gate a recreate, on registry
`last_seen`. The external check is the `validations` stream across **>= 2
independent feeds** — `tools/network-sees-validator.mjs`.

### Node health — re-verified, not inferred

- `OBSERVED: node tools/network-sees-validator.mjs --seconds 70` @ 2026-08-04
  ~15:52 UTC → SEEN on **3/3** independent feeds (`xrplcluster.com`,
  `s2.ripple.com`, `xrpl.ws`), 17 validations each on an unbroken run of 17
  ledgers.
- `OBSERVED: node tools/network-sees-validator.mjs --seconds 70` @ 2026-08-04
  ~14:0x UTC → SEEN on the same 3/3 feeds, 17-18 validations each on an unbroken
  run of 17-18 ledgers. Two independent runs ~1.8h apart, same outcome.
- `OBSERVED: server_info / validators / validator_info via IAP` @ 2026-08-04
  ~12:35 UTC → `proposing`, `pubkey_validator` = our master key,
  `validated_ledger` current, `validator_list {count 2, status active}`,
  `amendment_blocked false`, manifest seq 4 byte-identical to xrpscan's.
- `EXCLUDED: single-path-only propagation` by the 3/3 multi-feed result.
  Independent public feeds — strong multi-path evidence, not a full-mesh proof.
- `EXCLUDED: amendment-block, UNL expiry, key/manifest divergence, current peer
  isolation, inbound firewall as causes of NON-VALIDATION` — RPC and `nc` evidence
  in the `pr:34` discussion. Scoped deliberately: this says the node is validating
  now, not that peer topology is irrelevant to the registry question or to the
  2026-07-31 outage.

### Registry state — xrpscan + VHS re-verified here, bithomp carried forward

- `OBSERVED: curl -sL https://api.xrpscan.com/api/v1/validatorregistry` @
  2026-08-04 ~15:52 UTC (note `/api/v1/validators` 302s to this) → our row
  `last_seen 2026-08-01T22:02:50.828Z`, `ledger_index 106007196`, version 3.2.1,
  domain `validator1.cloudsyndicate.io`. **Byte-identical `last_seen` to the
  ~13:45 UTC read ~2h earlier; ~66h stale as of this read.**
- `OBSERVED: curl https://data.xrpl.org/v1/network/validator/<key>/reports` @
  2026-08-04 ~15:52 UTC → `{"result":"success","count":0,"reports":[]}`.
  `SEARCHED: .../v1/network/validators` (305 rows) same minute for our master key
  → **absent**. So VHS currently holds **no row and no reports** for us — a
  different failure from a stale row. Controls read the same day: UNL 1930
  reports, non-UNL 308.
  `OPEN:` whether VHS ever held a record. The two calls above read **present**
  state; no VHS history endpoint was queried, so "never" is not earned here.
- `OBSERVED: bithomp validator lookup, exact endpoint unrecorded` @ 2026-08-04
  ~14:xx UTC (**prior session, not re-executed here**) → stale since **2026-07-31T02:45**, still advertising version **3.2.0** —
  a version we left on 2026-08-01 (see the 3.2.1 pin above), i.e. a different
  freeze date from xrpscan's.
  `not observable: https://bithomp.com/api/cors/v2/validators returns HTTP 403`
  unauthenticated, and `https://bithomp.com/validator/<key>` returns HTTP 204 with
  a 0-byte body (client-rendered). Treat this bullet as corroborating only. For
  what the retraction is licensed by, read the Retraction callout above — this
  bullet does not restate it.

### Cohort measurements (retained; the conclusion built on them is withdrawn)

- `OBSERVED:` the ~13:45 UTC xrpscan fetch → cohort freshness: UNL 35/35 fresh;
  UNL-with-domain 29/29 fresh; non-UNL WITHOUT domain 74/162 fresh; **non-UNL WITH
  domain 0/108 fresh.** Ours is non-UNL with domain.
- `OBSERVED:` same fetch → **49 of those 108 froze inside the 2026-08-01T22:00Z
  hour** across unrelated operators: `xrpsync.com` 22:03:40, `xrplvalidator.alloy.ee`
  22:03:40, **ours 22:02:50**, `zerp.cloud` 22:05:20, `xrpltool.com` 22:05:51; a
  further 37 froze together at 2026-07-30T09Z. `INFERRED:` that geometry is
  incompatible with 49 independent node faults — mixed versions freezing in the
  same minute, `ledger_index` still advancing across the window, and the domainless
  non-UNL and UNL rows on the SAME registry continuing to update. It is not
  evidence that all 108 nodes were healthy; only ours has multi-feed proof.
- `EXCLUDED: H5 "an upstream feed shared by BOTH registries is still stale"` by
  cross-registry divergence @ 2026-08-04 ~14:2x UTC: `zerp.cloud` and
  `xrplvalidator.alloy.ee` frozen on xrpscan at 2026-08-01T22:0x yet LIVE on VHS,
  `current_index` 106066864/106066865, `agreement_1h` 1.00000 / 0.99784.
- `EXCLUDED: peer-crawl invisibility as the discriminator for the xrpscan cohort
  freeze` — the privacy flag is forced for every validator (below), so all 108 are
  equally uncrawlable; it therefore does not distinguish the 162 domainless non-UNL
  rows that update from the 108 domain rows that do not. **Scope note:** this rules
  crawl-invisibility out as the *split* explanation for the cohort freeze; it does
  not rule out a crawl-related contribution generally, and says nothing about our
  own absence from VHS.

### What remains open

- `OPEN:` **root cause.** Nothing observed so far is confirmed as the cause; the
  candidates below are open, not eliminated.
- `OPEN:` candidate — **our node was under-observed because it was hard-private:
  zero inbound, no discovery, reachable only by the peers it dialled out to.**
  Stated in the past tense on purpose: that posture ended when `peer_private 0` was
  applied on 2026-08-04, so the condition the hypothesis names no longer holds and
  the hypothesis can no longer be tested as stated. What can be watched instead is
  whether registry freshness changes now — see "The uncontrolled discriminator has
  now run" below, and its warning that this is not a controlled test. Note this is the *narrow* claim
  about our node, not the general one below.
- `EXCLUDED (still holds): "registries lag non-UNL validators as a class"` by the
  same-registry cohort table — 74/162 domainless non-UNL rows fresh on the xrpscan
  fetch, and VHS non-UNL controls carrying 308 reports. Silence about **us** on VHS
  does not touch those controls. The general exclusion stands; only
  the narrower per-node hypothesis above is open.
- `OPEN: H5b "a shared event at freeze ONSET (2026-08-01T22:0x)"` — the
  cross-registry discriminator ran at the ~14:2x UTC check, ~64h after onset, and
  cannot reach back; no VHS `last_seen` history at onset is available to us.
- `INCONCLUSIVE:` the intended discriminator (IP-resolvability vs registry
  freshness across the cohort) **returned n=0 in the comparison cohort and never
  actually ran.** Not evidence either way.
- **The uncontrolled discriminator has now run.** `peer_private 0` was applied and
  loaded on 2026-08-04 (see the post-apply section below), which varied this
  candidate's variable — inbound reachability and discovery. It also changed peer
  identity and topology at the same time, so it is not a controlled test: if
  registry freshness recovers, that supports the candidate but does not prove it,
  and if it does not recover, that weakens the candidate without eliminating it.
  Nobody should build on either outcome without saying which.

### Config finding — `[peer_private]` is SOFT-forced (mechanism; see decision below)
`OBSERVED:` XRPLF/rippled `src/libxrpl/peerfinder/Config.cpp`:

```cpp
config.peerPrivate  = peerPrivate;                          // from cfg
config.wantIncoming = (!config.peerPrivate) && (port != 0); // ORIGINAL value
if (validationPublicKey) config.peerPrivate = true;         // forced AFTER
config.autoConnect  = !standalone && !peerPrivate;          // ORIGINAL param
```

`wantIncoming` and `autoConnect` are both derived from the **original** config
value; the validator force only flips the privacy flag afterward.

| Config | IP privacy | Discovery | Inbound |
|---|---|---|---|
| validator + `peer_private 0` | **Yes (forced)** | **Yes** | **Yes** |
| validator + `peer_private 1` (pre-A) | Yes | **No** | **No** |

So setting it explicitly buys **no additional privacy** — rippled forces the flag
for any node holding a validation key — and costs discovery and inbound peering.
`OBSERVED:` zero inbound peers in 63.8h of uptime, and 0 of 4 directly-connected
hubs list our IP across ~690 crawl entries (the latter is the forced flag and would
persist either way). `INFERRED:` hard-private plus a thin `[ips_fixed]` set is
sufficient mechanism for the **2026-07-31 isolation outage** and for the still-open
">=8 peers" item; the postmortem above already names peer-set thinness as the cause,
so treat this as the config reason that thinness had no discovery to fall back on.

**Canon correction:** `cs-ledger:rippled` § Peer set curation says "a validator MUST
stay `peer_private 1` — rippled forces it internally whenever a validation key is
present." Half true: rippled forces the *privacy flag*, not the *topology
restrictions*. xrpl.org documents `peer_private` as optional — one of three
connection strategies, required only for the proxies and public-hubs configurations.

**Exposure correction (this cost a wrong approval).** An earlier framing of this
finding said the forced privacy flag stops peers gossiping our address. It does
not. `OBSERVED:` at the deployed tag XRPLF/rippled 3.2.1,
`src/xrpld/peerfinder/detail/Logic.h` inserts an entry for **ourselves at hops=0**
into the endpoint handout to every target when `config_.wantIncoming &&
counts_.inMax() > 0`; recipients substitute our real socket address and relay it
onward via the Livecache. `wantIncoming` is exactly what `peer_private 0` turns on.
So under `peer_private 0` our address reaches nodes we never dialled. What the
forced flag does buy is narrower: absence from Peer Crawler (`/crawl`) results.

**DECISION — Pete, 2026-08-04: option A, `peer_private 0`.** Three options were on
the table: (A) flip `peer_private` to 0; (B) build a CS-operated proxy tier in
front of the validator, the posture xrpl.org prescribes for institutional
validators; (C) neither. **B was declined** — no proxies. **A was chosen**, and
shipped via `pr:38`. (An earlier reading of the same day's instruction recorded both
as declined; that was a misreading of "no proxies" as declining everything, and is
corrected here.)

**The reason to take A is the outage, not the scanners.** Under `peer_private 1`
`autoConnect` is off, so when both live hub sessions dropped on 2026-07-31 the node
had no discovery to fall back on and went fully isolated — see the incident section
above. That is a proven failure mode with a proven cost. Whether A also restores
the registry listing is **unproven** and is not the warrant for this change.

**The exposure.** Under `peer_private 0` two things increase attack surface:
rippled **accepts inbound peer sessions from strangers** (`wantIncoming` goes true),
and our address is **pushed into endpoint gossip** so nodes we never dialled learn
it (mechanism above). A third thing changes but is not exposure — `autoConnect`
turns on, which is outbound discovery, and is the reliability property A is being
taken for.

One bound survives: the privacy flag is still forced for a validation-key node, so
we stay absent from Peer Crawler (`/crawl`) either way.

What the firewall does **not** buy us. `OBSERVED: gcloud compute firewall-rules list
--project=csyn-ldg-validator-prod` @ 2026-08-04 → `csyn-ldg-validator-p2p-in`,
INGRESS, source `0.0.0.0/0`, `tcp:51235`, `DISABLED=False`. That establishes only
that **A is not a firewall change** — the L4 surface is identical before and after.
It does **not** mean we are already peer-reachable: under `peer_private 1` no peer
session forms with a stranger, though the L4 connection may still be accepted. Do
not read the open port as "the exposure was already there" — that
conflates L4 reachability with peer-layer reachability, and the peer layer is
exactly what A opens.

**Applying was not merging.** The path taken was: T2 dual-gate → merge →
Pete-gated `apply.yml` dispatch → clock-safe recreate with a snapshot first, per
[`docs/runbooks/validator-recreate.md`](docs/runbooks/validator-recreate.md). All
four steps completed on 2026-08-04; the evidence is in the post-apply section
below.

### Alert scope — external validation visibility (scope implemented in `pr:36`)
Scope below is implemented in `pr:36`. Live state is not copied here. Re-list
policies before treating silence as coverage:
`gcloud monitoring policies list --project=csyn-ldg-validator-prod --filter='displayName:visibility OR displayName:"NOT SEEN"'`.

`OBSERVED:` Monitoring API → 12 alert policies, all enabled, every one reading an
on-box signal. All were green throughout; none *could* have fired.

- **Signal:** `tools/network-sees-validator.mjs` on a schedule from an egress-capable
  runner (the validator cannot — deny-floor) → `custom.googleapis.com/xrpl/validator/network_sees_us`.
- **Condition:** WARN only on exit 1 (>= 2 feeds carried untrusted validations and
  none showed us) sustained across >= 3 runs. Exit 2 must NEVER page.
- **Severity:** WARNING. `proposing` already pages for the validating outcome.
- **Do NOT** implement by scraping xrpscan/VHS — that design would have fired a 63h
  false alarm on the cohort break above while the validator was healthy.

**Implemented** (branch `feat/network-visibility-alert`):
`ledger-workloads/validator-prod/visibility.tf` (metric descriptor + WARNING policy,
5400s sustained, `EVALUATION_MISSING_DATA_INACTIVE`) and
`.github/workflows/network-visibility.yml` (every 30 min + `workflow_dispatch`).
Runner is GitHub Actions, not Cloud Run: the validator project's egress deny-floor
is what retired the original poller, and this repo already has a WIF identity with
internet. No VPC touched, no egress hole.
Contract: exit 0 with the probe line "SEEN on " writes 1. Exit 1 with the probe
line "NOT SEEN:" writes 0. Exit 2 writes nothing. Any other exit, including a Node
crash that also exits 1, writes nothing and fails the job.
`network_sees_us_heartbeat` is 1 on every run, with a MetricAbsence policy on it.
- `OPEN` **closed by design, recorded because it nearly shipped:** the verdict series
  is sparse by design, so a policy that treats its absence as healthy is silent when
  the *checker itself* is dark — a disabled workflow would have looked identical to a
  healthy network. That is the 2026-08-04 blind spot rebuilt one layer up. The
  heartbeat + absence pair is what separates "the network cannot see us" from "nobody
  is looking". Do not resolve a quiet visibility alert by widening its missing-data
  handling; the two questions are deliberately two policies.
- Writer is `v1-net-visibility` in the validator project (`roles/monitoring.metricWriter`
  only). The workflow does not impersonate `ledger-apply`.
- `OBSERVED:` `gh run view 37844575802` → success on `7c56b00`, `Apply complete! Resources: 7 added, 1 changed, 0 destroyed` @ 2026-10-08. The one change is `google_monitoring_dashboard.validator` in place.
- `OBSERVED:` `gh run view 37845050808` → success; probe `SEEN on 3/3`. Monitoring timeSeries `network_sees_us_heartbeat=1` at 2026-10-08T21:13:10Z and `network_sees_us=1` at 2026-10-08T21:13:27Z, resource labels `xrpl-validator` / `network-visibility` / `github-actions` / `us-south1`.
- Do not dispatch `apply.yml` or `network-visibility.yml` again for this alert. Two scheduled runs before the apply (37839326129, 37842105833) failed because the service account did not exist yet.

## Option A applied and live-verified — 2026-08-04

`peer_private 0` + explicit slot bounds shipped (`pr:38`, which superseded the
un-reopenable `pr:35`), applied, and loaded onto the daemon running at the time of the checks below. Sequence and
evidence below; for current state run the commands, do not read the numbers here.

- `OBSERVED: gh workflow run apply.yml -f configs=ledger-workloads/validator-prod`
  → run 30950653638 completed success @ 2026-08-04 ~21:05 UTC.
- `OBSERVED: gcloud compute instances describe csyn-ldg-validator --zone=us-south1-a
  --project=csyn-ldg-validator-prod` metadata `rippled-cfg` → `[peer_private] 0`,
  `[peers_out_max] 20`, `[peers_in_max] 10`. Metadata only at this point — the
  daemon was still on its old on-disk copy.
- `OBSERVED:` startup-script metadata contains `docker rm -f rippled 2>/dev/null
  || true` before `docker run`, and rewrites `/etc/opt/ripple/rippled.cfg` from
  metadata every boot. Checked BEFORE the reset: without that guard the reset is a
  silent no-op on the old config.
- `OBSERVED:` snapshot `validator-pre-recreate-20260804-2105` (150 GB) READY before
  the reset — the rollback point.
- `OBSERVED: gcloud compute instances reset` @ 21:06:29 UTC. Sidecar reached
  `proposing=true` @ 21:13:54 UTC — **~7.4 min, inside the runbook's 10-min
  ceiling** but well past the ~2 min healthy path.
- `OBSERVED:` sidecar peer count 9 (pre-reset) → 28 by ~21:10 UTC, before proposing returned → 38
  @ 21:21:54 UTC. `OBSERVED: xrpld peers` over IAP @ ~21:5x UTC → **38 total = 10
  inbound + 28 outbound**, inbound arriving from 10 distinct source IPs with at most
  one session each. So both autoConnect and inbound were live. (The caps predicted
  it before the inventory existed: `[ips_fixed]`'s 11 endpoints bypass slot
  accounting, so an all-outbound ceiling is 11 + 20 = 31 and a count of 38 required
  at least 7 inbound. The measured 10 is consistent and tighter.)
- `OBSERVED:` inbound sits **at the `peers_in_max 10` cap**, not below it. `ipLimit`
  behaved: max one session per source IP.
- `OPEN:` **is 10 the right inbound bound, and what happens to the overflow?** The
  cap is binding, not slack, so the measured 10 is the ceiling and not a measure of
  how many peers want in. Two things follow that were not investigated: how many
  connections are being refused, and whether repeated refusal has any reputational
  cost on the overlay. 10 was chosen to bound a surface, not from a demand estimate.
  Revisit alongside the threshold item below.
- `OBSERVED:` `Advancing accepted ledger to 106073444 with >= 29 validations` @
  21:19:21 UTC — validations resumed.
- `OBSERVED: node tools/network-sees-validator.mjs --seconds 70` twice, ~2 min
  apart @ ~21:19 and ~21:21 UTC → SEEN on 2/3 then 3/3 independent feeds, 18/18
  ledgers unbroken each. The runbook's two-consecutive-exit-0 gate: PASS.
- `SEARCHED:` sidecar log stream for `^warn ` / `^err ` since 21:06:35Z → none.

### Open after this change

- `OBSERVED: min_gap` read **14** before the reset, **999** from the reset through
  21:21:54 UTC, and **14** again by 21:33:24 UTC — so it recovered on its own after
  roughly 20 minutes, with `in_majority` **0** throughout. It tripped no alert and
  no `warn`/`err` line. `OPEN:` what the field measures is still not established —
  the sidecar emitting it lives in the sibling repo `csyn-consensus-infra`, out of
  scope for the applying session. The recovery is consistent with a sentinel used
  while the value cannot be computed during resync, but that is a guess, not a
  reading of the source. Worth settling before the next recreate: 999 may reappear, and
  until the field's meaning is established neither 999 nor a recovery to 14 should
  be treated as diagnostic in either direction.
- `RESOLVED:` the per-session inventory was obtained; see the inbound/outbound
  split above. The earlier entry recorded this as `not observable` because
  `gcloud compute ssh --tunnel-through-iap` returned "Cloud OS Login API has not
  been used in project csyn-platform". **That was a wrong reading of a solvable
  gate** (quota-project corollary: enable `oslogin.googleapis.com` on
  `csyn-platform` if off). **Standing practice (Pete 2026-08-05):** the API on the
  quota project is fine to leave enabled. What is break-glass / one-time is using
  OS Login against the **validator machine** (IAP + SSH) during troubleshooting —
  named approval, short session, no standing interactive access. Sequence lives in
  **Step 0 of
  [`docs/runbooks/validator-recreate.md`](docs/runbooks/validator-recreate.md)**
  (one home; alert body points there). IAM is already standing:
  `iap.tunnelResourceAccessor` + `compute.osLogin` on
  `csyn-ledger-validator-ops@cloudsyn.net` in `iam.tf`.

- [ ] **Low-peers threshold — INTERIM 7.5, still open.** Raised from 2.5 (WARN
  below 8, the canon *target* floor) on 2026-08-04. It is above the
  discovery-failure fallback — the live subset of `[ips_fixed]`, historically ~2-4
  sessions — so it can distinguish "autoConnect died" from a normal day, which 2.5
  could not. Canon's `alert < 5` was **not** adopted verbatim: at a supply in the
  tens a drop to 6 is a serious loss and 4.5 would sit silent through it (that was
  the first draft of this change, and it was wrong).
  **Why this stays open:** chosen on ~45 min of post-recreate data, not the 24-48h
  the recreate runbook asks for. Revisit on or after **2026-08-06** with real
  steady-state data. Full reasoning: the block comment above
  `google_monitoring_alert_policy.validator_low_peers` in `monitoring.tf`.
- [ ] **Registry watch, no action implied.** Whether the scanner listing recovers is
  the uncontrolled discriminator described above. It was NOT the warrant for this
  change and nothing further should be built on it either way.

## Cost / snapshot hygiene audit — 2026-08-05 (Grok, read-only gcloud)

Pete purged older pre-recreate snaps; 2026-08-05 session finished keep-latest-only.

```
OBSERVED @ 2026-08-05: gcloud compute snapshots list --project=csyn-ldg-validator-prod →
  BEFORE (after Pete's manual purge): 321-boot + 321-data + recreate-20260804 (~18.6 GB stored)
  DELETED (unused; no disk sourceSnapshot refs): validator-pre-321-{boot,data}-20260801-1917
  AFTER keep-latest-only:
    validator-pre-recreate-20260804-2105  150 GB disk / ~8.1 GB stored  (peer_private=0 recreate)
  → ~$0.21/mo multi-reg standard (estimate)
```

No snapshot schedules / resource policies, no custom images, no idle disks, no
orphan static IPs (P2P EIP IN_USE). Disks: boot 20 + data 150 pd-ssd only.

**Snapshot keep-set (policy in `docs/runbooks/validator-recreate.md`):**
exactly **1** latest soak-passed `validator-pre-recreate-*` data snap for fast restore.

**Bigger cost levers (ranked, estimates — verify in Billing console):**

| Lever | Order of $ | Notes |
|-------|------------|--------|
| **3yr resource CUD for n2d (8 vCPU + 64 GB) in us-south1** | **~$137/mo** | Bought 2026-11-10 (`pr:85`), ACTIVE from 2026-11-11, auto-renew off, ends 2029-11-11. Do not dispatch another apply to buy it; `enable_n2d_cud` stays true for the term. Terms and break-even in `commitment.tf`. Check: `gcloud compute commitments list --project=csyn-ldg-validator-prod`. |
| P2P internet egress (Standard Tier since 2026-11-16) | **~$130/mo** net | About $444/mo Premium vs $306/mo Standard at the 2026-11-09..15 volume, less about $8.60/mo to keep the Premium IP reserved for rollback. Row in the Egress levers section. |
| pd-ssd 170 GB | ~$29/mo | Right type (n2d + CMEK + IOPS). Shrink only after measuring NuDB fill — not done this audit. |
| Snapshots | ~$0.50/mo now | Hygiene > dollars; policy above. |
| Cloud Logging (info-level xrpld) | **~$60/mo saved** | `gcplogs-docker-driver` had reached ~168 GiB/mo (Nov 1–15 pace; $0.50/GiB over the free 50 GiB). Since 2026-11-16 (`pr:91`, apply run 43917941619) `logging.tf` excludes six repetitive line patterns (90.8% of bytes in a live sample); xrpld stays at `info`, and both absence alerts keep their input (project-level log-based metrics count excluded entries). Check: `logging.googleapis.com/byte_count` grouped by `metric.label.log`. |
| VPC Flow Logs | **~$22/mo saved** | Off since 2026-11-16 (Pete, `pr:92`): `network.tf` generation filter `"false"` (not `enable_flow_logs = false`, which replaces the subnet). Trade-off accepted: no per-flow forensic record. |
| Cloud Run / Scheduler / Pub/Sub / legacy GCR APIs enabled | $0 idle | Poller retired; no Run jobs/services. Optional hygiene: disable unused APIs later. |
| Spot / e2 / smaller machine | N/A / high risk | Spot forbidden (dUNL clock). Downsize needs sustained CPU/mem evidence — not chased. |

**Budget:** live billing budget `csyn-ldg-validator-prod-monthly` = $700 (matches
`monthly_budget_usd` in `validator.tf`). No spend amount returned by budgets API
here — check console for MTD.

### Follow-ups from this audit
- [x] ~~Delete `validator-pre-321-{boot,data}-20260801-1917`~~ — DONE 2026-08-05
  (unused; keep-latest = `validator-pre-recreate-20260804-2105`).
- [ ] Optional later: disable leftover unused APIs on `csyn-ldg-validator-prod`
  (`run`, `cloudscheduler`, `pubsub`, `containerregistry`, `cloudtrace`) after
  confirming nothing in sibling modules re-enables them on apply — $0 until used.
- [ ] Optional later: measure data-disk fill (IAP + `df`) before any size change.

**OS Login practice (Pete 2026-08-05, one home = recreate runbook Step 0):**
- `oslogin.googleapis.com` on the **quota project** — OK left enabled.
- Using OS Login on the **validator machine / infra** (IAP + SSH) — **one-time
  during troubleshooting only** (named approval, short session).

## xrpld 3.3.0 upgrade (2026-08-08) — LIVE on prod

Upstream 3.3.0 released 2026-08-06 (latest). Build 31232108548, digest
`sha256:2f984bdb…` — SAME digest as svc-rippled-dev (practice live on it
2026-08-08T01:22Z). Pin merged as PR #43; cutover per
[`docs/runbooks/validator-recreate.md`](docs/runbooks/validator-recreate.md);
Pete confirmed cutover complete 2026-08-08.

- [x] Snapshots at cutover: `validator-pre-330-{boot,data}-20260808-0218` —
  `OBSERVED: gcloud compute snapshots list → both READY @ 2026-08-08T18:10Z`.
- [x] Cutover boot: `OBSERVED: gcloud logging read 'resource.type="gce_instance"
  AND jsonPayload.message:"Application starting"' --project=csyn-ldg-validator-prod
  --freshness=2d --format='value(timestamp,jsonPayload.message)' → "Application
  starting. Version is 3.3.0" @ 2026-08-08T02:20:46Z` (gcplogs driver ⇒
  `jsonPayload.message`, NOT `textPayload`).
- [x] Staged == live: `OBSERVED: instance metadata startup-script carries
  2f984bdb (xrpld) + 037a5d4d (sidecar), matching origin/main defaults @ 2026-08-08` — reboot-safe.
- [x] Post-cutover health: `OBSERVED: sidecar gauges @ 2026-08-08T18:02Z →
  proposing=1, amendment_blocked=0, peer_count=39, amendments_in_majority_window=0,
  min_gap_to_threshold=14` — no amendment activation in flight.
- [x] External visibility: `OBSERVED: node tools/network-sees-validator.mjs
  --seconds 70 → SEEN 3/3 feeds (xrplcluster, s2.ripple, xrpl.ws), ours=18/18
  closes, unbroken @ 2026-08-08T18:06Z`.
- Soak window ≤14d from cutover (runbook boot-snapshot retention clock).

## Egress levers — live 2026-11-08, measured 2026-11-16

`pr:81` (`6ccbd9b`) turned on `[compression]` and `[reduce_relay]` `vp_base_squelch_enable` / `tx_enable` / `tx_metrics`. Apply run 42510881343, snapshot `validator-pre-recreate-20261108-1837`, reset 18:40:04Z, proposing 18:47:10Z, network-sees 3/3.
Only `tx_enable` and compression can lower our egress; squelching lowers ingress. Rationale and source lines are in the config comment, not here.

- [x] **Egress per peer per day, measured 2026-11-16: down 12.0%.** UTC days, daily `compute.googleapis.com/instance/network/sent_bytes_count` (ALIGN_SUM, 86400s) ÷ daily mean `custom.googleapis.com/xrpl/validator/peer_count`, change day 11-08 excluded. Baseline 11-01..07: 146.2 GiB/day, 3.85 GiB/peer/day (sd 0.50). After 11-09..15: 128.8 GiB/day, 3.39 GiB/peer/day (sd 0.25). Welch t = -2.19 on 7 vs 7 days. Peers held at about 38, so raw and per-peer agree. The week before the baseline (10-25..31) was 3.57 on a rising October trend, so the after-week is below both. Billing export (UTC days, `Network Internet Data Transfer Out%` SKUs): $16.90/day before, $14.72/day after ($15.00 without 11-15, which may still be filling in the export), so about $57–66/mo. Not separated from network-wide volume; that needs the attribution row.
- [ ] Optional: attribute the drop with `xrpld tx_reduce_relay` over IAP (`txr_selected_cnt`, `txr_suppressed_cnt`). The counters are not exported to Monitoring, so this needs an IAP session, which is named-approval only (OS Login practice above).
- [x] **Health held the week** (2026-11-08T18:50Z..2026-11-16T15:00Z, sidecar gauges in 5-minute buckets): `peer_count` min 33, `amendment_blocked` max 0, `poller_heartbeat` present in all 2258 buckets. `network_sees_us` (about every 30 min) min 1 over 372 points. `proposing` read 0 in 2 single minutes (11-09 14:53Z, 11-16 04:03Z) against 3 in the week before the change, so no change from baseline. Rollback, if ever needed = revert `pr:81`, apply, reset.
- [ ] **Network tier: Standard since 2026-11-16 (Pete), reversing the 2026-11-09 stay-Premium call.** Saving about $139/mo gross, about $130/mo net of the reserved Premium IP (Cloud Billing Catalog + billing export, 2026-11-16). The 2026-11-09 costs still apply and were accepted: new IP, a short outage at the swap, and Europe/Asia egress leaving Google's network in Dallas. Step 1 `pr:88` reserved `csyn-ldg-validator-p2p-std` 34.0.146.147 (apply run 43903250876). Step 2 `pr:89` swapped the NIC (apply run 43908984471, instance modified 16:35:06–16:35:28Z, in place). Live 16:35Z: `34.0.146.147 STANDARD`; proposing 0 only in the 16:36 minute, 1 from 16:37; peers 38 → 22 → 36 by 16:41; network-sees-validator `SEEN on 3/3` (18/17/18 of ~14–24 closes) at about 16:40Z. Measured 2026-12-05 from billing export project `csyn-billing`, table `gcp_billing_export_resource_v1_01F3D3_6ED75A_789253`, `project.id = csyn-ldg-validator-prod`. Credit rows on these SKUs: none. Premium family `Network Internet Data Transfer Out`, UTC 2026-11-09..15: $103.02, 873.162 GiB, $0.118/GiB, 7 days. Standard family `Network Standard Data Transfer Out`, UTC 2026-11-17..23: $56.03, 809.228 GiB, $0.0692/GiB blended, 7 days. Marginal rate after the free pool is $0.085/GiB (2026-11-19..23 each printed $0.085). Zero-cost Standard usage 2026-11-16..23 printed 200.0 GiB at 3 decimals; billed remainder in that span is 659.125 GiB at $56.03 ($0.085/GiB). The free GiB is $0 usage, not a credit line. Rollback: point `validator.tf` back at `validator_p2p` with `"PREMIUM"` and apply (34.174.33.70 is kept, `prevent_destroy`). Releasing 34.174.33.70 is Pete's call. Not released. Live tier: `gcloud compute instances describe csyn-ldg-validator --zone=us-south1-a --project=csyn-ldg-validator-prod --format='value(networkInterfaces[0].accessConfigs[0].natIP,networkInterfaces[0].accessConfigs[0].networkTier)'`. The 2026-11-09 reasoning is in git history of this row.
- [x] ~~Delete `validator-pre-341-{boot,data}-20260926-1522`~~ — deleted 2026-11-08 (Pete), after `validator-pre-recreate-20261108-1837` was READY.

## Next
- [x] ~~After 3.4.0 soak: delete `validator-pre-340-{boot,data}-20260919-1334`~~ — deleted 2026-09-26 with the older practice snaps. Kept `validator-pre-341-{boot,data}-20260926-1522` and `dev-rippled-pre-341-data-20260926-1505`.
- [x] ~~After 3.4.1 boot-snap clock: delete the 341 boot snap~~ — both 341 snaps deleted 2026-11-08; see the egress-levers section.
- [x] ~~After 3.3.0 soak: delete old recreate/330 snaps~~ — done 2026-09-19.
- [x] ~~`peer_private 0`~~ — shipped as `pr:38` (`pr:35` could not be reopened
  after its branch was deleted), applied and loaded 2026-08-04. See the post-apply
  section above for the evidence and what it left open.
- [x] ~~`pr:36` external-visibility alert~~ — merged `7c56b00` (#36). Apply
  `37844575802`. Seed `37845050808` wrote both points. Do not start it again.
  Gate line is on the PR body.
- [x] ~~Correct the two false operator-facing comments in
  `ledger-workloads/validator-prod/config/rippled.cfg.tftpl`~~ — landed in `pr:38`
  alongside the value change, so the file never described a posture it was not in.
- Not planned: the CS-operated proxy tier (declined 2026-08-04). Reopening it would
  need a fresh decision; the mechanism and trade-off are recorded above so it does
  not have to be re-derived.
- [x] ~~Merge PR #1~~ — MERGED 2026-06-20.
- [x] ~~Merge substrate PR #204~~ — MERGED 2026-06-20.
- [x] ~~Merge PR #14 (gated Slack notification channel scaffold)~~ — MERGED 2026-06-21 (`21f9d6e`). No-op until `slack_auth_token` supplied.
- [x] ~~Merge PR #19 (not-proposing PAGE + low-peers WARNING alerts)~~ — MERGED 2026-06-30 (`#19`, squash). The response to the 6/30 miss investigation = **page the outcome (`proposing`), warn on peers** (config-only; NOT a node change — validator is healthy). Design via observability-sre consult + high-effort code-review (duration 300s→0s for ~5-7.5m page latency). cs-ledger-feedback captured: "page `peer_count<3`" is alert-debt for a thin-hub validator.
- [x] ~~Pete-gated: dispatch `apply.yml` for PR #19 alerts~~ — policies live (verified 2026-07-31 list).
- [x] ~~Apply PR #23 peer curation + clock-safe recreate~~ — DONE 2026-07-31 (incident recovery above). Snapshot at the time was `validator-pre-recreate-20260731-2136` (since purged by Pete; current keep-set is the 2026-08-04 snap — see cost audit).
- **Pete-only: finish Slack alert path** — still the second notification path (email alone buried the 7/31 page under flappy subjects). Monitoring → Alerting → Notification channels → authorize *Google Cloud Monitoring* Slack app → capture bot token → apply with `-var slack_auth_token=…` (or GH secret wired into apply.yml). Channel name default `#consensus-alerts`.
- WS2-C: re-check UNL expiry advancement after recovery (UNL stayed active through incident; still monitor `unl_max_days_to_expiry`).
- **Peer-set activation recreate — DONE 2026-07-31** (was deferred 6/30; forced by isolation outage). Live peer sessions were ~2 in the days after that recreate; zaphod/distributedagreement went into the **loaded** config then. For the count now, read the sidecar stream — the 2026-08-04 discovery change moved it by an order of magnitude. Runbook used: [`docs/runbooks/validator-recreate.md`](docs/runbooks/validator-recreate.md).
- **≥8 peer target → CS-operated peer node (TBD) — still the peer-diversity fix.** Public-hub pinning exhausted. Under the former `peer_private 1` the thin floor would re-isolate if both live hubs dropped, because there was no discovery fallback. Since option A was applied on 2026-08-04 `autoConnect` supplies that fallback, which reduces the failure mode without erasing isolation risk, so the weight of this item has shifted toward peer diversity. Distinct from the declined proxy tier: this is a peer the validator dials **outbound**, compatible with either `peer_private` value.
- **Process lesson:** merged peer-set / metadata changes require **apply + recreate** before they count as live; track “staged vs loaded” explicitly (do not treat merge as activation).
- **Gap: `validator-buildout-and-domain-verification.md` runbook is still missing** — 5
  `monitoring.tf` alert policies reference it for diagnosis steps (dangling link). The
  recreate steps now live in `validator-recreate.md`; the buildout/domain-verification +
  general node-diagnosis runbook still needs authoring.
- Cleanup (optional): delete `~/Downloads/csyn-module-reader.*.pem` if still on disk; remove stale worktree `/tmp/csyn-plat-consplit2` if present.
