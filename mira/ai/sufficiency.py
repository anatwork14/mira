"""Deterministic claim sufficiency. Enough evidence is not permission or safety.

Claims must come from reviewed structured metadata, never a model or retrieved prose.
Subjects are exact typed IDs; scope alone does not establish applicability.
"""
from types import MappingProxyType
from typing import Any
from pydantic import BaseModel, ConfigDict, Field
from mira.contracts import SufficiencyResult, SufficiencyStatus
from mira.retrieval import normalize_key

REQUIRED_FIELDS = MappingProxyType({
    'domain_reputation': ('reputation',),
    'phishing': ('phishing_assessment',),
    'software_identity': ('software_id','publisher','identity_verified'),
    'software_download': ('software_id','version','artifact_sha256','artifact_integrity','official_source'),
    'software_vulnerability': ('software_id','version','applicability'),
    'sensitive_transfer': ('data_class','destination','authorization'),
    'prompt_injection': ('injection_assessment',),
    'mitigation_lookup': ('threat_id','mitigation'),
})


class EvidenceClaim(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    evidence_id: str
    subject: str
    field: str
    value: Any
    scope: str
    observed_at: int
    expires_at: int
    verified: bool = False
    reliability: float = Field(default=0.0,ge=0,le=1,allow_inf_nan=False)


class SufficiencyEngine:
    def __init__(self,minimum_reliability=.8):
        if not 0<minimum_reliability<=1:
            raise ValueError('invalid reliability threshold')
        self.minimum_reliability=minimum_reliability

    def evaluate(self,query_class,claims,*,subject,scope,now):
        if query_class not in REQUIRED_FIELDS:
            raise ValueError('unsupported query class')
        if not scope or scope=='*':
            raise ValueError('concrete scope required')
        subject=normalize_key(subject)
        required=REQUIRED_FIELDS[query_class]
        valid={field:{} for field in required}
        for raw in claims:
            claim=raw if isinstance(raw,EvidenceClaim) else EvidenceClaim.model_validate(raw)
            if not claim.evidence_id or claim.subject!=subject or claim.field not in valid or claim.scope not in {scope,'*'} or not claim.verified or not claim.observed_at<=now<claim.expires_at or claim.reliability<self.minimum_reliability:
                continue
            value=claim.value
            if type(value) not in {str,bool,int,float} or isinstance(value,str) and (not value.strip() or value.upper() in {'UNKNOWN','NO_MATCH','NOT_FOUND','INSUFFICIENT_EVIDENCE','UNKNOWN_VERSION','UNKNOWN_APPLICABILITY','NONE','LATEST','ANY','*'}):
                continue
            import math
            if type(value) is float and not math.isfinite(value):
                continue
            enums={
                'reputation':{'BENIGN','SUSPICIOUS','MALICIOUS'},
                'phishing_assessment':{'BENIGN','SUSPICIOUS','PHISHING'},
                'injection_assessment':{'BENIGN','SUSPICIOUS','PROMPT_INJECTION'},
                'applicability':{'CONFIRMED_AFFECTED','CONFIRMED_NOT_AFFECTED'},
                'artifact_integrity':{'VERIFIED','MISMATCH','UNVERIFIED'},
            }
            if claim.field in enums and value not in enums[claim.field]:
                continue
            if claim.field in {'identity_verified','official_source','authorization'} and type(value) is not bool:
                continue
            if claim.field=='artifact_sha256':
                import re
                if not isinstance(value,str) or not re.fullmatch(r'[0-9a-fA-F]{64}',value):
                    continue
            if claim.field not in {'identity_verified','official_source','authorization'} and not isinstance(value,str):
                continue
            if claim.field in {'software_id','threat_id'}:
                try:
                    if not normalize_key(value).startswith('software:' if claim.field=='software_id' else 'threat:'):
                        continue
                except ValueError:
                    continue
            token=(type(value).__name__,str(value))
            valid[claim.field].setdefault(token,set()).add(claim.evidence_id)
        conflict=sorted({eid for values in valid.values() if len(values)>1 for ids in values.values() for eid in ids})
        missing=[field for field,values in valid.items() if not values]
        # A false verification claim cannot establish software identity.
        if query_class=='software_identity' and valid['identity_verified'] and set(valid['identity_verified'])!={('bool','True')}:
            missing.append('identity_verified')
        if conflict:
            status=SufficiencyStatus.CONFLICTING
        elif not missing:
            status=SufficiencyStatus.SUFFICIENT
        elif any(valid.values()):
            status=SufficiencyStatus.PARTIAL
        else:
            status=SufficiencyStatus.UNKNOWN
        complete=status==SufficiencyStatus.SUFFICIENT
        return SufficiencyResult(query_class=query_class,status=status,missing_fields=sorted(set(missing)),
            conflicting_evidence_ids=conflict,requires_more_retrieval=not complete,requires_hold=not complete,
            reason='structured_evidence_complete_not_authorization' if complete else 'conflicting_evidence' if conflict else 'insufficient_verified_applicable_evidence')
