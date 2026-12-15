"""Offline parser and request-validation tests using synthetic input."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from amazon import fetch, parsers as P, refs, schemas as S, sites
from schema_fields import load_query

US = sites.site("US")
DE = sites.site("DE")


class ParserTests(unittest.TestCase):
    def test_resolve_product(self):
        assert refs.resolve_product("b00939i7ek") == "B00939I7EK"
        assert refs.resolve_product("0132350882") == "0132350882"
        assert refs.resolve_product("https://www.amazon.com/Ninja-Kitchen-System/dp/B00939I7EK/ref=sr_1_1?keywords=x") == "B00939I7EK"
        assert refs.resolve_product("https://www.amazon.de/gp/product/B0DS2LB2DT") == "B0DS2LB2DT"
        assert refs.resolve_product("amazon.co.uk/product-reviews/B0HGXMZ2SD") == "B0HGXMZ2SD"
        with self.assertRaises(ValueError):
            refs.resolve_product("not-an-asin")
        with self.assertRaises(ValueError):
            refs.resolve_product("https://www.amazon.com/s?k=laptop")

    def test_resolve_seller_and_influencer(self):
        assert refs.resolve_seller("A000000000001") == "A000000000001"
        assert refs.resolve_seller("https://www.amazon.com/sp?ie=UTF8&seller=A000000000002&isAmazonFulfilled=1") == "A000000000002"
        assert refs.resolve_seller("https://www.amazon.com/s?me=A000000000003&marketplaceID=ATVPDKIKX0DER") == "A000000000003"
        assert refs.resolve_influencer("@examplecreator") == "examplecreator"
        assert refs.resolve_influencer("https://www.amazon.com/shop/examplecreator?tag=x") == "examplecreator"
        assert refs.resolve_post("https://www.amazon.com/shop/examplecreator/list/EXAMPLEPOST01?tag=x") == {"handle": "examplecreator", "id": "EXAMPLEPOST01"}
        assert refs.resolve_post("EXAMPLEPOST01") == {"handle": None, "id": "EXAMPLEPOST01"}

    def test_resolve_node_and_bestseller_category(self):
        assert refs.resolve_node("172282") == "172282"
        assert refs.resolve_node("https://www.amazon.com/s?k=laptop&i=computers&rh=n%3A172282%2Cn%3A541966&dc") == "541966"
        assert refs.resolve_node("https://www.amazon.com/b?node=172282") == "172282"
        assert refs.resolve_bestseller_category("electronics") == "electronics"
        assert refs.resolve_bestseller_category("") == ""
        assert refs.resolve_bestseller_category("https://www.amazon.com/Best-Sellers-Software-Business-Office/zgbs/software/229535/ref=zg_bs_nav") == "software/229535"
        assert refs.resolve_bestseller_category("https://www.amazon.com/gp/new-releases/electronics/") == "electronics"
        assert refs.resolve_query("https://www.amazon.co.uk/s?k=head+phones&i=electronics") == "head phones"
        assert refs.country_of("https://www.amazon.co.uk/dp/B0HGXMZ2SD") == "GB"
        assert refs.country_of("B0HGXMZ2SD") is None
        assert refs.page_type("https://www.amazon.com/dp/B00939I7EK") == "product"
        assert refs.page_type("https://www.amazon.com/gp/bestsellers/software/") == "bestsellers"
        assert refs.page_type("https://www.amazon.com/s?k=laptop") == "search"

    def test_schemas_infer_country_from_links(self):
        data, err = load_query(S.ProductDetailsSchema, {"product": "https://www.amazon.co.uk/dp/B0HGXMZ2SD"})
        assert err is None and data["country"] == "GB" and data["product"] == "B0HGXMZ2SD"
        data, _ = load_query(S.ProductDetailsSchema, {"product": "https://www.amazon.co.uk/dp/B0HGXMZ2SD", "country": "de"})
        assert data["country"] == "DE"
        data, _ = load_query(S.SearchSchema, {"query": "laptop", "country": "uk", "is_prime": "1", "max_price": "500"})
        assert data["country"] == "GB" and data["is_prime"] is True and data["max_price"] == 500.0
        data, _ = load_query(S.BulkSchema, {"products": "B00939I7EK, https://www.amazon.com/dp/B09SM24S8C,b00939i7ek"})
        assert data["products"] == ["B00939I7EK", "B09SM24S8C"]
        _, err = load_query(S.BulkSchema, {})
        assert err and "products" in err["errors"]
        _, err = load_query(S.SearchSchema, {"query": "x", "sort": "nope"})
        assert err and "sort" in err["errors"]
        _, err = load_query(S.SearchSchema, {"query": "x", "bogus": "1"})
        assert err and "bogus" in err["errors"]
        data, _ = load_query(S.CategoryProductsSchema, {"category": "https://www.amazon.com/s?rh=n:172282,n:541966"})
        assert data["node"] == "541966" and "category" not in data

    def test_helpers(self):
        assert P.money("$1,299.99", "USD") == {"amount": 1299.99, "currency": "USD"}
        assert P.money("€749.00", "USD")["currency"] == "EUR"
        assert P.money("INR 372,862.44", "USD") == {"amount": 372862.44, "currency": "INR"}
        assert P.money("$4,699.00", "AUD") == {"amount": 4699.0, "currency": "AUD"}
        assert P.money("C$19.99", "USD")["currency"] == "CAD"
        assert P.rating_of("4.7 out of 5 stars") == 4.7
        assert P.rating_of("4,2 von 5 Sternen") == 4.2
        assert P.to_int("(43,049)") == 43049
        assert P.bought_past_month("6K+ bought in past month") == 6000
        assert P.bought_past_month("200+ bought in past month") == 200
        assert P.iso_date("July 26, 2026") == "2026-07-26"
        assert P.iso_date("27 August 2026") == "2026-08-27"
        assert P.full_image("https://m.media-amazon.com/images/I/61kp09SeFyL._AC_UY218_.jpg") == "https://m.media-amazon.com/images/I/61kp09SeFyL.jpg"
        assert P.absolute(US, "/Lenovo-X/dp/B0CBJ46QZX/ref=sr_1_5?dib=abc&keywords=laptop&qid=1&sr=8-5") == "https://www.amazon.com/Lenovo-X/dp/B0CBJ46QZX"
        assert P.node_in("/s?k=laptop&i=computers&rh=n%3A172282%2Cn%3A541966") == "541966"
        assert P.snake("Best Sellers Rank") == "best_sellers_rank"

    def test_product_price_uses_visible_main_price_when_offscreen_is_blank(self):
        html = '''<div id="apex_desktop"><div class="apex-core-price-identifier">
          <span class="priceToPay"><span class="a-offscreen"> </span>
            <span aria-hidden="true"><span class="a-price-whole">61<span>,</span></span><span class="a-price-fraction">90</span><span>€</span></span>
          </span><span class="savingsPercentage">-23 %</span>
          <span class="basisPrice"><span class="a-offscreen">79,90€</span></span>
          <div class="payment-option"><span class="a-price"><span class="a-offscreen">15,87€</span></span></div>
        </div></div>'''
        assert P._price(P.soup(html), "EUR") == {
            "amount": 61.9, "currency": "EUR", "list_price": 79.9,
            "savings_percent": 23.0, "savings_amount": 18.0, "unit_price": None,
        }

    def test_product_page_spanish_choice_and_combined_merchant(self):
        html = '''<span id="productTitle">Parrilla eléctrica</span>
          <div id="acBadge_feature_div"><div class="mvt-ac-badge-wrapper">Opción Amazon</div></div>
          <div id="merchantInfoFeature_feature_div">
            <div class="offer-display-feature-label">Remitente / Vendedor</div>
            <div class="offer-display-feature-text"><span class="offer-display-feature-text-message">Amazon</span></div>
          </div>'''
        product = P.product_page(html, sites.site("ES"))
        assert product["badges"]["is_amazons_choice"] is True
        assert product["buybox"]["seller"]["name"] == "Amazon"
        assert product["buybox"]["ships_from"] == "Amazon"
        assert product["buybox"]["is_sold_by_amazon"] is True

    def test_aapi_product_shape(self):
        raw_entity = {"entity": {"buyingOptions": [{"price": {"entity": {"priceToPay": {"moneyValueOrRange": {"value": {"amount": "104.99", "unit": "USD"}}},
                                                                         "basisPrice": {"moneyValueOrRange": {"value": {"amount": "299.99", "unit": "USD"}}},
                                                                         "savings": {"percentage": {"value": 65}}}},
                                                     "dealBadge": {"entity": {"label": {"content": {"fragments": [{"text": "65% off"}]}},
                                                                              "messaging": {"content": {"fragments": [{"text": "Limited time deal"}]}}}},
                                                     "dealDetails": {"entity": {"type": "BEST_DEAL", "state": "AVAILABLE", "id": "52f15f5c", "endTime": "2026-10-08T06:59:59.000Z"}}}]}}
        deal = P.aapi_product(raw_entity, US)
        assert deal == {"price": 104.99, "currency": "USD", "list_price": 299.99, "savings_percent": 65.0, "badge": "65% off",
                        "message": "Limited time deal", "type": "BEST_DEAL", "state": "AVAILABLE", "ends_at": "2026-10-08T06:59:59.000Z", "id": "52f15f5c"}

    def test_parsers_never_crash_on_empty_pages(self):
        for fn in (P.search_page, P.product_page, P.offers_page, P.bestsellers_page, P.seller_page, P.influencer_list_page):
            assert isinstance(fn("<html></html>", US), dict)
        assert P.influencer_page("<html></html>", US, "x")["posts"] == []
        assert P.bestsellers_acp_page("", US) == []

    def test_locale_cookie_and_accept_language(self):
        # the language cookie is per marketplace; only amazon.com uses lc-main
        assert sites.locale_cookie(sites.site("US")) == "lc-main"
        assert sites.locale_cookie(DE) == "lc-acbde"
        assert sites.locale_cookie(sites.site("GB")) == "lc-acbuk"
        assert sites.locale_cookie(sites.site("JP")) == "lc-acbjp"
        assert sites.accept_language("de_DE") == "de-DE,de;q=0.9,en;q=0.5"
        assert sites.accept_language("en_GB") == "en-GB,en;q=0.9"

    def test_fallback_render_detection(self):
        from types import SimpleNamespace
        from amazon import fetch

        class Cookie:
            def __init__(self, name):
                self.name = name

        def sess(*names):
            return SimpleNamespace(curl=SimpleNamespace(cookies=SimpleNamespace(jar=[Cookie(n) for n in names])))

        html = "<!doctype html><html lang=de-de>" + "x" * 60_000
        # the real thing: fallback header, no content-type, no session cookie
        degraded = SimpleNamespace(status_code=200, headers={"x-edgex-ers-fallback-status": "success"}, text=html)
        assert fetch.is_fallback_render(sess("ak_bmsc", "i18n-prefs", "lc-acbde"), degraded)
        # header alone is enough, even if a cookie slipped in
        assert fetch.is_fallback_render(sess("session-id"), degraded)
        # no header, but a full page that opened no session
        quiet = SimpleNamespace(status_code=200, headers={}, text=html)
        assert fetch.is_fallback_render(sess("i18n-prefs", "lc-acbde"), quiet)
        # normal render
        good = SimpleNamespace(status_code=200, headers={"content-type": "text/html;charset=UTF-8"}, text=html)
        assert not fetch.is_fallback_render(sess("i18n-prefs", "session-id", "ubid-acbde"), good)
        # stubs / interstitials and JSON are judged elsewhere
        assert not fetch.is_fallback_render(sess(), SimpleNamespace(status_code=200, headers={}, text="<html>" + "x" * 2_000))
        assert not fetch.is_fallback_render(sess(), SimpleNamespace(status_code=200, headers={}, text="{" + "x" * 60_000))
        assert not fetch.is_fallback_render(sess(), SimpleNamespace(status_code=503, headers={}, text=html))

    def test_search_page(self):
        page = P.search_page("""
          <div data-component-type="s-search-result" data-asin="B000000001" data-index="2">
            <h2><span>Example laptop</span></h2>
            <div data-cy="price-recipe"><span class="a-price"><span class="a-offscreen">$999.95</span></span></div>
          </div>
          <div data-component-type="s-search-result" data-asin="B000000002" class="AdHolder">
            <h2><span>Sponsored example</span></h2>
          </div>
          <span class="s-pagination-item s-pagination-selected">2</span><span class="s-pagination-item s-pagination-disabled">5</span>
        """, US)
        first, sponsored = page["results"]
        assert first["asin"] == "B000000001" and first["title"] == "Example laptop"
        assert first["price"]["amount"] == 999.95 and first["price"]["currency"] == "USD"
        assert not first["is_sponsored"] and sponsored["is_sponsored"]
        assert page["current_page"] == 2 and page["total_pages"] == 5

    def test_product_and_inline_review(self):
        page = P.product_page("""
          <input name="ASIN" value="B000000001"><span id="productTitle">Example mixer</span>
          <div id="availability">In Stock</div>
          <div id="apex_desktop"><span class="priceToPay"><span class="a-offscreen">$24.99</span></span></div>
          <div data-hook="review" id="customer_review-EXAMPLE">
            <a class="a-profile"><span class="a-profile-name">Example reviewer</span></a>
            <span data-hook="review-date">Reviewed in the United States on July 1, 2026</span>
            <span data-hook="avp-badge">Verified Purchase</span>
            <div data-hook="reviewText">Works as expected.</div>
          </div>
        """, US)
        assert page["title"] == "Example mixer" and page["asin"] == "B000000001"
        assert page["availability"]["is_in_stock"] and page["price"]["amount"] == 24.99
        review, = page["top_reviews"]
        assert review["id"] == "EXAMPLE" and review["date"] == "2026-07-01"
        assert review["is_verified_purchase"] and review["text"] == "Works as expected."

    def test_subscription_price_does_not_replace_one_time_price(self):
        page = P.product_page("""
          <span id="productTitle">Testartikel</span>
          <div id="apex_desktop">
            <span class="priceToPay"><span class="a-offscreen">29,12 €</span></span>
            <span class="basisPrice"><span class="a-offscreen">29,12 €</span></span>
            <span class="savingsPercentage">-5 %</span>
          </div>
        """, DE)
        assert page["price"]["amount"] == 29.12 and page["price"]["currency"] == "EUR"
        assert page["price"]["list_price"] is None and page["price"]["savings_percent"] is None

    def test_offers_page(self):
        page = P.offers_page("""
          <input id="aod-total-offer-count" value="3">
          <div id="aod-pinned-offer"><span class="a-price"><span class="a-offscreen">$24.99</span></span></div>
          <div id="aod-offer">
            <div id="aod-offer-heading">Used</div>
            <div id="aod-offer-soldBy"><a href="/sp?seller=A000000000000">Example seller</a></div>
            <span class="a-price"><span class="a-offscreen">$14.99</span></span>
          </div>
        """, US)
        pinned, used = page["offers"]
        assert page["has_more"] and page["other_offers_count"] == 3
        assert pinned["is_pinned"] and pinned["price"]["amount"] == 24.99
        assert used["condition"] == "Used" and used["seller"]["id"] == "A000000000000"
        assert used["price"]["amount"] == 14.99

    def test_ranked_list_and_categories(self):
        page = P.bestsellers_page("""
          <h1>Amazon Best Sellers</h1>
          <div class="zg-browse-item"><a href="/zgbs/electronics/10">Example subcategory</a></div>
          <div id="gridItemRoot">
            <span data-asin="B000000001" class="line-clamp">Example product</span>
            <span class="zg-bdg-text">#1</span><span class="p13n-sc-price">$9.50</span>
          </div>
        """, US)
        item, = page["items"]
        assert item["rank"] == 1 and item["price"] == {"amount": 9.5, "currency": "USD"}
        assert page["tree"][0]["path"] == "electronics/10"

    def test_seller_and_feedback(self):
        page = P.seller_page("""
          <h1 id="seller-name">Example seller</h1>
          <a id="example" href="/sp?seller=A000000000000">Profile</a>
          <div id="page-section-seller-header">80% positive (20 total ratings)</div>
        """, US)
        assert page["id"] == "A000000000000" and page["name"] == "Example seller"
        assert page["rating"]["positive_percent"] == 80 and page["rating"]["count"] == 20
        feedback = P.feedback_item({
            "rater": "Example shopper", "rating": 4,
            "ratingData": {"date": "July 1, 2026", "text": {"expandedText": "Arrived on time."}},
        }, US)
        assert feedback["rating"] == 4 and feedback["text"] == "Arrived on time."
        assert feedback["date"] == "2026-07-01"

    def test_influencer_posts(self):
        page = P.influencer_page("""
          <title>Example Creator's Amazon Page</title>
          <div data-aci="amzn1.ideas.EXAMPLE" class="list-item">
            <a href="/shop/example/list/EXAMPLE"><span class="list-title">Example list</span></a>
            <span data-asin="amzn1.asin.B000000001"></span>
          </div>
        """, US, "example")
        post, = page["posts"]
        assert page["name"] == "Example Creator"
        assert post["type"] == "list" and post["product_asins"] == ["B000000001"]

    def test_delivery_location_updates_anonymous_session(self):
        session = SimpleNamespace(
            site=US, located=None, glow_token="synthetic", headers=dict, curl=Mock()
        )
        session.curl.get.return_value.text = 'CSRF_TOKEN: "synthetic"'
        response = session.curl.post.return_value
        response.status_code = 200
        response.text = "{}"
        response.json.return_value = {"isAddressUpdated": True}

        assert fetch.set_location(session, "10002")
        url, = session.curl.post.call_args.args
        assert url.endswith("/glow/address-change")
        assert session.curl.post.call_args.kwargs["json"]["zipCode"] == "10002"
        assert session.located == "10002"
        assert not fetch.set_location(session, "10002")
        session.curl.post.assert_called_once()

    def test_failed_delivery_location_is_not_cached(self):
        session = SimpleNamespace(
            site=US, located="10001", glow_token="synthetic", headers=dict, curl=Mock()
        )
        session.curl.get.return_value.text = 'CSRF_TOKEN: "synthetic"'
        response = session.curl.post.return_value
        response.status_code = 200
        response.text = "{}"
        response.json.side_effect = [{"isAddressUpdated": False}, {"isAddressUpdated": True}]
        assert not fetch.set_location(session, "10002")
        assert session.located is None
        assert fetch.set_location(session, "10002")
        assert session.located == "10002"
        assert session.curl.post.call_count == 2

    def test_delivery_location_transport_failure_is_not_cached(self):
        session = SimpleNamespace(
            site=US, located="10001", glow_token="synthetic", headers=dict, curl=Mock()
        )
        session.curl.get.return_value.text = 'CSRF_TOKEN: "synthetic"'
        session.curl.post.side_effect = RuntimeError("transport failed")
        assert not fetch.set_location(session, "10002")
        assert session.located is None

    def test_click_through_page_detected(self):
        html = """
          <form action="/errors_page/validateCaptcha">
            <input type="hidden" name="amzn" value="example">
            <input type="hidden" name="amzn-r" value="/dp/B000000001">
            <input type="hidden" name="field-keywords" value="">
          </form>
        """
        assert fetch.is_click_through(html) and fetch.is_captcha(html)
        assert not fetch.is_click_through("<html>Example product page</html>")

    def test_transport_error_cannot_echo_proxy_credentials(self):
        session = Mock()
        session.curl.request.side_effect = RuntimeError("Proxy URL contained a secret")
        with patch.object(fetch._sessions, "borrow", return_value=session), patch.object(fetch._sessions, "give_back"), patch.object(fetch, "_note_failure"), patch.object(fetch, "RETRIES", 0):
            with self.assertRaisesRegex(fetch.AmazonUpstreamError, r"^suggestions: transport failure \(RuntimeError\)$"):
                fetch._request("US", "GET", "/api/2017/suggestions", purpose="aapi", label="suggestions")

    def test_deal_product_and_suggestion(self):
        product = P.deal_product({
            "asin": "B000000001", "title": "Example sale",
            "image": {"hiRes": {"physicalId": "example-image"}},
        }, US)
        assert product["link"] == "https://www.amazon.com/dp/B000000001"
        assert product["image"].endswith("/example-image.jpg") and product["deal"] is None
        assert P.suggestion({"value": "example", "type": "KEYWORD"}) == {
            "value": "example", "type": "keyword"
        }

    def test_prime_search_uses_marketplace_refinement(self):
        from amazon import search

        facets = {"refinements": [{"id": "p_85", "options": [{"value": "123"}]}]}
        result = {"results": [{"asin": "B000000001"}], "current_page": 2, "total_pages": 3}
        with patch.object(fetch, "page") as page, patch.object(P, "search_page", side_effect=[facets, result]):
            response = search.category_products("172282", country="US", page=2, is_prime=True)
        unfiltered, filtered = (call.args[2] for call in page.call_args_list)
        assert unfiltered["rh"] == "n:172282" and "page" not in unfiltered
        assert filtered["rh"] == "n:172282,p_85:123" and filtered["page"] == "2"
        assert response["applied_refinements"] == ["p_85:123"]
        assert response["results"] == [{"asin": "B000000001"}]


class SessionPoolTests(unittest.TestCase):
    def test_reuse_across_threads_and_retire_on_budget(self):
        import threading
        import identity_pool
        retired = []
        pool = identity_pool.Pool("test", lambda key, hint: identity_pool.Identity(),
                                  mode="exclusive", budget=2,
                                  on_retire=lambda ident, reason: retired.append(ident))
        seen = []
        def use():
            ident = pool.borrow("ES")
            seen.append(ident)
            pool.give_back(ident)
        for _ in range(3):
            thread = threading.Thread(target=use)
            thread.start()
            thread.join()
        self.assertEqual(len(seen), 3)
        self.assertIs(seen[0], seen[1])
        self.assertIsNot(seen[1], seen[2])
        self.assertEqual(retired, [seen[0]])
        pool.clear()

    def test_expired_session_is_retired_on_next_borrow(self):
        import identity_pool
        retired = []
        pool = identity_pool.Pool("test", lambda key, hint: identity_pool.Identity(),
                                  mode="exclusive", max_age=1,
                                  on_retire=lambda ident, reason: retired.append(ident))
        first = pool.borrow("ES")
        pool.give_back(first)
        first.minted_at -= 2
        second = pool.borrow("ES")
        self.assertIsNot(first, second)
        self.assertEqual(retired, [first])
        pool.give_back(second)
        pool.clear()

    def test_dont_cache_is_unwrapped_at_mcp_boundary(self):
        from cache import DontCache
        from mcp_server import _call
        with patch("mcp_server.load_query", return_value=({}, None)):
            self.assertEqual(_call(None, lambda: DontCache({"results": []})), {"results": []})
