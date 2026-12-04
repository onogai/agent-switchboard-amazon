# Replace the existing production Amazon source

The production declarations identify project `switchboard-services`, service `amazon-scraper`, container `switchboard-services-amazon` and the private endpoint `http://amazon-scraper:8769/mcp`. Confirm those values on the host. The old manifest has no application data volume. Keep the legacy service available throughout cutover and validation. [Switchboard staged replacement contract](https://github.com/onogai/agent-switchboard/blob/5ce42f1e376df4959aa1f93521fb87f10ed2825d/ADDONS.md#staged-replacement-of-an-existing-production-mcp-source)

## 1. Capture the production baseline

Run from the production Switchboard checkout on the Docker host.

```sh
./switchboard services ps amazon-scraper
docker exec switchboard-prod-manager python -m gateway.registry_cli list | awk -F '\t' '$1 == "amazon"'
```

In Manager, confirm that `amazon` is the existing enabled anonymous HTTP source and its endpoint is the one above. Save the source revision, reviewed public contracts and profile grants to your private change record. Include tool IDs, upstream and public names, aliases, fixed arguments for variants, schemas, annotations, approval states and grants for every profile. Take a deployment snapshot using the host/VM backup procedure before changing the endpoint if needed; Core does not own backup/restore.

## 2. Stage the reviewed add-on revision

After publication, use the reviewed branch or release tag (prefer an immutable release tag for reproducibility). The installer deploys a new Compose project and records the existing source revision while traffic continues to the old endpoint.

```sh
./switchboard addon install https://github.com/onogai/agent-switchboard-amazon.git \
  --ref main --name amazon --target production --stage-for-replacement
./switchboard addon logs amazon
./switchboard addon cutover amazon --dry-run
```

The candidate endpoint is `http://addon-amazon:8769/mcp`. From the add-on network, compare its raw `tools/list` with the baseline. Probe `status`, then compare representative calls against both endpoints, including product details and offers with a known marketplace and postal code, search, and autocomplete. Compare result shape, currency and availability handling. Live prices can change between calls. [Baseline tool contracts](tests/contracts.json)

## 3. Check upstream annotations and Core compatibility

The candidate must declare all 22 tools read-only, non-destructive and idempotent, with `openWorldHint: false` for `status` and true for every other tool. Verify the raw candidate catalog using the HTTP smoke test and compare the public schemas against the existing source.

Current production Core releases may still apply historical Amazon-specific annotation overrides. Those overrides also mark Amazon tools read-only and non-destructive, but report every tool as open-world and omit the idempotence hint. This does not block this replacement because the candidate's actual semantics are compatible with those conservative public contracts. Do not claim that such a Core preserves the new upstream hints verbatim.

Provider-neutral Core uses `source_policy.annotations(hints)` without a source name. After upgrading to it, refresh Amazon and inspect its observed annotations. Adopt the accurate upstream annotations after review, without changing intended grants, names, aliases or customized schemas. No Amazon-specific Core patch is required.

## 4. Cut over and reapprove

During a maintenance window, run the dry run again, then confirm the cutover by typing `amazon`.

```sh
./switchboard addon cutover amazon --dry-run
./switchboard addon cutover amazon
```

Refresh the source in Manager and wait for discovery on the new endpoint. The handoff keeps the source ID, public names, tool IDs, stored contracts and grant rows. It puts the tools into review, so they can be unavailable until reapproved. For each previously approved tool, compare its stored contract, variant and grants with the baseline. Explicitly adopt the upstream annotation changes after reviewing them. Preserve intentional public schema customizations, names and aliases. Restore the same approval and visibility for each previously approved tool, and leave previously unapproved tools in review. Avoid bulk granting access across profiles.

Reconnect representative clients for each previously granted profile. Verify their catalogs, verify an ungranted profile still lacks Amazon access, and repeat the representative calls through Core. After verification and the agreed rollback window, stop only the legacy Amazon service.

```sh
./switchboard services stop amazon-scraper
```

Keep the old image, checkout and service definition for rollback. Exclude the retired Amazon service from future legacy `services up` commands.

## Roll back

If the legacy container was stopped, start it first with `./switchboard services start amazon-scraper`. Verify it answers at the old endpoint, then reverse the handoff.

```sh
./switchboard addon rollback amazon --dry-run
./switchboard addon rollback amazon
```

Refresh, restore the baseline contracts in Manager where needed, and reapprove the previously approved tools. Verify profile access again. After reversal, a staged-instance uninstall removes the candidate while retaining the legacy source. Uninstalling while the managed endpoint owns the live source deletes the source and grants.
