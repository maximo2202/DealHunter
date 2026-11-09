import re
import unicodedata
from difflib import SequenceMatcher

def _strip_accents(s: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFKD', s) if not unicodedata.combining(c))
from typing import Optional
from .models import Product, FilterRule, MatchResult, Availability


class MatchingEngine:
    def __init__(self, fuzzy_threshold: float = 0.85):
        self.fuzzy_threshold = fuzzy_threshold

    def match(self, product: Product, rule: FilterRule) -> MatchResult:
        matched_layers = []
        score = 0.0

        if product.availability not in (Availability.IN_STOCK, Availability.LIMITED):
            return MatchResult(product=product, rule=rule, matched=False, match_score=0.0, matched_layers=[])

        if not self._layer1_required_words(product.title, rule.query):
            return MatchResult(product=product, rule=rule, matched=False, match_score=0.0, matched_layers=[])

        matched_layers.append("layer1_required_words")
        score += 0.4

        if rule.synonyms:
            if not self._layer2_synonyms(product.title, rule.synonyms):
                return MatchResult(product=product, rule=rule, matched=False, match_score=0.0, matched_layers=[])
            matched_layers.append("layer2_synonyms")
            score += 0.2
        else:
            score += 0.1

        if rule.exclude and self._layer3_exclude(product.title, rule.exclude):
            return MatchResult(product=product, rule=rule, matched=False, match_score=0.0, matched_layers=[])

        matched_layers.append("layer3_exclude_passed")
        score += 0.2

        if rule.max_price is not None and rule.max_price > 0 and product.price_cents > rule.max_price:
            return MatchResult(product=product, rule=rule, matched=False, match_score=0.0, matched_layers=[])

        matched_layers.append("layer4_price")
        score += 0.1

        if rule.min_discount_pct and product.discount_pct:
            if product.discount_pct < rule.min_discount_pct:
                return MatchResult(product=product, rule=rule, matched=False, match_score=0.0, matched_layers=[])
            matched_layers.append("layer5_discount")
            score += 0.1

        if rule.fuzzy and self._layer6_fuzzy(product.title, rule.query):
            matched_layers.append("layer6_fuzzy")
            score += 0.05

        return MatchResult(
            product=product,
            rule=rule,
            matched=True,
            match_score=min(score, 1.0),
            matched_layers=matched_layers
        )

    def _layer1_required_words(self, title: str, query: str) -> bool:
        title_lower = _strip_accents(title.lower())
        if ',' in query:
            phrases = [_strip_accents(p.strip().lower()) for p in query.split(',') if p.strip()]
            return all(p in title_lower for p in phrases)
        words = [_strip_accents(w.lower().strip()) for w in query.split() if w.strip()]
        return all(word in title_lower for word in words)

    def _layer2_synonyms(self, title: str, synonyms: list[str]) -> bool:
        title_lower = _strip_accents(title.lower())
        return any(_strip_accents(syn.lower()) in title_lower for syn in synonyms)

    def _layer3_exclude(self, title: str, exclude: list[str]) -> bool:
        title_lower = _strip_accents(title.lower())
        return any(_strip_accents(ex.lower()) in title_lower for ex in exclude)

    def _layer6_fuzzy(self, title: str, query: str) -> bool:
        words = [_strip_accents(w.lower().strip()) for w in query.split() if w.strip()]
        title_words = [_strip_accents(w.lower().strip()) for w in title.split() if w.strip()]
        for qword in words:
            best_ratio = max(SequenceMatcher(None, qword, tw).ratio() for tw in title_words)
            if best_ratio < self.fuzzy_threshold:
                return False
        return True


def parse_site_spec(spec: str) -> tuple[str, Optional[str]]:
    if ':' in spec:
        site_type, subdomain = spec.split(':', 1)
        return site_type.strip(), subdomain.strip()
    return spec.strip(), None


def extract_subdomain_from_url(url: str, site_type: str) -> Optional[str]:
    from urllib.parse import urlparse
    parsed = urlparse(url)
    hostname = parsed.netloc.lower()
    if site_type == 'tiendanube':
        if '.mitiendanube.com' in hostname:
            return hostname.replace('.mitiendanube.com', '')
        if '.mitiendanube.com.ar' in hostname:
            return hostname.replace('.mitiendanube.com.ar', '')
        if hostname.endswith('.com') or hostname.endswith('.com.ar'):
            return hostname
    elif site_type == 'shopify':
        if '.myshopify.com' in hostname:
            return hostname.replace('.myshopify.com', '')
    return None


matching_engine = MatchingEngine()