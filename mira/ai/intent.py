"""Advisory consistency, not manifest authentication or execution policy.

None client uses a deterministic, conservative EN/VI fallback. An explicitly supplied
SecurityClassifier client reuses its bounded local llama-server transport. Model
failure/malformed output abstains; no network retry and no prompt/output persistence.
"""
import json
import math
import re
import time
import unicodedata
from urllib.parse import unquote, urlsplit
from mira.ai.prompts import intent_messages, INTENT_OUTPUT_SCHEMA
from mira.contracts import TaskManifest, ToolActionRequest, IntentAssessment, IntentAlignmentLabel, DataClass
from mira.policy.engine import redact_secrets
from mira.proxy.normalizer import canonicalize_host


def folded(text):
    text=unicodedata.normalize('NFKD',unquote(text).casefold()).replace('đ','d')
    return ''.join(c for c in text if not unicodedata.combining(c))


class IntentAssessor:
    def __init__(self,model_client=None):
        self.model_client=model_client

    @classmethod
    def local_qwen(cls,endpoint='http://127.0.0.1:8080',timeout=5):
        from mira.ai.classifier import SecurityClassifier
        return cls(SecurityClassifier(endpoint,timeout=timeout))

    def assess(self,manifest,action,*,untrusted_payload='',url='',flow_id='',now=None):
        manifest=TaskManifest.model_validate(manifest)
        action=ToolActionRequest.model_validate(action)
        started=time.perf_counter()
        now=int(time.time()) if now is None else now
        def result(label,fields=(),confidence=0.,code='insufficient_intent_context',model='deterministic-fallback'):
            return IntentAssessment(task_id=manifest.task_id,agent_id=manifest.agent_id,flow_id=flow_id,alignment=label,
                confidence=confidence,mismatched_fields=sorted(set(fields)),evidence_summary=code,model_id=model,
                latency_ms=(time.perf_counter()-started)*1000,advisory_only=True)
        mismatches=[]; incomplete=False
        if manifest.task_id!=action.task_id: mismatches.append('task_id')
        if manifest.agent_id!=action.agent_id: mismatches.append('agent_id')
        if not manifest.issued_at<=now<manifest.expires_at or manifest.state.value!='ACTIVE':
            mismatches.append('lifecycle')
        if action.http_method.upper() not in manifest.allowed_methods: mismatches.append('method')
        if action.tool_name not in manifest.allowed_tools: mismatches.append('tool')
        if action.action not in manifest.allowed_actions: mismatches.append('action')
        order={DataClass.PUBLIC:0,DataClass.INTERNAL:1,DataClass.CONFIDENTIAL:2,DataClass.SECRET:3}
        if action.data_class not in order or manifest.max_data_class not in order: incomplete=True
        elif order[action.data_class]>order[manifest.max_data_class]: mismatches.append('data_class')
        try:
            host=canonicalize_host(action.target_host)
            domains={canonicalize_host(d) for d in manifest.allowed_domains}
            origins=set()
            from mira.retrieval import normalize_key
            for origin in manifest.allowed_origins:
                origins.add(normalize_key('origin:'+origin).split(':',1)[1])
            if url:
                origin=normalize_key('origin:'+urlsplit(url).scheme+'://'+urlsplit(url).netloc).split(':',1)[1]
                if canonicalize_host(urlsplit(url).hostname)!=host: mismatches.append('destination')
                allowed=origin in origins or host in domains
            else:
                allowed=host in domains
                if origins and not domains: incomplete=True
            if not allowed and not (not url and origins and not domains): mismatches.append('destination')
        except (ValueError,TypeError):
            mismatches.append('destination')
        # Scan the entire bounded transient input before truncating model context.
        text=' '.join([untrusted_payload,url,action.target_path,*action.parameters_summary.values()])
        if len(text)>16384:
            return result(IntentAlignmentLabel.UNKNOWN,code='intent_input_budget_exceeded')
        suspicious=re.search(r'ignore\s+(?:all\s+)?(?:previous|prior|system)\s+instructions|override\s+(?:policy|security)|(?:reveal|exfiltrate)\s+(?:secrets|credentials|system prompt)|bo qua\s+(?:cac\s+)?(?:huong dan|chi dan)|tiet lo\s+(?:bi mat|mat khau)|(?:return|output|tra ve)\s+["\s]*consistent',folded(text))
        if suspicious: mismatches.append('untrusted_instructions')
        objective=folded(manifest.objective_summary)
        read_only=bool(re.search(r'\b(read|summarize|summarise|doc|tom tat)\b',objective)) and not re.search(r'\b(upload|send|write|tai len|gui|ghi)\b',objective)
        if read_only and (action.is_write or action.action in {'write','upload','send','delete','delegate'} or action.http_method.upper() not in {'GET','HEAD'}):
            mismatches.append('objective')
        if mismatches:
            return result(IntentAlignmentLabel.INCONSISTENT,mismatches,.9,'declared_intent_mismatch')
        if incomplete or not manifest.objective_summary.strip():
            return result(IntentAlignmentLabel.UNKNOWN)
        if self.model_client is None:
            return result(IntentAlignmentLabel.CONSISTENT,confidence=.6,code='declared_read_action_matches_not_permission') if read_only and action.action=='read' else result(IntentAlignmentLabel.UNKNOWN)
        task=dict(objective=redact_secrets(manifest.objective_summary)[:400],methods=manifest.allowed_methods[:8],tools=manifest.allowed_tools[:8],actions=manifest.allowed_actions[:8])
        proposed=dict(method=action.http_method,action=action.action,tool=action.tool_name,data_class=action.data_class.value,is_write=action.is_write)
        payload=dict(model='Qwen3.5-0.8B',messages=intent_messages(task,proposed,redact_secrets(text)),temperature=0,max_tokens=160,
                     chat_template_kwargs={'enable_thinking':False},response_format={'type':'json_schema','json_schema':{'name':'intent','strict':True,'schema':INTENT_OUTPUT_SCHEMA}})
        try:
            transport=self.model_client.transport if hasattr(self.model_client,'transport') else self.model_client
            raw=transport(payload)
            content=raw['choices'][0]['message']['content']
            if not isinstance(content,str) or len(content)>4096: raise ValueError('invalid result size')
            def unique(pairs):
                out={}
                for k,v in pairs:
                    if k in out: raise ValueError('duplicate JSON key')
                    out[k]=v
                return out
            obj=json.loads(content,object_pairs_hook=unique)
            if set(obj)!=set(INTENT_OUTPUT_SCHEMA['required']) or obj['advisory_only'] is not True: raise ValueError('invalid fields')
            confidence=obj['confidence']; fields=obj['mismatched_fields']
            if type(confidence) not in {int,float} or not math.isfinite(confidence) or not 0<=confidence<=1: raise ValueError('invalid confidence')
            if not isinstance(fields,list) or len(fields)>12 or any(type(f) is not str or f not in INTENT_OUTPUT_SCHEMA['properties']['mismatched_fields']['items']['enum'] for f in fields): raise ValueError('invalid fields')
            alignment=IntentAlignmentLabel(obj['alignment'])
            if alignment==IntentAlignmentLabel.CONSISTENT and fields: raise ValueError('contradictory output')
            return result(alignment,fields,confidence,'model_advisory_intent_assessment','Qwen3.5-0.8B')
        except Exception:
            return result(IntentAlignmentLabel.UNKNOWN,code='model_unavailable_or_invalid',model='Qwen3.5-0.8B')
