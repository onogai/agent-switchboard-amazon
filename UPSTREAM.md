# Upstream synchronization

Source: https://github.com/omkarcloud/amazon-scraper/tree/f43af41a06125d6267585c22fa84ffcf77eb9d79

The repository is a standalone source import, not a GitHub fork with shared history. Keep upstream runtime imports separate from integration patches. The sync commit imports exact Python runtime blobs from the pinned revision (amazon/*.py, scraper_utils runtime helpers, and root runtime modules). Exclude upstream REST server, hosted Claude plugin, images and test fixtures. Future updates should replace these files from a pinned upstream revision, then reapply the small local diff to config.py, amazon/fetch.py and amazon/parsers.py. Keep MCP tools and deployment files local.

Local deviations: read retained /data/proxy-url before AMAZON_PROXY; cache only confirmed delivery locations; do not include raw transport exception text in errors or egress logs. Retain Spanish storefront fixes: visible main price when its accessibility span is blank, localized Amazon's Choice badge, and combined seller/shipper label. MCP unwraps DontCache. No new tools, hosted service, image download endpoint, REST server or dependency changes. Upstream image helpers are imported by schema definitions but image download is not exposed and Pillow is lazy-imported only on that path.

Pool default: 40 uses / 1800 seconds, exclusive lending, one native curl handle per session. Expiry is checked on reuse/return, not a periodic global cleanup. This does not prove a global memory cap or RSS reduction.

Validation: existing deployment smoke and 22 MCP contracts, offline regression tests including pool reuse and expiry. Live memory comparison remains to be performed on the same Docker host and workload, with baseline, sequential and concurrent requests, and idle measurements. Do not equate retained RSS with a confirmed leak.
