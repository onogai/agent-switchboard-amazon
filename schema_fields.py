"""Request validation for the Amazon MCP tools."""

import re

from marshmallow import RAISE, Schema, ValidationError, fields, validate


_TRUE = {"true", "1", "yes", "y", "on"}


_FALSE = {"false", "0", "no", "n", "off", ""}


LANGUAGE_CODES = frozenset("""
aa ab ae af ak am an ar as av ay az ba be bg bh bi bm bn bo br bs ca ce ch co cr cs cu cv cy da de dv dz ee el en eo
es et eu fa ff fi fj fo fr fy ga gd gl gn gu gv ha he hi ho hr ht hu hy hz ia id ie ig ii ik io is it iu ja jv ka kg
ki kj kk kl km kn ko kr ks ku kv kw ky la lb lg li ln lo lt lu lv mg mh mi mk ml mn mr ms mt my na nb nd ne ng nl nn
no nr nv ny oc oj om or os pa pi pl ps pt qu rm rn ro ru rw sa sc sd se sg si sk sl sm sn so sq sr ss st su sv sw ta
te tg th ti tk tl tn to tr ts tt tw ty ug uk ur uz ve vi vo wa wo xh yi yo za zh zu
""".split())


class BaseSchema(Schema):
    """Unknown query params are rejected (a typo must not silently no-op)."""

    class Meta:
        unknown = RAISE


def load_query(schema_cls, query):
    """Load arguments or return the message and per-field validation errors."""
    try:
        return schema_cls().load(query), None
    except ValidationError as e:
        messages = e.normalized_messages()
        flat = "; ".join(f"{k}: {' '.join(v) if isinstance(v, list) else v}" for k, v in messages.items())
        return None, {"error": f"Invalid parameters: {flat}", "errors": messages}


class StrippedString(fields.String):
    """String with whitespace collapsed; empty -> error when required, else None."""

    def _deserialize(self, value, attr, data, **kwargs):
        value = super()._deserialize(value, attr, data, **kwargs)
        value = " ".join(value.split())
        if not value:
            if self.required:
                raise ValidationError("Must not be empty.")
            return None
        return value


class QueryField(StrippedString):
    """Free-text search term, required, 1-200 chars by default."""

    def __init__(self, max_length=200, **kwargs):
        kwargs.setdefault("required", True)
        kwargs.setdefault("validate", validate.Length(min=1, max=max_length))
        super().__init__(**kwargs)


class RefField(StrippedString):
    """ONE param that accepts a bare id OR a full site link. Subclasses set
    `resolver` (a function raising ValueError with a user-facing message) or
    pass `resolver=` at construction:

        class ProductRefField(RefField):
            resolver = staticmethod(refs.resolve_product_ref)
    """
    resolver = None

    def __init__(self, resolver=None, **kwargs):
        kwargs.setdefault("required", True)
        super().__init__(**kwargs)
        if resolver is not None:
            self._resolver = resolver
        else:
            self._resolver = type(self).resolver

    def _deserialize(self, value, attr, data, **kwargs):
        value = super()._deserialize(value, attr, data, **kwargs)
        if value is None:
            return None
        if self._resolver is None:
            return value
        try:
            return self._resolver(value)
        except ValueError as e:
            raise ValidationError(str(e))


class Flag(fields.Field):
    """Boolean query flag: true/false, 1/0, yes/no, on/off (case-insensitive).
    Defaults to None (= "not specified") unless load_default is given."""

    def __init__(self, **kwargs):
        kwargs.setdefault("load_default", None)
        super().__init__(**kwargs)

    def _deserialize(self, value, attr, data, **kwargs):
        if isinstance(value, bool):
            return value
        low = str(value).strip().lower()
        if low in _TRUE:
            return True
        if low in _FALSE:
            return False
        raise ValidationError("Must be true or false.")


class PageField(fields.Integer):
    """1-based page, default 1, capped at max_page."""

    def __init__(self, max_page=100, **kwargs):
        kwargs.setdefault("load_default", 1)
        kwargs.setdefault("validate", validate.Range(min=1, max=max_page))
        super().__init__(strict=False, **kwargs)


class PageSizeField(fields.Integer):
    def __init__(self, default=10, max_size=50, **kwargs):
        kwargs.setdefault("load_default", default)
        kwargs.setdefault("validate", validate.Range(min=1, max=max_size))
        super().__init__(strict=False, **kwargs)


class LimitField(PageSizeField):
    """Maximum number of results (default 10, max 50 unless overridden)."""


class PositiveInt(fields.Integer):
    """Optional integer >= 1 (counts, quantities, ids given as numbers)."""

    def __init__(self, max_value=None, **kwargs):
        kwargs.setdefault("load_default", None)
        kwargs.setdefault("validate", validate.Range(min=1, max=max_value))
        super().__init__(strict=False, **kwargs)


class NonNegativeNumber(fields.Float):
    """Optional float >= 0."""

    def __init__(self, **kwargs):
        kwargs.setdefault("load_default", None)
        kwargs.setdefault("validate", validate.Range(min=0))
        super().__init__(**kwargs)


class Price(NonNegativeNumber):
    """Price bound in the request's currency."""


class ChoiceField(StrippedString):
    """Case-insensitive choice. `choices` is a list of public values, OR a
    dict {public value: upstream token} in which case the mapped token is
    returned. Optional by default."""

    def __init__(self, choices, **kwargs):
        kwargs.setdefault("required", False)
        kwargs.setdefault("load_default", None)
        super().__init__(**kwargs)
        self.value_map = dict(choices) if isinstance(choices, dict) else None
        self.choices = [str(c).lower() for c in (choices.keys() if isinstance(choices, dict) else choices)]
        self._lookup = {c.lower(): c for c in (choices.keys() if isinstance(choices, dict) else choices)}

    def _deserialize(self, value, attr, data, **kwargs):
        value = super()._deserialize(value, attr, data, **kwargs)
        if value is None:
            return None
        key = self._lookup.get(value.lower())
        if key is None:
            raise ValidationError(f"Must be one of: {', '.join(self.choices)}.")
        return self.value_map[key] if self.value_map is not None else str(key).lower()


class CommaListField(fields.Field):
    """'a, b,A' -> ['A', 'B'] (trimmed, deduped; upper-cased by default).
    `allowed` restricts values (case-insensitive) and `value_map` maps each
    accepted value to an upstream token."""

    def __init__(self, allowed=None, value_map=None, upper=True, max_items=10, **kwargs):
        kwargs.setdefault("load_default", None)
        super().__init__(**kwargs)
        self.upper = upper
        self.max_items = max_items
        source = list(value_map.keys()) if value_map else list(allowed or [])
        self._allowed = {str(a).lower(): a for a in source} if source else None
        self.value_map = value_map

    def _deserialize(self, value, attr, data, **kwargs):
        items = []
        for raw in str(value).split(","):
            item = raw.strip()
            if not item:
                continue
            if self._allowed is not None:
                canonical = self._allowed.get(item.lower())
                if canonical is None:
                    raise ValidationError(f"'{item}' is not one of: {', '.join(str(a) for a in self._allowed.values())}.")
                item = self.value_map[canonical] if self.value_map else canonical
            elif self.upper:
                item = item.upper()
            if item not in items:
                items.append(item)
        if not items:
            return None
        if len(items) > self.max_items:
            raise ValidationError(f"At most {self.max_items} values.")
        return items


class LanguageCodeField(StrippedString):
    """ISO 639-1 code ("en"), or a locale tag ("en-US" -> kept as "en-US")
    when allow_locale=True. Lower-cases the language part. Optional."""

    def __init__(self, allow_locale=True, **kwargs):
        kwargs.setdefault("required", False)
        kwargs.setdefault("load_default", None)
        super().__init__(**kwargs)
        self.allow_locale = allow_locale

    def _deserialize(self, value, attr, data, **kwargs):
        value = super()._deserialize(value, attr, data, **kwargs)
        if value is None:
            return None
        lang, sep, region = value.replace("_", "-").partition("-")
        lang = lang.lower()
        if lang not in LANGUAGE_CODES or (region and not self.allow_locale):
            raise ValidationError("Must be an ISO 639-1 language code (en, fr, de, ...).")
        if region:
            if not (len(region) == 2 and region.isalpha()):
                raise ValidationError("Locale must look like en-US.")
            return f"{lang}-{region.upper()}"
        return lang
