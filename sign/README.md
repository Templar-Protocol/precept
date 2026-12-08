# Hosted sign page

A static page for co-signers who hold their key in a wallet and should install nothing.

**URL:** `https://dao-admin.precept.templarfi.org/` (deployed on Vercel from `sign/` on `main` via
`sign/vercel.json`).

A proposer sends one chat message:

```
network: <testnet|mainnet>
smart account: C…
action:
  contract  C…
  function  <name>
  arg[0]    …
valid until: <ledger> (<UTC time>)
sign this: https://dao-admin.precept.templarfi.org/#b=…&s=<your G address>
expected signature_payload: <64 hex>            (also: 32 decimal bytes — see below)
```

The page decodes the bundle from the URL **fragment** (so it never appears in a server log), re-derives
every value from the XDR itself, shows the action in plain words, and hands the signing to Freighter
(extension or mobile QR). It answers with a short code, `pss1.…`, to send back. The proposer runs
`submit --bundle <signed files> --share pss1.…`.

**Signing on the phone that holds the wallet.** Freighter Mobile is now called Varial. A phone can't
scan its own screen, so under the QR the page offers **Open in Varial**, a deep link
(`freighterwallet://wc-redirect/wc?uri=…`, the form AppKit builds from Varial's WalletConnect registry
entry), and **Copy connection link**, which copies the raw `wc:` URI to paste into Varial's QR-scanner
input (Varial's documented path for mobile browsers). Either one also records Varial as this device's
wallet, so once connected the WalletConnect client opens Varial by itself for each signing request;
**Open Varial to approve** stays on the page as the manual fallback. Revealing the pairing URI exposes no more than the
QR does: whoever holds it could answer as the wallet, but the page verifies every returned signature
against the signer's own `G` address, so a forged reply cannot produce a usable share.

## What the signer must check

Three things, in this order:

1. **Who sent the message.** It has to come from the known proposer, on a channel you have already
   authenticated (and for mainnet, confirmed once on a second channel). A link plus a matching payload
   only proves the link and the message agree — an attacker can send you both.
2. **What the action is.** The contract, function and every argument in the message should be what you
   expect from the hand-off plan, and the page must show the same lines.
3. **What Freighter shows.** Expand `__check_auth` (it is collapsed by default), then check the
   network, the smart account and the `signature_payload`. The released apps (extension 5.49,
   Mobile 1.26) render the payload as **32 decimal bytes**: `{"0":124,…,"31":238}`. Hex and base64 are
   printed too; any form is fine **as long as all 32 bytes match the message**.

## What this page deliberately does

* **Refuses anything it cannot verify.** Every field is re-derived: the network must be one of the two
  pinned passphrases, the account must be the entry's own address, the action in the host function must
  carry the same values as the entries' invocation, one auth context, uniform credentials, the preimage
  must commit to that exact account/payload, and each signer entry must be `account.__check_auth` with
  that preimage. Any disagreement stops the page before a wallet is involved.
* **Only signs for pinned accounts.** `decode.mjs:KNOWN_ACCOUNTS` lists the admin accounts this page
  will sign for (mainnet `CCDZKWLV…J2AI`; testnet the rehearsal accounts). A link naming anything else
  is refused with a message saying so: adding an account is a reviewed change plus a redeploy, which is
  the point.
* **Refuses expired or long-lived bundles.** Anything expired, or valid for more than two days, is
  refused (the CLI signs with the same limit).
* **Refuses sub-invocations.** If an action authorizes nested calls, the page says so and refuses;
  use the command-line tool for those (none of the hand-off actions have sub-invocations).
* **Never asks for a secret.** No key input and no cookies. Network calls: the WalletConnect relay when you
  choose the mobile path, and the public Stellar RPC of the pinned network (`actions.mjs:EMERGENCY.<net>.rpc`)
  for the emergency console's reads, simulation and submit. It does write to browser storage in one case only: the
  WalletConnect session (the mobile path) keeps its keys in this origin's localStorage while it is
  open. That session is disconnected and those keys are cleared in a `finally` block as soon as the
  request finishes, success or failure, and `dao-admin.precept.templarfi.org` is a dedicated origin
  isolated from every other Precept site.
* **No third-party code at runtime.** `sign/vendor/` holds the wallet libraries with hashes recorded in
  `sign/vendor/SHA256SUMS`; the page loads nothing from a CDN. The Freighter API script also carries an
  `integrity=` (SRI) pin; ES-module imports cannot use SRI, which is why the proposer's `link
  --verify-page` compares every deployed file's sha256 with the reviewed checkout before a link is sent.
* **HTTP security headers (`sign/vercel.json`) and `<meta>` CSP fallback:** Vercel serves
  `Content-Security-Policy` (`default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline';
  img-src 'self' data:; connect-src wss://relay.walletconnect.org https://mainnet.sorobanrpc.com
  https://soroban-testnet.stellar.org; frame-src https://verify.walletconnect.org; base-uri 'none';
  form-action 'none'; frame-ancestors 'none'`), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`,
  and `Referrer-Policy: strict-origin` (required by WalletConnect Verify API v3 so the hidden
  `verify.walletconnect.org` attestation iframe receives the dApp origin without any path or fragment).

## Emergency console (no `#b=` in the URL)

Opening the page without a link shows a short, pinned list of actions (`actions.mjs:EMERGENCY`): the page
builds, signs and submits them itself, and a **Practice** checkbox stops every one-person action after an
enforcing simulation (nothing is sent).

| action | who | how |
|---|---|---|
| On-Ice a pool | one signer | the signer's own pause rule (1 for xlm-usdc, 2 for dejaaa-usdc) calling `set_status(2)`; one auth signature, one transaction |
| Trip / untrip an oracle asset | one signer with `ManualTripper` | governance `create_proposal(SetManualTrip)` then `execute_proposal`, two transactions (Freighter asks twice) |
| Back to Active, On-Ice via rule 0 | two signers | the first signer builds and signs; the link carries that signature (`&p=pss1.…`); the second signer checks it, signs and presses **Submit now** |

Every authorization the page builds goes through `decode.mjs:derive` before a wallet is asked, the same
policy a link goes through: rule 0, or a pinned pause rule calling `set_status(2)` on its own pool, and
nothing else. A carried signature is verified against the link's own payload and the other signer's entry
(`verifyCarriedShare`). Every transaction is simulated with `authMode: enforce`, so the chain refuses a bad
call before anything is sent, and the signed envelope is refused if the wallet changed anything but adding
its signature. The fee (well under 1 XLM, capped at 5 XLM) is paid by the signer who presses submit.

The one-time mainnet setup that makes solo On-Ice work (adding the three signers to pause rules 1 and 2 and
granting `ManualTripper` to the third) is a 2-of-3 batch built with `smart_account.py propose`; until it has
run the page tells a signer who is not on the rule to use the 2-of-3 route.

`test/testnet-rehearsal.mjs` is a manual driver that runs the same flows against the permanent testnet
rehearsal stack with key-backed wallets (see the header of that file).

## XDR decoding

`xdr-lite.mjs` is a ~500-line reader/writer for exactly these structures: a Soroban authorization
entry, the `HashIdPreimage` (legacy and address-bound), and, for the emergency console, the writers for
new entries, host functions, transactions and envelopes. It refuses every arm it does not implement
(no skipping, no best effort) and refuses trailing bytes. The payload binding re-uses the entry's
**original invocation bytes**, so a decoding bug can never change what gets hashed. Every writer is
byte-checked against the Python tool (`test/builder.test.mjs`, vectors under `"builder"` in `vectors.json`).

Validated against the Python tool that the proposer runs:

* **44 golden vectors** — every call shape the hand-off signs (pool `propose_admin`/`accept_admin`/
  `set_status`, Lazer `transfer_ownership`/`accept_ownership`, governance `create_proposal` with
  `SetRole` and with `SetProxy`/struct/`Option`, `execute_proposal`, Comet `set_controller`/
  `set_freeze_status`, SAC `transfer(i128)`) × testnet/mainnet × ADDRESS_V2/legacy. Each asserts the
  account payload, the pre-image bytes, the **per-signer** pre-image and digest, and the plain-words
  rendering line for line.
* **120 randomised SCVal trees** (seeded, generated in Python) — decoded to the same bytes and the same
  words, re-encoded to the same bytes.
* tamper cases: changed action, changed network, wrong passphrase, mixed credentials, wrong signer,
  foreign signer entry, trailing bytes, unprintable symbols, forged shares.

## Files

| file | what |
|---|---|
| `index.html` | markup + CSP + the two `<script>` tags |
| `app.mjs` | routing and the sign view (a link): wallet signing, carried signature, Submit now |
| `decode.mjs` | fragment decode, full re-derivation, rendering, share encode/decode, carried-share check |
| `xdr-lite.mjs` | the XDR reader/writer |
| `actions.mjs` | the pinned emergency allow-list (accounts, signers, pools, pause rules, assets, RPCs) |
| `build.mjs` | builds bundles, signed auth and fragments (mirrors `smart_account.py`) |
| `rpc.mjs` | RPC reads, enforcing simulation, send and confirm |
| `wallets.mjs` | the Freighter extension and Freighter Mobile as one wallet interface |
| `flows.mjs` | the console's flows, DOM-free (the page and the rehearsal driver run the same code) |
| `builder.mjs` | the console's DOM |
| `dom.mjs` | shared DOM helpers |
| `vendor/` | freighter-api 6.0.1, @walletconnect/universal-provider 2.26.0, qrcode 1.5.4, their four esm.sh node polyfills, @noble/ed25519 3.2.0, `SHA256SUMS` |
| `test/` | bun tests, the generated golden vectors, and the manual testnet driver |

Run the tests: `bun test` in this directory.

## Deploying

Vercel deploys `sign/` from `main` using `sign/vercel.json` (Root Directory = `sign`, publishing only
`index.html`, `*.mjs`, and `vendor/` into `_site/`, with an Ignored Build Step scoped to `.`).

The WalletConnect project id in `wallets.mjs` is a **public client id**, and the origin
`https://dao-admin.precept.templarfi.org` is allow-listed and domain-verified for it in WalletConnect
Cloud. Nothing else in this directory is a secret.
