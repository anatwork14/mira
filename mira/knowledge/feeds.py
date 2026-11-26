"""Structured public-data adapters and offline incremental cache; no fetching or LLM.

Licenses are supplied by the source owner/caller and retained, never inferred from
format. Source assertions are not software identity or authorization. Unreviewed
parsing is permitted, but publication requires an explicit trusted review flag.
"""
import csv
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
import io
import json
import math
from urllib.parse import urlsplit
from mira.retrieval import Evidence, normalize_key
from mira.knowledge.updater import KnowledgeRecord, IncrementalUpdater, encoded, checksum


@dataclass(frozen=True)
class FeedProvenance:
    source_reference: str
    license: str
    retrieved_at: int
    expires_at: int
    synthetic: bool = False
    etag: str = ''
    scope: str = '*'

    def __post_init__(self):
        url=urlsplit(self.source_reference)
        if not self.license or not self.scope or type(self.retrieved_at) is not int or type(self.expires_at) is not int or not 0<=self.retrieved_at<self.expires_at:
            raise ValueError('license, scope and valid provenance timestamps required')
        if not (url.scheme=='https' and url.hostname and url.username is None and url.password is None) and not (self.synthetic and url.scheme=='fixture'):
            raise ValueError('public HTTPS provenance or labeled fixture required')


@dataclass(frozen=True)
class FeedRecord:
    id: str
    source: str
    modified: int
    provenance: FeedProvenance
    data: dict
    withdrawn: bool = False
    reviewed: bool = False

    @property
    def digest(self):
        return checksum(dict(id=self.id,source=self.source,modified=self.modified,data=self.data,withdrawn=self.withdrawn))

    @property
    def evidence_id(self):
        return f'feed:{self.source}:{self.provenance.scope}:{self.id}'

    def knowledge_record(self):
        keys=[]
        edges=[]
        for cve in self.data.get('cve_ids',[]):
            key=normalize_key('cve:'+cve)
            keys.append(key)
            edges.append((key,'SUPPORTED_BY','evidence:'+self.evidence_id))
        for affected in self.data.get('affected',[]):
            package=affected.get('package',{})
            if package.get('ecosystem') and package.get('name'):
                key=normalize_key(f"package:{package['ecosystem']}:{package['name']}")
                keys.append(key)
                for cve in self.data.get('cve_ids',[]):
                    # Candidate applicability, not an assertion about every release.
                    edges.append((key,'RELATED_TO','cve:'+cve))
        fact=encoded(dict(source=self.source,id=self.id,cve_ids=self.data.get('cve_ids',[]),summary=self.data.get('summary','')[:600]))
        return KnowledgeRecord(Evidence(self.evidence_id,self.provenance.scope,fact,self.source,self.provenance.retrieved_at,self.provenance.expires_at,self.reviewed),tuple(keys),(),tuple(edges),dict(feed=asdict(self),provenance=asdict(self.provenance),source_digest=self.digest))


def timestamp(value):
    if not isinstance(value,str) or not value:
        raise ValueError('upstream timestamp required')
    date=datetime.fromisoformat(value.replace('Z','+00:00'))
    if date.tzinfo is None:
        date=date.replace(tzinfo=timezone.utc)
    return int(date.timestamp())


def cve_id(value):
    return normalize_key('cve:'+value).split(':',1)[1]


def score(value, maximum):
    if isinstance(value,bool):
        raise ValueError('invalid score')
    number=float(value)
    if not math.isfinite(number) or not 0<=number<=maximum:
        raise ValueError('out of range score')
    return number


def decode(payload):
    if isinstance(payload,(str,bytes)):
        if len(payload)>32*1024*1024:
            raise ValueError('feed budget exceeded')
        return json.loads(payload)
    return payload


class OSVAdapter:
    source='osv'
    def parse(self,payload,provenance):
        data=decode(payload)
        rows=data if isinstance(data,list) else data.get('vulns',[data])
        result=[]
        for row in rows:
            identifier=row['id']
            if not isinstance(identifier,str) or not identifier or len(identifier)>256:
                raise ValueError('invalid OSV ID')
            cves=sorted({cve_id(a) for a in [identifier,*row.get('aliases',[])] if a.upper().startswith('CVE-')})
            affected=row.get('affected',[])
            if not isinstance(affected,list):
                raise ValueError('invalid affected entries')
            for item in affected:
                if not isinstance(item.get('package'),dict) or not item['package'].get('name') or not item['package'].get('ecosystem'):
                    raise ValueError('OSV package identity required')
                if not isinstance(item.get('ranges',[]),list) or not isinstance(item.get('versions',[]),list) or any(not isinstance(v,str) for v in item.get('versions',[])):
                    raise ValueError('invalid OSV range/versions')
                for interval in item.get('ranges',[]):
                    if not isinstance(interval,dict) or not isinstance(interval.get('type'),str) or not isinstance(interval.get('events'),list) or any(not isinstance(e,dict) or len(e)!=1 or any(not isinstance(v,str) for v in e.values()) for e in interval['events']):
                        raise ValueError('invalid OSV range events')
            result.append(FeedRecord(identifier,self.source,timestamp(row['modified']),provenance,
                dict(cve_ids=cves,summary=row.get('summary',''),affected=affected,severity=row.get('severity',[])),bool(row.get('withdrawn'))))
        return result


class KEVAdapter:
    source='kev'
    def parse(self,payload,provenance):
        data=decode(payload)
        rows=data['vulnerabilities']
        if data['count']!=len(rows) or not data['catalogVersion']:
            raise ValueError('incomplete KEV catalog')
        modified=timestamp(data['dateReleased'])
        return [FeedRecord(cve_id(r['cveID']),self.source,modified,provenance,
                  dict(cve_ids=[cve_id(r['cveID'])],in_kev=True,summary=r['shortDescription'],vendor=r['vendorProject'],product=r['product'],date_added=r['dateAdded'],required_action=r['requiredAction'])) for r in rows]


class NVDAdapter:
    source='nvd'
    def parse(self,payload,provenance):
        data=decode(payload)
        rows=data.get('vulnerabilities',[dict(cve=data)])
        result=[]
        for wrapper in rows:
            row=wrapper['cve']
            cve=cve_id(row['id'])
            scores=[]
            for group in row.get('metrics',{}).values():
                if isinstance(group,list):
                    scores.extend(score(metric['cvssData']['baseScore'],10) for metric in group if 'baseScore' in metric.get('cvssData',{}))
            summary=next((d['value'] for d in row.get('descriptions',[]) if d.get('lang')=='en'),'')
            result.append(FeedRecord(cve,self.source,timestamp(row['lastModified']),provenance,
                dict(cve_ids=[cve],cvss_score=max(scores) if scores else None,nvd_configurations=row.get('configurations',[]),summary=summary),row.get('vulnStatus')=='Rejected'))
        return result


class CVEAdapter:
    source='cve'
    def parse(self,payload,provenance):
        data=decode(payload)
        meta=data['cveMetadata']
        cve=cve_id(meta['cveId'])
        cna=data.get('containers',{}).get('cna',{})
        scores=[]
        for metric in cna.get('metrics',[]):
            for key,value in metric.items():
                if key.startswith('cvssV') and isinstance(value,dict) and 'baseScore' in value:
                    scores.append(score(value['baseScore'],10))
        return [FeedRecord(cve,self.source,timestamp(meta.get('dateUpdated') or meta['datePublished']),provenance,
            dict(cve_ids=[cve],cvss_score=max(scores) if scores else None,cve_affected=cna.get('affected',[]),summary=cna.get('title','')),meta['state']=='REJECTED')]


class EPSSAdapter:
    source='epss'
    def parse(self,payload,provenance):
        if isinstance(payload,bytes):
            payload=payload.decode('utf-8-sig')
        if isinstance(payload,str) and not payload.lstrip().startswith(('{','[')):
            lines=[line for line in payload.splitlines() if line and not line.startswith('#')]
            rows=list(csv.DictReader(io.StringIO('\n'.join(lines))))
        else:
            data=decode(payload)
            rows=data if isinstance(data,list) else data['data']
        result=[]
        for row in rows:
            cve=cve_id(row['cve'])
            # API supplies date per row; CSV callers must retain a dated source reference
            # and explicit retrieval timestamp when the upstream CSV has no date column.
            modified=timestamp(row['date']) if row.get('date') else provenance.retrieved_at
            result.append(FeedRecord(cve,self.source,modified,provenance,
                dict(cve_ids=[cve],epss_score=score(row['epss'],1),epss_percentile=score(row['percentile'],1))))
        return result


class FeedCache:
    """Offline latest-record cache read directly from active versioned metadata.

    Same digest is a no-op: an unchanged payload does not silently refresh expiry.
    Omission is not revocation (pages/deltas can be partial); explicit withdrawal is.
    """
    def __init__(self,store):
        self.store=store
        self.updater=IncrementalUpdater(store)

    def records(self,source=None,*,scope,now,include_expired=False):
        with self.store._lock:
            rows=self.store.db.execute("SELECT m.payload,e.verified,e.observed_at,e.expires_at,e.scope FROM knowledge_metadata m JOIN evidence e ON e.id=m.evidence_id ORDER BY e.id").fetchall()
            result=[]
            for row in rows:
                meta=json.loads(row[0]).get('metadata',{}).get('feed')
                if not meta or source is not None and meta['source']!=source or not row['verified'] or row['scope'] not in {scope,'*'} or row['observed_at']>now or not include_expired and row['expires_at']<=now:
                    continue
                meta['provenance']=FeedProvenance(**meta['provenance'])
                result.append(FeedRecord(**meta))
            return result

    def ingest(self,adapter,payload,provenance,*,operation_id,reviewed=False,cursor=None,expected_cursor=None):
        if not reviewed:
            raise ValueError('trusted source review required before publication')
        parsed=[replace(record,reviewed=True) for record in adapter.parse(payload,provenance)]
        if len(parsed)>5000 or len({r.id for r in parsed})!=len(parsed):
            raise ValueError('duplicate/oversized feed batch')
        updates=[]
        withdrawn=[]
        with self.store._lock:
            for record in parsed:
                row=self.store.db.execute("SELECT payload FROM knowledge_metadata WHERE evidence_id=?",(record.evidence_id,)).fetchone()
                previous=json.loads(row[0]).get('metadata',{}).get('feed') if row else None
                if previous:
                    old=FeedRecord(**{**previous,'provenance':FeedProvenance(**previous['provenance'])})
                    if record.modified<old.modified:
                        raise ValueError('out-of-order feed revision')
                    if any(getattr(record.provenance,field)!=getattr(old.provenance,field) for field in ['scope','source_reference','license','synthetic']):
                        raise ValueError('source provenance changed; explicit new source record required')
                    if record.digest==old.digest:
                        updates.append(old.knowledge_record())
                        continue
                    if record.modified==old.modified:
                        raise ValueError('conflicting content at same upstream revision')
                if record.withdrawn:
                    withdrawn.append(record.evidence_id)
                else:
                    updates.append(record.knowledge_record())
            return self.updater.apply(operation_id,updates,revocations=withdrawn,
                                      cursor=(adapter.source,cursor) if cursor is not None else None,expected_cursor=expected_cursor)
