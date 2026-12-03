"""D18 Core dictionary, multiword alias matcher, and showcase category router."""

import re
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from heh_api.domain.taxonomy import SizeSystemKey
from heh_api.infrastructure.nlp.rules.normalize import NormalizationResult

EntityKind = Literal["category", "brand", "color", "size", "gender", "attribute", "model"]

_ACCESSORY_HEAD_NOUN_PATTERN = re.compile(
    r"^\s+(?:(?:\d+(?:[.,]\d+)?[a-z0-9]*|[aszm]\d+|m\d+|pro|max|plus|ultra|mini|fe|air|"
    r"s[ıi]rt|omuz|el|ekran|silikon|[şs]effaf|deri|ke[çc]e|koruma|ta[şs][ıi]ma|k[ıi]r[ıi]lmaz)\s+)*"
    r"(?:[çc]anta(?:s[ıi]|lar[ıi]?)?|k[ıi]l[ıi]f(?:[ıi]|lar[ıi]?)?|kordon(?:u|lar[ıi]?)?|"
    r"stant|stand[ıi]|boya(?:s[ıi])?|koruyucu(?:su)?|ask[ıi](?:s[ıi])?|"
    r"kutu(?:su)?|kablosu|adapt[öo]r[üu]?|[şs]arj\s+(?:adapt[öo]r[üu]?|kablosu|aleti)|cam[ıi]?|"
    r"b[öo]lmeli|uyumlu|i[çc]in)\b"
)
_CLAUSE_ACCESSORY_RE = re.compile(
    r"\b(?:k[ıi]l[ıi]f[ıi]?|kordon[u]?|stant|stand[ıi]|ekran\s+koruyucu|k[ıi]r[ıi]lmaz\s+cam|"
    r"ta[şs][ıi]ma\s+(?:k[ıi]l[ıi]f[ıi]|[çc]antas[ıi])|[şs]arj\s+(?:adapt[öo]r[üu]|kablosu|aleti)|"
    r"ayakkab[ıi]\s+boyas[ıi]|b[öo]lmeli)\b"
)
_SKINCARE_CONTEXT_RE = re.compile(
    r"\b(?:cilt|y[üu]z|g[üu]ne[şs]|el|nemlendirici|bak[ıi]m|gece|v[üu]cut|kremi)\b"
)
_KIDS_AGE_HINT_RE = re.compile(r"(?<!\w)\d{1,2}\s*-\s*\d{1,2}\s*ya[şs]\b")
_MULTI_COLOR_LIST_ITEM_RE = (
    r"(?:siyah|beyaz|lacivert|k[ıi]rm[ıi]z[ıi]|bordo|gri|f[üu]me|antrasit|ye[şs]il|haki|"
    r"sar[ıi]|kahverengi|taba|bej|krem|ekru|mavi)"
)
_SPOKEN_FOOTWEAR_SIZE_MAP: dict[str, str] = {
    "otuz altı": "36",
    "otuz alti": "36",
    "otuz yedi": "37",
    "otuz sekiz": "38",
    "otuz dokuz": "39",
    "kırk": "40",
    "kirk": "40",
    "kırk bir": "41",
    "kirk bir": "41",
    "kırk iki": "42",
    "kirk iki": "42",
    "kırk üç": "43",
    "kirk uc": "43",
    "kırk uc": "43",
    "kirk üç": "43",
    "kırk dört": "44",
    "kirk dort": "44",
    "kırk beş": "45",
    "kirk bes": "45",
    "kırk altı": "46",
    "kirk alti": "46",
}
_SPOKEN_FOOTWEAR_PATTERN = re.compile(
    r"(?<!\w)(otuz\s+(?:alt[ıi]|yedi|sekiz|dokuz)|"
    r"k[ıi]rk(?:\s+(?:bir|iki|[üu][çc]|d[öo]rt|be[şs]|alt[ıi]))?)\s*(?:numara|no)\b"
)
_GENDER_ALIAS_PATTERNS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    ("erkek", "Erkek", re.compile(r"(?<!\w)erkek(?:ler)?\b")),
    ("kadin", "Kadın", re.compile(r"(?<!\w)(?:kad[ıi]n(?:lar)?|bayan(?:lar)?)\b")),
    ("cocuk", "Çocuk", re.compile(r"(?<!\w)[çc]ocuk(?:lar)?\b")),
)
_GENDER_NEGATION_LOOKAHEAD_RE = re.compile(
    r"^\s*(?:(?:de|da)\s+)?(?:olmas[ıi]n|olmayan|hari[çc](?:tir|t[ıi]r)?|d[ıi][şs][ıi]nda|istemiyorum|istemem|istenmiyor|de[ğg]il)\b"
)


class CategoryAliasConfig(BaseModel):
    """Dictionary config for a canonical category independent of Trendyol IDs."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    canonical_key: str
    ontology_id: str
    display_name: str
    showcase: bool
    size_system: SizeSystemKey
    aliases: tuple[str, ...] = Field(min_length=1)


class NamedAliasConfig(BaseModel):
    """Canonical entity entry with Turkish aliases."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    canonical_key: str
    display_label: str
    aliases: tuple[str, ...] = Field(min_length=1)
    color_ambiguous: bool = False


class AliasDictionaryV1(BaseModel):
    """Validated versioned ontology alias dictionary loaded from YAML."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    version: str
    categories: tuple[CategoryAliasConfig, ...] = Field(min_length=1)
    brands: tuple[NamedAliasConfig, ...] = Field(min_length=1)
    colors: tuple[NamedAliasConfig, ...] = Field(min_length=1)
    clothing_sizes: tuple[NamedAliasConfig, ...] = Field(min_length=1)
    footwear_sizes: tuple[str, ...] = Field(min_length=1)
    attributes: tuple[NamedAliasConfig, ...] = Field(min_length=1)


@dataclass(frozen=True)
class EntityMention:
    """Single matched canonical entity span preserving character offsets for Boolean scope."""

    kind: EntityKind
    canonical_key: str
    display_label: str
    start: int
    end: int
    raw_span: str
    showcase_supported: bool = True


@dataclass(frozen=True)
class EntityExtractionResult:
    """Deterministic entity + category routing output prior to logic grouping."""

    category: CategoryAliasConfig | None
    mentions: tuple[EntityMention, ...]
    extra_consumed_spans: tuple[tuple[int, int], ...] = ()


@lru_cache(maxsize=1)
def load_alias_dictionary() -> AliasDictionaryV1:
    """Load and validate versioned YAML ontology aliases once at startup."""
    raw_yaml = (
        resources.files("heh_api.data.ontology")
        .joinpath("aliases.v1.yaml")
        .read_text(encoding="utf-8")
    )
    loaded = yaml.safe_load(raw_yaml)
    return AliasDictionaryV1.model_validate(loaded)


def _span_overlaps(start: int, end: int, occupied: list[tuple[int, int]]) -> bool:
    return any(not (end <= sp_start or start >= sp_end) for sp_start, sp_end in occupied)


def _find_alias_matches(text: str, alias: str) -> list[re.Match[str]]:
    pattern = re.compile(rf"(?<!\w){re.escape(alias)}(?!\w)")
    return list(pattern.finditer(text))


def _is_accessory_device_modifier(text: str, canonical_key: str, end: int) -> bool:
    """Block secondary/device category attribution when query seeks an accessory or compartment."""
    if _ACCESSORY_HEAD_NOUN_PATTERN.match(text[end:]):
        return True
    if canonical_key in {"cep_telefonu", "laptop", "akilli_saat", "bluetooth_kulaklik"}:
        trailing_clause = re.split(
            r"[,.;!?]|\b(?:veya|ya\s+da|yada|olmas[ıi]n|hari[çc]|d[ıi][şs][ıi]nda)\b",
            text[end:],
            maxsplit=1,
        )[0]
        if len(trailing_clause) <= 80 and _CLAUSE_ACCESSORY_RE.search(trailing_clause):
            return True
    return False


def _select_best_category(
    text: str,
    categories: tuple[CategoryAliasConfig, ...],
    *,
    occupied: list[tuple[int, int]],
    positive_hint_genders: set[str],
    all_hint_genders: set[str],
) -> tuple[CategoryAliasConfig | None, tuple[int, int] | None]:
    has_kids_age = bool(_KIDS_AGE_HINT_RE.search(text))
    best: tuple[bool, int, bool, int, CategoryAliasConfig, tuple[int, int]] | None = None
    for cat in categories:
        if cat.canonical_key == "erkek_mont" and (
            bool(positive_hint_genders & {"kadin", "cocuk"})
            or has_kids_age
            or ("erkek" in all_hint_genders and "erkek" not in positive_hint_genders)
        ):
            continue
        if cat.canonical_key == "kadin_mont" and (
            bool(positive_hint_genders & {"erkek", "cocuk"})
            or has_kids_age
            or ("kadin" in all_hint_genders and "kadin" not in positive_hint_genders)
        ):
            continue
        if cat.canonical_key == "cocuk_mont" and (
            bool(positive_hint_genders & {"erkek", "kadin"})
            or ("cocuk" in all_hint_genders and "cocuk" not in positive_hint_genders)
        ):
            continue
        for alias in cat.aliases:
            for match in _find_alias_matches(text, alias):
                if _span_overlaps(match.start(), match.end(), occupied):
                    continue
                if _is_accessory_device_modifier(text, cat.canonical_key, match.end()):
                    continue
                positive = not bool(_GENDER_NEGATION_LOOKAHEAD_RE.match(text[match.end() :]))
                score = (positive, len(alias), cat.showcase, -match.start())
                if best is None or score > best[:4]:
                    best = (*score, cat, (match.start(), match.end()))
    if best is None:
        return None, None
    if best[4].canonical_key == "mont":
        if positive_hint_genders == {"erkek"}:
            return next(cat for cat in categories if cat.canonical_key == "erkek_mont"), best[5]
        if positive_hint_genders == {"kadin"}:
            return next(cat for cat in categories if cat.canonical_key == "kadin_mont"), best[5]
        if positive_hint_genders == {"cocuk"} or (has_kids_age and not positive_hint_genders):
            return next(cat for cat in categories if cat.canonical_key == "cocuk_mont"), best[5]
    return best[4], best[5]


def _extract_clothing_sizes(
    text: str,
    dictionary: AliasDictionaryV1,
    occupied: list[tuple[int, int]],
    *,
    category: CategoryAliasConfig | None,
) -> list[EntityMention]:
    mentions: list[EntityMention] = []
    # Multi-letter sizes (`xs`, `xl`, `xxl`, `small`, `medium`, `large`) match directly;
    # single-letter aliases (`s`, `m`, `l`) require explicit size context or clothing category.
    for size_cfg in sorted(
        dictionary.clothing_sizes, key=lambda c: len(c.canonical_key), reverse=True
    ):
        for alias in size_cfg.aliases:
            is_single_letter_alias = len(alias) == 1
            explicit_pattern = re.compile(
                rf"(?<!\w)({re.escape(alias)})\s+beden\b|\bbeden\s+({re.escape(alias)})(?!\w)"
            )
            for match in explicit_pattern.finditer(text):
                if _span_overlaps(match.start(), match.end(), occupied):
                    continue
                occupied.append((match.start(), match.end()))
                mentions.append(
                    EntityMention(
                        kind="size",
                        canonical_key=size_cfg.canonical_key,
                        display_label=size_cfg.display_label,
                        start=match.start(),
                        end=match.end(),
                        raw_span=match.group(0),
                    )
                )

            if is_single_letter_alias and (category is None or category.size_system != "clothing"):
                continue

            if not is_single_letter_alias or (
                category is not None and category.size_system == "clothing"
            ):
                for match in _find_alias_matches(text, alias):
                    if _span_overlaps(match.start(), match.end(), occupied):
                        continue
                    mentions.append(
                        EntityMention(
                            kind="size",
                            canonical_key=size_cfg.canonical_key,
                            display_label=size_cfg.display_label,
                            start=match.start(),
                            end=match.end(),
                            raw_span=match.group(0),
                        )
                    )
                    occupied.append((match.start(), match.end()))
    return mentions


def _extract_kids_age_sizes(
    text: str,
    occupied: list[tuple[int, int]],
) -> list[EntityMention]:
    mentions: list[EntityMention] = []
    pattern = re.compile(r"(?<!\w)(\d{1,2})\s*-\s*(\d{1,2})\s*ya[şs]\b")
    for match in pattern.finditer(text):
        if _span_overlaps(match.start(), match.end(), occupied):
            continue
        occupied.append((match.start(), match.end()))
        canonical = f"{match.group(1)}-{match.group(2)} yas"
        mentions.append(
            EntityMention(
                kind="size",
                canonical_key=canonical,
                display_label=f"{match.group(1)}-{match.group(2)} Yaş",
                start=match.start(),
                end=match.end(),
                raw_span=match.group(0),
            )
        )
    return mentions


def _extract_footwear_sizes(
    text: str,
    dictionary: AliasDictionaryV1,
    occupied: list[tuple[int, int]],
    *,
    category: CategoryAliasConfig | None,
) -> list[EntityMention]:
    mentions: list[EntityMention] = []
    footwear_set = set(dictionary.footwear_sizes)

    explicit_pattern = re.compile(r"(?<!\w)(\d{2})(?:[.,]\d+)?\s*(?:numara|no)\b")
    for match in explicit_pattern.finditer(text):
        # Skip fractional sizes like '42.5 değil' so '42.5' is not conflated with integer EU 42
        if re.match(r"^\d{2}[.,]\d+", match.group(0)):
            continue
        size_token = match.group(1)
        if size_token not in footwear_set or _span_overlaps(match.start(), match.end(), occupied):
            continue
        occupied.append((match.start(), match.end()))
        mentions.append(
            EntityMention(
                kind="size",
                canonical_key=size_token,
                display_label=size_token,
                start=match.start(),
                end=match.end(),
                raw_span=match.group(0),
            )
        )

    for spoken_match in _SPOKEN_FOOTWEAR_PATTERN.finditer(text):
        spoken_key = " ".join(spoken_match.group(1).split())
        size_token = _SPOKEN_FOOTWEAR_SIZE_MAP.get(spoken_key)
        if (
            size_token is None
            or size_token not in footwear_set
            or _span_overlaps(spoken_match.start(), spoken_match.end(), occupied)
        ):
            continue
        occupied.append((spoken_match.start(), spoken_match.end()))
        mentions.append(
            EntityMention(
                kind="size",
                canonical_key=size_token,
                display_label=size_token,
                start=spoken_match.start(),
                end=spoken_match.end(),
                raw_span=spoken_match.group(0),
            )
        )

    if category is not None and category.size_system == "footwear":
        for size_token in dictionary.footwear_sizes:
            for match in _find_alias_matches(text, size_token):
                if _span_overlaps(match.start(), match.end(), occupied):
                    continue
                if match.start() > 0 and text[match.start() - 1] in {".", ","}:
                    continue
                if (
                    match.end() + 1 < len(text)
                    and text[match.end()] in {".", ","}
                    and text[match.end() + 1].isdigit()
                ):
                    continue
                occupied.append((match.start(), match.end()))
                mentions.append(
                    EntityMention(
                        kind="size",
                        canonical_key=size_token,
                        display_label=size_token,
                        start=match.start(),
                        end=match.end(),
                        raw_span=match.group(0),
                    )
                )
    return mentions


def extract_entities_and_category(
    norm: NormalizationResult,
    *,
    consumed_spans: tuple[tuple[int, int], ...] = (),
    dictionary: AliasDictionaryV1 | None = None,
) -> EntityExtractionResult:
    """Extract canonical category, brand, color, size, and attribute mentions safely."""
    text = norm.canonical_for_matching
    if not text:
        return EntityExtractionResult(category=None, mentions=())

    vocab = dictionary or load_alias_dictionary()
    # Keep protected model phrases eligible for brand/category recognition;
    # only exclude measurement spans so model numbers never become prices/sizes.
    occupied: list[tuple[int, int]] = []
    # Keep measurement spans (16 gb, 15.6 inç, 1 litre) occupied for entity sizing/color checks
    non_model_consumed = [
        sp
        for sp in consumed_spans
        if not any(m.start == sp[0] and m.end == sp[1] for m in norm.protected_spans)
    ]
    occupied.extend(non_model_consumed)
    # Brands can co-trigger on category cues like 'iphone' or 'macbook'
    brand_occupied = list(non_model_consumed)

    # Detect all gender cues in text order before category selection so women's/children's apparel
    # or gender OR/negation never locks onto Men's showcase category `erkek_mont` (`wg=2`).
    raw_gender_hits: list[EntityMention] = []
    for g_key, g_label, g_pat in _GENDER_ALIAS_PATTERNS:
        for g_match in g_pat.finditer(text):
            if _span_overlaps(g_match.start(), g_match.end(), occupied):
                continue
            raw_gender_hits.append(
                EntityMention(
                    kind="gender",
                    canonical_key=g_key,
                    display_label=g_label,
                    start=g_match.start(),
                    end=g_match.end(),
                    raw_span=g_match.group(0),
                )
            )
    raw_gender_hits.sort(key=lambda gm: gm.start)
    gender_mentions: list[EntityMention] = []
    gender_occupied = list(occupied)
    for gm in raw_gender_hits:
        if _span_overlaps(gm.start, gm.end, gender_occupied):
            continue
        gender_occupied.append((gm.start, gm.end))
        gender_mentions.append(gm)

    positive_hint_genders = {
        gm.canonical_key
        for gm in gender_mentions
        if not _GENDER_NEGATION_LOOKAHEAD_RE.match(text[gm.end :])
    }
    all_hint_genders = {gm.canonical_key for gm in gender_mentions}

    category, category_span = _select_best_category(
        text,
        vocab.categories,
        occupied=occupied,
        positive_hint_genders=positive_hint_genders,
        all_hint_genders=all_hint_genders,
    )
    mentions: list[EntityMention] = []
    extra_consumed: list[tuple[int, int]] = []
    # Only skip implied erkek on erkek_mont; keep kadin/cocuk even inside kadin_mont/cocuk_mont
    for gm in gender_mentions:
        if (
            category is not None
            and category.canonical_key == "erkek_mont"
            and gm.canonical_key == "erkek"
        ):
            extra_consumed.append((gm.start, gm.end))
            occupied.append((gm.start, gm.end))
            continue
        mentions.append(gm)
        occupied.append((gm.start, gm.end))

    if category is not None and category_span is not None:
        mentions.append(
            EntityMention(
                kind="category",
                canonical_key=category.canonical_key,
                display_label=category.display_name,
                start=category_span[0],
                end=category_span[1],
                raw_span=text[category_span[0] : category_span[1]],
                showcase_supported=category.showcase,
            )
        )
        for alias in sorted(category.aliases, key=len, reverse=True):
            for match in _find_alias_matches(text, alias):
                if not _span_overlaps(match.start(), match.end(), [category_span]):
                    if bool(_GENDER_NEGATION_LOOKAHEAD_RE.match(text[match.end() :])) != bool(
                        _GENDER_NEGATION_LOOKAHEAD_RE.match(text[category_span[1] :])
                    ):
                        mentions.append(
                            EntityMention(
                                kind="category",
                                canonical_key=category.canonical_key,
                                display_label=category.display_name,
                                start=match.start(),
                                end=match.end(),
                                raw_span=match.group(0),
                                showcase_supported=category.showcase,
                            )
                        )
                    else:
                        extra_consumed.append((match.start(), match.end()))
        for candidate in vocab.categories:
            if candidate.canonical_key == category.canonical_key or (
                candidate.canonical_key == "mont" and category.canonical_key.endswith("_mont")
            ):
                continue
            for alias in candidate.aliases:
                for match in _find_alias_matches(text, alias):
                    if (
                        not _span_overlaps(match.start(), match.end(), [category_span])
                        and not _is_accessory_device_modifier(
                            text, candidate.canonical_key, match.end()
                        )
                        and not any(
                            m.kind == "category" and m.canonical_key == candidate.canonical_key
                            for m in mentions
                        )
                    ):
                        mentions.append(
                            EntityMention(
                                kind="category",
                                canonical_key=candidate.canonical_key,
                                display_label=candidate.display_name,
                                start=match.start(),
                                end=match.end(),
                                raw_span=match.group(0),
                                showcase_supported=candidate.showcase,
                            )
                        )
        occupied.append(category_span)

    # First check unambiguous colors excluding ambiguous 'mavi' until brand vs color resolves
    is_skincare_query = (
        category is not None and category.canonical_key == "cilt_bakim_kremi"
    ) or bool(_SKINCARE_CONTEXT_RE.search(text))
    for color_cfg in vocab.colors:
        if color_cfg.canonical_key == "mavi":
            continue
        for alias in sorted(color_cfg.aliases, key=len, reverse=True):
            for match in _find_alias_matches(text, alias):
                if _span_overlaps(match.start(), match.end(), occupied):
                    continue
                if (
                    alias == "krem"
                    and is_skincare_query
                    and not re.match(r"^\s+renk(?:li)?\b|^\s+rengi", text[match.end() :])
                ):
                    continue
                occupied.append((match.start(), match.end()))
                mentions.append(
                    EntityMention(
                        kind="color",
                        canonical_key=color_cfg.canonical_key,
                        display_label=color_cfg.display_label,
                        start=match.start(),
                        end=match.end(),
                        raw_span=match.group(0),
                    )
                )

    # Match brands longest alias first
    brand_candidates: list[tuple[str, NamedAliasConfig]] = [
        (alias, brand_cfg) for brand_cfg in vocab.brands for alias in brand_cfg.aliases
    ]
    brand_candidates.sort(key=lambda pair: len(pair[0]), reverse=True)
    matched_non_ambiguous_brand = False

    for alias, brand_cfg in brand_candidates:
        for match in _find_alias_matches(text, alias):
            if _span_overlaps(match.start(), match.end(), brand_occupied):
                continue
            if brand_cfg.color_ambiguous and alias == "mavi":
                trailing = text[match.end() :]
                leading = text[: match.start()]
                is_explicit_color = bool(re.match(r"^\s+(?:renk(?:li)?|rengi(?:nde)?)\b", trailing))
                brand_or_bridge = bool(
                    re.match(r"^\s*(?:veya|ya\s+da|yada|/)\s+", trailing)
                    or re.search(r"\s+(?:veya|ya\s+da|yada|/)\s*$", leading)
                )
                color_or_bridge_after = bool(
                    re.match(
                        r"^\s*(?:veya|ya\s+da|/|de[ğg]il|ve|,)\s+(?:"
                        + "|".join(
                            re.escape(al)
                            for c in vocab.colors
                            if c.canonical_key != "mavi"
                            for al in c.aliases
                        )
                        + r")\b",
                        trailing,
                    )
                )
                color_or_bridge_before = bool(
                    re.search(
                        r"\b(?:"
                        + "|".join(
                            re.escape(al)
                            for c in vocab.colors
                            if c.canonical_key != "mavi"
                            for al in c.aliases
                        )
                        + r")\s+(?:veya|ya\s+da|/|de[ğg]il|ve|,)\s*$",
                        leading,
                    )
                )
                multi_color_seq = bool(
                    re.match(
                        rf"^\s*,?\s+{_MULTI_COLOR_LIST_ITEM_RE}(?:\s*,?\s+{_MULTI_COLOR_LIST_ITEM_RE})+",
                        trailing,
                    )
                )
                has_tek_renk = bool(re.search(r"\btek\s+renk\b", text))
                is_clothing = category is not None and category.size_system in {
                    "clothing",
                    "eu_kids_age",
                }
                # Only treat prior non-ambiguous brands as competition when NOT negated
                clause_before = re.split(
                    r"\b(?:olmas[ıi]n|olmayan|hari[çc]|d[ıi][şs][ıi]nda|istemiyorum)\b", leading
                )[-1]
                other_brand_cooccurs = (
                    matched_non_ambiguous_brand
                    and bool(
                        re.search(
                            "|".join(
                                rf"\b{re.escape(al)}\b"
                                for b in vocab.brands
                                if not b.color_ambiguous
                                for al in b.aliases
                            ),
                            clause_before,
                        )
                    )
                    and not brand_or_bridge
                    and not re.match(r"^\s+marka\b", trailing)
                )
                # Treat 'mavi' as color near color list, 'tek renk', color cue, or positive brand
                if (
                    is_explicit_color
                    or multi_color_seq
                    or (has_tek_renk and not re.match(r"^\s+marka\b", trailing))
                    or color_or_bridge_after
                    or color_or_bridge_before
                    or other_brand_cooccurs
                    or (not is_clothing and not re.match(r"^\s+marka\b", trailing))
                ):
                    continue
            if not brand_cfg.color_ambiguous:
                matched_non_ambiguous_brand = True
            brand_span = (match.start(), match.end())
            brand_occupied.append(brand_span)
            occupied.append(brand_span)
            mentions.append(
                EntityMention(
                    kind="brand",
                    canonical_key=brand_cfg.canonical_key,
                    display_label=brand_cfg.display_label,
                    start=match.start(),
                    end=match.end(),
                    raw_span=match.group(0),
                )
            )

    # Finally resolve 'mavi' color if not already consumed as brand Mavi
    mavi_color = next((c for c in vocab.colors if c.canonical_key == "mavi"), None)
    if mavi_color is not None:
        for match in _find_alias_matches(text, "mavi"):
            if _span_overlaps(match.start(), match.end(), occupied):
                continue
            occupied.append((match.start(), match.end()))
            mentions.append(
                EntityMention(
                    kind="color",
                    canonical_key="mavi",
                    display_label="Mavi",
                    start=match.start(),
                    end=match.end(),
                    raw_span=match.group(0),
                )
            )

    # Extract sizes with category & measurement disambiguation
    size_occupied = list(occupied)
    for sp in norm.protected_spans:
        size_occupied.append((sp.start, sp.end))
    mentions.extend(_extract_clothing_sizes(text, vocab, size_occupied, category=category))
    mentions.extend(_extract_kids_age_sizes(text, size_occupied))
    mentions.extend(_extract_footwear_sizes(text, vocab, size_occupied, category=category))

    # A category phrase can contain explicit attributes ('kablosuz kulaklık').
    attr_occupied = list(non_model_consumed) + [
        (m.start, m.end) for m in mentions if m.kind != "category"
    ]
    attr_candidates = [
        (alias, attr_cfg) for attr_cfg in vocab.attributes for alias in attr_cfg.aliases
    ]
    attr_candidates.sort(key=lambda pair: len(pair[0]), reverse=True)
    for alias, attr_cfg in attr_candidates:
        for match in _find_alias_matches(text, alias):
            if _span_overlaps(match.start(), match.end(), attr_occupied):
                continue
            attr_occupied.append((match.start(), match.end()))
            mentions.append(
                EntityMention(
                    kind="attribute",
                    canonical_key=attr_cfg.canonical_key,
                    display_label=attr_cfg.display_label,
                    start=match.start(),
                    end=match.end(),
                    raw_span=match.group(0),
                )
            )

    mentions.sort(key=lambda m: m.start)
    return EntityExtractionResult(
        category=category,
        mentions=tuple(mentions),
        extra_consumed_spans=tuple(extra_consumed),
    )
