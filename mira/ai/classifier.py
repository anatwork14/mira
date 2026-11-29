"""Bounded llama-server client; failures abstain without retries or raw logging."""
import json
import time
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.parse import urlsplit
from mira.contracts import SecurityAssessment, SecurityCategory, AssessmentLabel, RetrievalResult
from mira.ai.prompts import PROMPT_VERSION, OUTPUT_SCHEMA, messages


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("redirect refused")


class SecurityClassifier:
    def __init__(self, endpoint="http://127.0.0.1:8080", *, model_version="Qwen3.5-0.8B", timeout=5, transport=None, allowed_hosts=()):
        url = urlsplit(endpoint)
        permitted = {"127.0.0.1", "localhost", "::1"} | set(allowed_hosts)
        if url.scheme != "http" or url.hostname not in permitted or url.username or url.password or url.query or url.fragment or url.path not in {"", "/"}:
            raise ValueError("local llama-server origin required")
        if not 0 < timeout <= 60:
            raise ValueError("invalid timeout")
        self.endpoint, self.model_version, self.timeout = endpoint.rstrip("/"), model_version, timeout
        self.transport = transport or self._post

    def _post(self, payload):
        request = Request(self.endpoint + "/v1/chat/completions", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=self.timeout) as response:
            body = response.read(65537)
        if len(body) > 65536:
            raise ValueError("oversized response")
        return json.loads(body)

    def classify(self, observation, evidence, *, now=None):
        started = time.monotonic()
        def abstain(code):
            return SecurityAssessment(reason_code=code, model_version=self.model_version, prompt_version=PROMPT_VERSION,
                                      valid_schema=False, latency_ms=(time.monotonic()-started)*1000)
        try:
            result = evidence if isinstance(evidence, RetrievalResult) else RetrievalResult.model_validate(evidence)
            now = int(time.time()) if now is None else now
            hits = [h for h in result.hits if h.scope in {"*", observation.features.canonical_origin} and h.observed_at <= now < h.expires_at]
            cards = [{"id": h.id, "fact": h.text[:1200], "source": h.source} for h in hits[:20]]
            payload = {"model": self.model_version, "messages": messages(observation, cards), "temperature": 0,
                       "max_tokens": 256, "chat_template_kwargs": {"enable_thinking": False},
                       "response_format": {"type": "json_schema", "json_schema": {"name": "security", "strict": True, "schema": OUTPUT_SCHEMA}}}
            raw = self.transport(payload)
            content = raw["choices"][0]["message"]["content"]
            if not isinstance(content, str) or len(content)>8192:
                raise ValueError("invalid content")
            def unique(pairs):
                obj = {}
                for k,v in pairs:
                    if k in obj:
                        raise ValueError("duplicate JSON key")
                    obj[k]=v
                return obj
            obj = json.loads(content, object_pairs_hook=unique)
            if not isinstance(obj, dict) or set(obj) != set(OUTPUT_SCHEMA["required"]):
                raise ValueError("invalid fields")
            if obj["reason_code"] not in OUTPUT_SCHEMA["properties"]["reason_code"]["enum"] or not isinstance(obj["evidence_ids"], list) or len(obj["evidence_ids"])>20 or any(type(x) is not str for x in obj["evidence_ids"]):
                raise ValueError("invalid values")
            assessment = SecurityAssessment.model_validate(obj)
            if not set(assessment.evidence_ids) <= {h.id for h in hits}:
                return abstain("ABSTAIN_INVALID_EVIDENCE")
            if assessment.assessment != AssessmentLabel.UNKNOWN and not assessment.evidence_ids:
                return abstain("ABSTAIN_INSUFFICIENT_EVIDENCE")
            assessment.model_version, assessment.prompt_version = self.model_version, PROMPT_VERSION
            assessment.latency_ms = (time.monotonic()-started)*1000
            return assessment
        except Exception:
            return abstain("ABSTAIN_MODEL_FAILURE")
