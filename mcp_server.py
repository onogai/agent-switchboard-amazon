"""Private MCP frontend for the scraper's public Amazon data functions.

Run behind an authenticated MCP gateway. This server has no authentication of
its own and should only be reachable on a private container network.
"""
import asyncio

from fastmcp import FastMCP
from mcp.types import ToolAnnotations

from amazon import influencers, products, rankings, schemas, search, sellers
from schema_fields import load_query
from cache import DontCache

mcp = FastMCP("Amazon Scraper")

LOCAL_READ = ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False,
)
# Anonymous session setup (cookies, delivery region and challenges) is
# incidental to retrieving public data, not a caller-visible write operation.
EXTERNAL_READ = ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True,
)


def _call(schema, function, **kwargs):
    data, error = load_query(schema, {key: value for key, value in kwargs.items() if value is not None})
    if error:
        raise ValueError(error["error"])
    result = function(**data)
    return result.data if isinstance(result, DontCache) else result


@mcp.tool(annotations=LOCAL_READ)
def status() -> dict:
    """Check that the Amazon scraper MCP backend is running without contacting Amazon."""
    return {"status": "ok"}


@mcp.tool(annotations=EXTERNAL_READ)
async def product_details(product: str, country: str | None = None, language: str | None = None,
                          postal_code: str | None = None) -> dict:
    """Get public Amazon product details, price, availability, seller, images and top reviews. Product is an ASIN or Amazon product URL; country=ES selects Amazon Spain. Prices are unauthenticated and may differ from Prime member prices."""
    return await asyncio.to_thread(_call, schemas.ProductDetailsSchema, products.details,
                                   product=product, country=country, language=language, postal_code=postal_code)


@mcp.tool(annotations=EXTERNAL_READ)
async def product_bulk(products_csv: str, country: str | None = None, language: str | None = None,
                       postal_code: str | None = None) -> dict:
    """Get concise public details for up to 10 comma-separated Amazon ASINs or product URLs."""
    return await asyncio.to_thread(_call, schemas.BulkSchema, products.bulk,
                                   products=products_csv, country=country, language=language, postal_code=postal_code)


@mcp.tool(annotations=EXTERNAL_READ)
async def product_offers(product: str, country: str | None = None, language: str | None = None,
                         page: int = 1, condition: str = "all", prime_only: bool = False,
                         postal_code: str | None = None) -> dict:
    """List public offers for an ASIN. prime_only filters Prime-eligible offers; it does not log in or reveal Prime member-only prices."""
    return await asyncio.to_thread(_call, schemas.OffersSchema, products.offers,
                                   product=product, country=country, language=language, page=page,
                                   condition=condition, prime_only=prime_only, postal_code=postal_code)


@mcp.tool(annotations=EXTERNAL_READ)
async def product_reviews(product: str, country: str | None = None, language: str | None = None) -> dict:
    """Get the top public reviews shown inline on an Amazon product page; full review pagination requires login."""
    return await asyncio.to_thread(_call, schemas.ProductSchema, products.reviews,
                                   product=product, country=country, language=language)


@mcp.tool(annotations=EXTERNAL_READ)
async def product_variations(product: str, country: str | None = None, language: str | None = None) -> dict:
    """List a product's known size, style or color variations and their ASINs."""
    return await asyncio.to_thread(_call, schemas.ProductSchema, products.variations,
                                   product=product, country=country, language=language)


@mcp.tool(annotations=EXTERNAL_READ)
async def search_products(query: str, country: str | None = None, language: str | None = None,
                          page: int = 1, sort: str = "relevance", category: str | None = None,
                          min_price: float | None = None, max_price: float | None = None,
                          brand: str | None = None, is_prime: bool | None = None) -> dict:
    """Search public Amazon listings by keyword or search URL. Supports marketplace, sort, department, price, brand and Prime-eligibility filters."""
    return await asyncio.to_thread(_call, schemas.SearchSchema, search.search,
                                   query=query, country=country, language=language, page=page, sort=sort,
                                   category=category, min_price=min_price, max_price=max_price,
                                   brand=brand, is_prime=is_prime)


@mcp.tool(annotations=EXTERNAL_READ)
async def best_sellers(category: str = "", country: str | None = None, language: str | None = None,
                       list_type: str = "best_sellers", page: int = 1) -> dict:
    """Get a public Amazon best-seller, new-release, mover, wish or gift list for a marketplace and category."""
    return await asyncio.to_thread(_call, schemas.BestsellersSchema, rankings.bestsellers,
                                   category=category, country=country, language=language,
                                   list_type=list_type, page=page)


@mcp.tool(annotations=EXTERNAL_READ)
async def deals(country: str | None = None, language: str | None = None, page: int = 1,
                min_discount: int | None = None, max_discount: int | None = None,
                sort: str = "featured", include_prices: bool = True) -> dict:
    """Get public Amazon deals with optional discount range and sort order. Price hydration can make this slower than other tools."""
    return await asyncio.to_thread(_call, schemas.DealsSchema, rankings.deals,
                                   country=country, language=language, page=page,
                                   min_discount=min_discount, max_discount=max_discount,
                                   sort=sort, include_prices=include_prices)


@mcp.tool(annotations=EXTERNAL_READ)
async def scrape_url(url: str, language: str | None = None, postal_code: str | None = None) -> dict:
    """Parse an Amazon product, search, seller, influencer, best-seller or deals URL and return matching public data. Only Amazon marketplace links are accepted."""
    return await asyncio.to_thread(_call, schemas.ScrapeUrlSchema, products.scrape_url,
                                   url=url, language=language, postal_code=postal_code)


@mcp.tool(annotations=EXTERNAL_READ)
async def search_autocomplete(query: str, country: str | None = None,
                              category: str | None = None, limit: int = 11) -> dict:
    """Get public Amazon search suggestions for a query and marketplace."""
    return await asyncio.to_thread(_call, schemas.AutocompleteSchema, search.autocomplete,
                                   query=query, country=country, category=category, limit=limit)


@mcp.tool(annotations=EXTERNAL_READ)
async def search_categories(country: str | None = None, language: str | None = None) -> dict:
    """List the search departments available on an Amazon marketplace."""
    return await asyncio.to_thread(_call, schemas.CategoriesSchema, search.categories,
                                   country=country, language=language)


@mcp.tool(annotations=EXTERNAL_READ)
async def category_tree(category: str, country: str | None = None,
                        language: str | None = None) -> dict:
    """Get an Amazon browse category's ancestors, children and refinements. Category accepts a node ID or category URL."""
    return await asyncio.to_thread(_call, schemas.CategoryTreeSchema, search.category_tree,
                                   category=category, country=country, language=language)


@mcp.tool(annotations=EXTERNAL_READ)
async def category_products(category: str, country: str | None = None,
                            language: str | None = None, page: int = 1,
                            sort: str = "relevance", min_price: float | None = None,
                            max_price: float | None = None, brand: str | None = None,
                            is_prime: bool | None = None) -> dict:
    """List public products in an Amazon browse category, with sorting and optional filters."""
    return await asyncio.to_thread(_call, schemas.CategoryProductsSchema, search.category_products,
                                   category=category, country=country, language=language, page=page,
                                   sort=sort, min_price=min_price, max_price=max_price,
                                   brand=brand, is_prime=is_prime)


@mcp.tool(annotations=EXTERNAL_READ)
async def product_lookup(identifier: str, country: str | None = None,
                         language: str | None = None) -> dict:
    """Look up public Amazon products by UPC, EAN, GTIN or ISBN identifier."""
    return await asyncio.to_thread(_call, schemas.LookupSchema, search.lookup,
                                   identifier=identifier, country=country, language=language)


@mcp.tool(annotations=EXTERNAL_READ)
async def best_seller_categories(category: str = "", country: str | None = None,
                                 language: str | None = None) -> dict:
    """List subcategories of an Amazon best-seller category or the marketplace root."""
    return await asyncio.to_thread(_call, schemas.BestsellerCategoriesSchema,
                                   rankings.bestseller_categories,
                                   category=category, country=country, language=language)


@mcp.tool(annotations=EXTERNAL_READ)
async def seller_details(seller: str, country: str | None = None,
                         language: str | None = None) -> dict:
    """Get a public Amazon seller profile by seller ID or seller URL."""
    return await asyncio.to_thread(_call, schemas.SellerSchema, sellers.profile,
                                   seller=seller, country=country, language=language)


@mcp.tool(annotations=EXTERNAL_READ)
async def seller_feedback(seller: str, country: str | None = None,
                          language: str | None = None, page: int = 1,
                          rating: str = "all", period: str = "lifetime",
                          sort: str = "recent") -> dict:
    """Get public feedback for an Amazon seller with rating and period filters."""
    return await asyncio.to_thread(_call, schemas.SellerFeedbackSchema, sellers.feedback,
                                   seller=seller, country=country, language=language,
                                   page=page, rating=rating, period=period, sort=sort)


@mcp.tool(annotations=EXTERNAL_READ)
async def seller_products(seller: str, country: str | None = None,
                          language: str | None = None, page: int = 1,
                          sort: str = "relevance", query: str | None = None) -> dict:
    """Search a public Amazon seller's product listings."""
    return await asyncio.to_thread(_call, schemas.SellerProductsSchema, sellers.products,
                                   seller=seller, country=country, language=language,
                                   page=page, sort=sort, query=query)


@mcp.tool(annotations=EXTERNAL_READ)
async def influencer_details(influencer: str, country: str | None = None,
                             language: str | None = None) -> dict:
    """Get a public Amazon influencer storefront and its first page of posts."""
    return await asyncio.to_thread(_call, schemas.InfluencerSchema, influencers.profile,
                                   influencer=influencer, country=country, language=language)


@mcp.tool(annotations=EXTERNAL_READ)
async def influencer_posts(influencer: str, country: str | None = None,
                           language: str | None = None, post_type: str = "all") -> dict:
    """List public posts from an Amazon influencer storefront."""
    return await asyncio.to_thread(_call, schemas.InfluencerPostsSchema, influencers.posts,
                                   influencer=influencer, country=country, language=language,
                                   post_type=post_type)


@mcp.tool(annotations=EXTERNAL_READ)
async def influencer_post_products(post: str, country: str | None = None,
                                   language: str | None = None,
                                   influencer: str | None = None) -> dict:
    """List products in a public Amazon influencer post. Use a full list URL or give the influencer handle too."""
    return await asyncio.to_thread(_call, schemas.InfluencerPostSchema, influencers.post_products,
                                   post=post, country=country, language=language,
                                   influencer=influencer)


if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=8769)
