# Amazon MCP for Switchboard

A fork of Omkar Cloud's Amazon Scraper, packaged as a standalone Switchboard add-on for querying public Amazon storefronts. It serves Streamable HTTP MCP at `/mcp` on port 8769 inside the installer-managed private Docker network. Switchboard manages client authentication, tool approval and profile grants.

## Install

On the Docker host with a running Switchboard Core and Manager, use the standard add-on installer.

```sh
./switchboard addon https://github.com/onogai/agent-switchboard-amazon.git
./switchboard addons
```

In Manager, review the new `amazon` source and approve the tools and profiles you intend to expose. Existing production state migration is handled separately by the Switchboard deployment migration. No compatibility with the legacy installer is required.

### Standalone

Clone with `git clone --recurse-submodules https://github.com/onogai/agent-switchboard-amazon.git` (after updates, run `git submodule update --init --recursive`). Run `./install_standalone.sh` as a non-root Docker operator. The MCP endpoint is available only at `http://127.0.0.1:8769/mcp`; standalone state defaults to `$HOME/.local/share/switchboard-addons/amazon`. Set `SWITCHBOARD_ADDON_STATE_DIR` to an absolute retained state directory if needed. Both entry points use the same deployment code; integrated deployment publishes no host ports.

## Configuration

The default configuration uses direct outbound HTTPS and requires no Amazon login, API key or cookies. The Amazon installer creates `<deployment-root>/addons/<instance>/state/config/` and mounts it read-only. Sessions and cookies stay in memory and disappear at restart.

If needed, put the outbound proxy URL on a single line in `addons/<instance>/state/config/proxy-url`. Create it with mode `0600` and ownership matching the add-on's runtime UID. Restart with `./switchboard addon restart <instance>` after changing it. Keep the file in the add-on-owned state. A direct Python launch also accepts the existing `AMAZON_PROXY` environment variable when the file is absent.

Most calls default to the US marketplace or infer the country from an Amazon URL. Pass `country="ES"` for Spain. Product details, bulk lookup, offers and URL dispatch accept a delivery postal code. Results depend on egress, regional availability and layouts. Amazon may throttle or block requests, and some marketplaces may require local egress. Prices and stock can change, Prime member-only prices require sign-in, and full review pagination is outside the public storefront.

## MCP tools

| Capability | Upstream tools |
| --- | --- |
| Health | `status` |
| Products | `product_details`, `product_bulk`, `product_offers`, `product_reviews`, `product_variations`, `product_lookup` |
| Search and browse | `search_products`, `search_autocomplete`, `search_categories`, `category_tree`, `category_products` |
| Rankings and deals | `best_sellers`, `best_seller_categories`, `deals` |
| Sellers | `seller_details`, `seller_feedback`, `seller_products` |
| Influencers | `influencer_details`, `influencer_posts`, `influencer_post_products` |
| URL dispatch | `scrape_url` |

All 22 tools retrieve public data without intended changes to user or marketplace resources. `status` is a local read; all other tools are open-world reads. Anonymous session setup (cookies, delivery location and challenge state) is an implementation detail of retrieval. The add-on has no account, checkout, cart or order operations. Idempotence describes effects, not identical prices or results on repeated calls. Delivery location is cached only after Amazon confirms it.

## Validate

Initialize submodules and run `tests/smoke.sh` as a non-root operator with Docker Compose. It exercises both installers, the retained proxy configuration, real MCP calls (including all 22 contracts and annotations), container isolation, standalone loopback binding and offline parser tests. CI runs the same command; no Amazon network requests are required.

MIT licensed. The scraper is derived from [Omkar Cloud's Amazon Scraper](https://github.com/omkarcloud/amazon-scraper).

For upstream provenance and update procedure, see [UPSTREAM.md](UPSTREAM.md).
