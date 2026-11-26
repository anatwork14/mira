"""Exact/graph first; lexical and real optional E5 only when still insufficient.

Structured claims live in KnowledgeRecord.metadata['sufficiency_claims'], each a
{subject, field, value} object. Verification/times/scope/source reliability are bound
from the active stored record, never accepted from retrieved text or claim objects.
"""
from dataclasses import dataclass
import json
import time
from pydantic import ValidationError
from mira.contracts import AdaptiveRetrievalTelemetry, RetrievalQuery, RetrievalResult, SufficiencyResult, SufficiencyStatus
from mira.ai.sufficiency import EvidenceClaim, SufficiencyEngine


@dataclass(frozen=True)
class AdaptiveRetrievalOutput:
    result: RetrievalResult
    sufficiency: SufficiencyResult
    telemetry: AdaptiveRetrievalTelemetry


class AdaptiveRetriever:
    def __init__(self,store,sufficiency_engine=None):
        self.store=store
        self.engine=sufficiency_engine or SufficiencyEngine()

    def _claims(self,ids):
        db=self.store.db
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='knowledge_metadata'").fetchone():
            return []
        claims=[]
        for eid in sorted(ids):
            row=db.execute('SELECT e.*,m.payload FROM evidence e JOIN knowledge_metadata m ON m.evidence_id=e.id WHERE e.id=?',(eid,)).fetchone()
            if not row:
                continue
            try:
                metadata=json.loads(row['payload']).get('metadata',{})
            except (ValueError,AttributeError):
                continue
            if not isinstance(metadata,dict) or not isinstance(metadata.get('sufficiency_claims',[]),list):
                continue
            reliability=metadata.get('reliability',0.0)
            for item in metadata.get('sufficiency_claims',[]):
                # Do not let metadata override the envelope's evidence identity or validity.
                if not isinstance(item,dict) or set(item)!={'subject','field','value'}:
                    continue
                try:
                    claims.append(EvidenceClaim(evidence_id=eid,scope=row['scope'],observed_at=row['observed_at'],expires_at=row['expires_at'],
                        verified=bool(row['verified']),reliability=reliability,**item))
                except ValidationError:
                    continue
        return claims

    def retrieve(self,query,*,query_class,subject,now=None):
        query=query if isinstance(query,RetrievalQuery) else RetrievalQuery.model_validate(query)
        now=int(time.time()) if now is None else now
        started=time.perf_counter()
        hits={}; direct={}; ids=set(); stages=[]; versions=set(); semantic_status='not_requested'; truncated=False
        telemetry=AdaptiveRetrievalTelemetry(selected_path='exact')
        with self.store._lock:
            for mode in ['exact','graph','lexical','semantic']:
                if mode=='semantic' and (not self.store.embedder or not query.query.strip()):
                    break
                if mode=='lexical' and not query.query.strip():
                    continue
                result=self.store.search(query.query,keys=query.keys,scope=query.scope,mode=mode,top_k=query.top_k,now=now,
                    hops=query.hops,max_nodes=query.max_nodes,min_cosine=query.min_cosine)
                stages.append('bm25' if mode=='lexical' else mode)
                if result['version'] is not None:
                    versions.add(result['version'])
                if mode=='exact': telemetry.exact_count=len(result['direct_matches'])
                if mode=='graph': telemetry.graph_count=sum('graph' in h['channels'] for h in result['hits'])
                if mode=='lexical': telemetry.bm25_invoked=True
                if mode=='semantic': telemetry.semantic_invoked=True
                if mode=='semantic': semantic_status=result['semantic_status']
                truncated |= result['graph_truncated']
                for match in result['direct_matches']:
                    direct[match['id']]=match
                    ids.add(match['id'])
                for hit in result['hits']:
                    ids.add(hit['id'])
                    if hit['id'] not in hits:
                        hits[hit['id']]=hit
                    else:
                        previous=hits[hit['id']]
                        previous['channels']=sorted(set(previous['channels'])|set(hit['channels']))
                        if not previous['graph_path']: previous['graph_path']=hit['graph_path']
                sufficiency=self.engine.evaluate(query_class,self._claims(ids),subject=subject,scope=query.scope,now=now)
                if truncated and sufficiency.status==SufficiencyStatus.SUFFICIENT:
                    sufficiency=SufficiencyResult(query_class=query_class,status=SufficiencyStatus.PARTIAL,requires_hold=True,requires_more_retrieval=True,reason='graph_budget_truncated')
                if mode!='exact' and sufficiency.status==SufficiencyStatus.SUFFICIENT:
                    break
            versions.add(self.store.db.execute("SELECT version FROM revision WHERE id=1").fetchone()[0])
            if len(versions)>1:
                sufficiency=SufficiencyResult(query_class=query_class,status=SufficiencyStatus.UNKNOWN,requires_hold=True,requires_more_retrieval=True,reason='knowledge_changed_during_retrieval')
            telemetry.selected_path='+'.join(stages)
            telemetry.sufficiency_status=sufficiency.status
            telemetry.knowledge_version=max(versions,default=0)
            telemetry.latency_ms=(time.perf_counter()-started)*1000
            # Include all accumulated supporting hits; each stage is independently bounded by K.
            return AdaptiveRetrievalOutput(RetrievalResult(hits=list(hits.values()),direct_matches=list(direct.values()),
                semantic_status=semantic_status,graph_truncated=truncated,version=telemetry.knowledge_version,latency_ms=telemetry.latency_ms),sufficiency,telemetry)
