"""Bounded, advisory runtime optimizations. No permission or trust promotion.

Cache keys bind exact query bytes, tenant scope, model revision and knowledge
revision. Neither raw queries nor retrieved content is retained in the cache.
"""
from collections import OrderedDict
from dataclasses import dataclass
import hashlib
import hmac
import json
import math
import secrets
import threading
import time


def _vector(raw):
    if not isinstance(raw, (list, tuple)) or not 1 <= len(raw) <= 8192:
        raise ValueError('invalid embedding dimension')
    if any(type(x) not in {int, float} or not math.isfinite(x) for x in raw):
        raise ValueError('non-finite embedding')
    result = tuple(float(x) for x in raw)
    if not any(result):
        raise ValueError('zero embedding')
    return result


class QueryEmbeddingCache:
    def __init__(self, embedder, *, max_entries=256, max_bytes=4*1024*1024, ttl_seconds=60):
        if any(type(v) is not int or v <= 0 for v in (max_entries, max_bytes, ttl_seconds)):
            raise ValueError('positive cache bounds required')
        self.embedder = embedder
        self.max_entries, self.max_bytes, self.ttl_seconds = max_entries, max_bytes, ttl_seconds
        self._entries = OrderedDict()
        self._bytes = 0
        self._key = secrets.token_bytes(32)
        self._lock = threading.RLock()
        self._last_now = None
        self.hits = self.misses = 0

    def encode(self, text, *, scope, revision, now):
        if (not isinstance(text, str) or not text or len(text.encode()) > 16384
                or not isinstance(scope, str) or scope in {'', '*'} or len(scope) > 256
                or type(revision) is not int or revision < 0
                or type(now) not in {int, float} or not math.isfinite(now)):
            raise ValueError('exact bounded query, scope, revision and time required')
        model = self.embedder.model_id
        if not isinstance(model, str) or not model:
            raise ValueError('pinned model identity required')
        token = json.dumps([model, scope, revision, 'query', text], ensure_ascii=False, separators=(',', ':')).encode()
        key = hmac.new(self._key, token, hashlib.sha256).digest()
        with self._lock:
            # A clock rollback cannot make stale entries valid again.
            if self._last_now is not None and now < self._last_now:
                self._entries.clear(); self._bytes = 0
            self._last_now = now
            for old in list(self._entries):
                if self._entries[old][0] <= now:
                    _, vector = self._entries.pop(old)
                    self._bytes -= 32+8*len(vector)
            if key in self._entries:
                self.hits += 1
                self._entries.move_to_end(key)
                return list(self._entries[key][1])
            self.misses += 1
            vector = _vector(self.embedder.encode(text, query=True))
            size = 32+8*len(vector)
            if size <= self.max_bytes:
                while self._entries and (len(self._entries) >= self.max_entries or self._bytes+size > self.max_bytes):
                    _, (_, removed) = self._entries.popitem(last=False)
                    self._bytes -= 32+8*len(removed)
                self._entries[key] = (now+self.ttl_seconds, vector)
                self._bytes += size
            return list(vector)

    def clear(self):
        with self._lock:
            self._entries.clear(); self._bytes = 0

    @property
    def size(self):
        with self._lock:
            return len(self._entries)

    def for_scope(self, *, scope, revision, clock=time.monotonic):
        """Adapter for AdaptiveRetriever/KnowledgeStore; revision may be a callable.

        Passages always bypass the query cache. Bind one wrapper per tenant;
        obtain the current knowledge revision while holding the store lock.
        """
        cache = self
        class BoundEncoder:
            @property
            def model_id(self):
                return cache.embedder.model_id
            def encode(self, text, *, query):
                if not query:
                    return list(_vector(cache.embedder.encode(text, query=False)))
                return cache.encode(text, scope=scope, revision=revision() if callable(revision) else revision, now=clock())
        return BoundEncoder()


def batch_embed(embedder, texts, *, query=False, batch_size=32, max_items=1024):
    """Bounded batches, exact deduplication, stable order. Never prefix twice.

    Uses encode_batch protocol or the existing LocalE5 SentenceTransformer backend.
    Backends exposing only scalar encode use an explicit bounded scalar fallback.
    """
    if type(batch_size) is not int or not 1 <= batch_size <= 128 or type(max_items) is not int or not 1 <= max_items <= 10000 or type(query) is not bool:
        raise ValueError('invalid batch bounds')
    items = []
    for text in texts:
        if len(items) >= max_items or not isinstance(text, str) or not text or len(text.encode()) > 16384:
            raise ValueError('embedding input budget exceeded')
        items.append(text)
    unique = list(dict.fromkeys(items))
    vectors = {}
    dimension = None
    for start in range(0, len(unique), batch_size):
        chunk = unique[start:start+batch_size]
        if callable(getattr(embedder, 'encode_batch', None)):
            raw = embedder.encode_batch(chunk, query=query)
        elif getattr(embedder, '_backend', '') == 'sentence_transformers':
            prefix = 'query: ' if query else 'passage: '
            raw = embedder.model.encode([prefix+t for t in chunk], normalize_embeddings=True,
                                       show_progress_bar=False, batch_size=batch_size).tolist()
        else:
            raw = [embedder.encode(t, query=query) for t in chunk]
        if len(raw) != len(chunk):
            raise ValueError('batch output count mismatch')
        for text, candidate in zip(chunk, raw):
            vector = _vector(candidate)
            if dimension is not None and len(vector) != dimension:
                raise ValueError('inconsistent embedding dimensions')
            dimension = len(vector)
            vectors[text] = vector
    return [list(vectors[t]) for t in items]


class ContextBudgetExceeded(ValueError):
    def __init__(self, required_tokens, available_tokens, mandatory_ids):
        super().__init__('mandatory security context exceeds model budget; hold or retrieve less')
        self.required_tokens, self.available_tokens = required_tokens, available_tokens
        self.mandatory_ids = tuple(mandatory_ids)


@dataclass(frozen=True)
class ContextBudgetResult:
    cards: tuple
    omitted_ids: tuple
    input_tokens: int
    reserved_output_tokens: int
    token_count_method: str
    advisory_only: bool = True


def fit_context_budget(cards, *, max_tokens, reserved_output_tokens=256, system_text='',
                       query_text='', mandatory_ids=(), token_counter=None):
    """Never truncate a card. Missing/oversized mandatory evidence is an explicit error.

    Inject the runtime tokenizer including chat overhead when available. Default
    UTF-8 byte count is a conservative estimate, not a live Qwen token measurement.
    System/query/wrapper bytes and output reservation are included in every fit.
    """
    if type(max_tokens) is not int or type(reserved_output_tokens) is not int or not 0 <= reserved_output_tokens < max_tokens:
        raise ValueError('invalid context/output budget')
    if not isinstance(system_text, str) or not isinstance(query_text, str) or len((system_text+query_text).encode()) > 65536:
        raise ValueError('bounded system/query context required')
    copied, ids = [], set()
    total_bytes = 0
    for card in cards:
        if len(copied) >= 256 or not isinstance(card, dict) or not isinstance(card.get('id'), str) or not card['id'] or card['id'] in ids:
            raise ValueError('bounded cards with unique IDs required')
        raw = json.dumps(card, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
        if len(raw.encode()) > 65536:
            raise ValueError('card budget exceeded')
        total_bytes += len(raw.encode())
        if total_bytes > 1024*1024:
            raise ValueError('aggregate context input budget exceeded')
        copied.append(json.loads(raw)); ids.add(card['id'])
    mandatory = set(mandatory_ids)
    for card in copied:
        if (card.get('mandatory') is True or card.get('security_mandatory') is True or card.get('conflicting') is True
                or card.get('decision') in {'DENY', 'WARN'}):
            mandatory.add(card['id'])
    if not mandatory <= ids:
        raise ValueError('mandatory evidence missing')
    counter = token_counter or (lambda text: len(text.encode()))
    def count(selected):
        text = json.dumps(dict(system=system_text, query=query_text, evidence=selected), ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
        value = counter(text)
        if type(value) is not int or value < 0:
            raise ValueError('token counter must return a nonnegative integer')
        return value
    selected = [c for c in copied if c['id'] in mandatory]
    available = max_tokens-reserved_output_tokens
    required = count(selected)
    if required > available:
        raise ContextBudgetExceeded(required, available, sorted(mandatory))
    omitted = []
    for card in copied:
        if card['id'] in mandatory:
            continue
        if count(selected+[card]) <= available:
            selected.append(card)
        else:
            omitted.append(card['id'])
    return ContextBudgetResult(tuple(selected), tuple(omitted), count(selected), reserved_output_tokens,
                               'runtime-tokenizer' if token_counter else 'conservative-utf8-bytes')


@dataclass(frozen=True)
class AdaptiveBenchmarkCase:
    case_id: str
    category: str
    language: str
    query: object
    query_class: str
    subject: str
    expected_status: str
    relevant_ids: tuple = ()


def benchmark_adaptive_retrieval(retriever, cases, *, now):
    """Evaluate supplied EN/VI cases; no raw query/evidence text in the report."""
    allowed = {'sufficiency_failure', 'open_ended', 'wrong_exact_seed', 'conflicting', 'aligned'}
    cases = tuple(cases)
    if not cases or len(cases) > 256 or len({c.case_id for c in cases}) != len(cases):
        raise ValueError('bounded unique benchmark cases required')
    rows = []
    for case in cases:
        if case.category not in allowed or case.language not in {'en', 'vi'}:
            raise ValueError('invalid benchmark taxonomy')
        output = retriever.retrieve(case.query, query_class=case.query_class, subject=case.subject, now=now)
        k = case.query.get('top_k', 5) if isinstance(case.query, dict) else case.query.top_k
        ids = [h.id for h in output.result.hits][:k]
        relevant = set(case.relevant_ids)
        matches = relevant & set(ids)
        rank = next((i+1 for i, eid in enumerate(ids) if eid in relevant), None)
        rows.append(dict(case_id=case.case_id, category=case.category, language=case.language,
            expected_status=case.expected_status, actual_status=output.sufficiency.status.value,
            passed=output.sufficiency.status.value == case.expected_status,
            evaluated_k=k,
            recall_at_k=len(matches)/len(relevant) if relevant else None,
            precision_at_k=len(matches)/len(ids) if relevant and ids else 0.0 if relevant else None,
            reciprocal_rank=1/rank if rank else 0.0 if relevant else None,
            requires_hold=output.sufficiency.requires_hold, path=output.telemetry.selected_path,
            bm25_invoked=output.telemetry.bm25_invoked, semantic_invoked=output.telemetry.semantic_invoked,
            latency_ms=output.telemetry.latency_ms))
    return dict(cases=rows, count=len(rows), passed=sum(r['passed'] for r in rows),
                sufficiency_failures=sum(r['actual_status'] != 'SUFFICIENT' for r in rows), advisory_only=True)
