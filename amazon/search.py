"""Amazon search, browse categories, product identifiers and suggestions.

Resolve the Prime filter from the marketplace's search refinements.
"""
from amazon import fetch, parsers as P, refs
from amazon.shared import context, paged_result

PER_PAGE = 24            # organic cards per page on the desktop layout (16-60 depending on layout)

SORTS = {
    "relevance": "relevanceblender",
    "price_low_to_high": "price-asc-rank",
    "price_high_to_low": "price-desc-rank",
    "reviews": "review-rank",
    "newest": "date-desc-rank",
    "best_sellers": "exact-aware-popularity-rank",
}


def _prime_refinement(site, params):
    """Read the marketplace-specific Prime filter from the result sidebar."""
    html = fetch.page(site["country"], "/s", params, label="search refinements")
    facets = {facet["id"]: facet for facet in P.search_page(html, site)["refinements"]}
    options = facets.get("p_85", {}).get("options", [])
    value = options[0].get("value") if options else None
    return f"p_85:{value}" if value else None


def _search_params(query=None, node=None, alias=None, page=1, sort=None, min_price=None, max_price=None, brand=None,
                   seller=None):
    params = {}
    if query:
        params["k"] = query
    if alias:
        params["i"] = alias
    if seller:
        params["me"] = seller
    rh = []
    if node:
        rh.append(f"n:{node}")
    if brand:
        rh.append(f"p_89:{brand}")
    if rh:
        params["rh"] = ",".join(rh)
        if node and not query:
            params["fs"] = "true"
    if min_price is not None:
        params["low-price"] = f"{min_price:g}"
    if max_price is not None:
        params["high-price"] = f"{max_price:g}"
    if sort and sort != "relevance":
        params["s"] = SORTS[sort]
    if page and page > 1:
        params["page"] = str(page)
    return params


def _run_search(site, locale, base_params, is_prime, page, **extra):
    prime_refinement = None
    if is_prime:
        unfiltered = {k: v for k, v in base_params.items() if k != "page"}
        prime_refinement = _prime_refinement(site, unfiltered)
        if prime_refinement:
            rh = base_params.get("rh")
            base_params["rh"] = f"{rh},{prime_refinement}" if rh else prime_refinement
    html = fetch.page(site["country"], "/s", base_params, language=locale, label="search")
    parsed = P.search_page(html, site)
    results = parsed.pop("results")
    total_pages = parsed.pop("total_pages", None)
    current = parsed.pop("current_page", page)
    total = parsed.pop("total_count", None)
    per_page = len(results) or PER_PAGE
    out = paged_result("results", results, current or page, per_page, total=None, has_more=(total_pages or 0) > (current or page), **extra)
    out["pagination"]["total_pages"] = total_pages or (1 if results else 0)
    out["pagination"]["total_count"] = total
    out["is_total_approximate"] = parsed.get("is_total_approximate")
    out["results_text"] = parsed.get("results_text")
    out["departments"] = parsed.get("departments")
    out["refinements"] = parsed.get("refinements")
    out["applied_refinements"] = [prime_refinement] if prime_refinement else None
    return out


def search(query, country=None, language=None, page=1, sort="relevance", category=None, node=None, min_price=None,
           max_price=None, brand=None, is_prime=None):
    site, locale = context(country, language)
    params = _search_params(query=query, node=node, alias=category, page=page, sort=sort, min_price=min_price,
                            max_price=max_price, brand=brand)
    return _run_search(site, locale, params, is_prime, page, query=query, country=site["country"], domain=site["host"])


def category_products(node, country=None, language=None, page=1, sort="relevance", min_price=None, max_price=None,
                      brand=None, is_prime=None):
    site, locale = context(country, language)
    params = _search_params(node=node, page=page, sort=sort, min_price=min_price, max_price=max_price, brand=brand)
    return _run_search(site, locale, params, is_prime, page, node_id=node, country=site["country"], domain=site["host"])


def lookup(identifier, country=None, language=None):
    """GTIN / UPC / EAN / ISBN (or any exact identifier) -> the products
    Amazon resolves it to (the search index matches identifiers exactly)."""
    site, locale = context(country, language)
    html = fetch.page(site["country"], "/s", {"k": identifier}, language=locale, label="lookup")
    parsed = P.search_page(html, site)
    results = [r for r in parsed["results"] if not r["is_sponsored"]]
    return {"identifier": identifier, "results": results, "count": len(results), "country": site["country"], "domain": site["host"]}


def autocomplete(query, country=None, category=None, limit=11):
    site, _ = context(country)
    body = fetch.completion(site["country"], {"prefix": query, "alias": category or "aps", "limit": str(limit)})
    rows = [P.suggestion(s) for s in (body or {}).get("suggestions") or []]
    return {"query": query, "suggestions": rows[:limit], "count": len(rows[:limit]), "country": site["country"]}


def categories(country=None, language=None):
    """The search departments (`category` aliases) of a marketplace, from
    the search box dropdown."""
    site, locale = context(country, language)
    html = fetch.page(site["country"], "/s", {"k": "amazon"}, language=locale, label="categories")
    parsed = P.search_page(html, site)
    rows = [a for a in parsed["search_aliases"] if a.get("id")]
    return {"categories": rows, "count": len(rows), "country": site["country"], "domain": site["host"]}


def category_tree(node, country=None, language=None):
    """A browse node's place in the department tree (ancestors, itself,
    children) plus the facets shown for it, from its /s?rh=n: page."""
    site, locale = context(country, language)
    html = fetch.page(site["country"], "/s", {"rh": f"n:{node}", "fs": "true"}, language=locale, label="category tree")
    parsed = P.search_page(html, site)
    departments = parsed["departments"]
    selected = next((d for d in departments if d["is_selected"]), None)
    idx = departments.index(selected) if selected else -1
    ancestors = [d for d in departments[:idx] if d.get("node_id") or d["name"].lower().startswith("any")] if idx >= 0 else []
    children = departments[idx + 1:] if idx >= 0 else departments
    return {
        "node_id": node,
        "name": selected["name"] if selected else None,
        "link": f"{site['base']}/s?rh=n:{node}",
        "ancestors": [{"name": a["name"], "node_id": a.get("node_id"), "link": a.get("link")} for a in ancestors],
        "children": [{"name": c["name"], "node_id": c.get("node_id"), "link": c.get("link")} for c in children],
        "products_count": parsed.get("total_count"),
        "refinements": parsed.get("refinements"),
        "country": site["country"],
        "domain": site["host"],
    }
