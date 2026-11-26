"""Generic CSV/JSON administrative listings; a listing never authorizes a flow."""
import csv
from dataclasses import asdict, dataclass
import hashlib
import io
import json
from mira.knowledge.feeds import FeedProvenance
from mira.knowledge.updater import KnowledgeRecord, encoded
from mira.retrieval import Evidence, normalize_key


@dataclass(frozen=True)
class SoftwareListing:
    software_id: str
    name: str
    publisher: str = 'UNKNOWN'
    version: str = 'UNKNOWN'
    domains: tuple = ()
    urls: tuple = ()
    artifact_sha256: str = ''
    hosting: str = 'dedicated'
    listed: bool = True
    eligible: bool = False
    approved: bool = False
    verification_claimed: bool = False
    verified: bool = False
    official_source: bool = False
    technical_assessment: str = 'UNKNOWN'
    department: str = ''
    os: str = ''


def boolean(value):
    if isinstance(value,bool):
        return value
    if value is None or value=='':
        return False
    if isinstance(value,(str,int)) and str(value).lower().strip() in {'true','1','yes'}:
        return True
    if isinstance(value,(str,int)) and str(value).lower().strip() in {'false','0','no'}:
        return False
    raise ValueError('ambiguous listing boolean')


def values(value):
    if value is None or value=='':
        return ()
    if isinstance(value,str):
        return tuple(x.strip() for x in value.split(';') if x.strip())
    if isinstance(value,list) and all(isinstance(x,str) for x in value):
        return tuple(value)
    raise ValueError('expected list or semicolon-delimited text')


class WhitelistImporter:
    """mapping maps canonical fields to source columns. IDs must be stable per source."""
    FIELDS=set(SoftwareListing.__dataclass_fields__)-{'listed','verified','verification_claimed','technical_assessment'}|{'verified'}

    def __init__(self, mapping=None):
        self.mapping=dict(mapping or {})
        if not set(self.mapping)<=self.FIELDS:
            raise ValueError('unknown mapping fields')

    def parse(self,payload,*,format,reviewed=False):
        if isinstance(payload,bytes):
            payload=payload.decode('utf-8-sig')
        if isinstance(payload,str) and len(payload)>8*1024*1024:
            raise ValueError('listing import budget exceeded')
        if format=='csv':
            reader=csv.DictReader(io.StringIO(payload))
            if not reader.fieldnames or len(set(reader.fieldnames))!=len(reader.fieldnames):
                raise ValueError('unique CSV columns required')
            rows=list(reader)
        elif format=='json':
            rows=json.loads(payload) if isinstance(payload,str) else payload
        else:
            raise ValueError('supported formats: csv, json')
        if not isinstance(rows,list) or len(rows)>5000:
            raise ValueError('listing rows required within budget')
        listings=[]
        for row in rows:
            if not isinstance(row,dict) or None in row:
                raise ValueError('malformed listing row')
            get=lambda field,default='':row.get(self.mapping.get(field,field),default)
            name=get('name')
            if not isinstance(name,str) or not name.strip():
                raise ValueError('software name required')
            identifier=get('software_id')
            if not isinstance(identifier,str) or not identifier:
                raise ValueError('stable software_id required (no name-only merging)')
            software_id=normalize_key(identifier if identifier.startswith('software:') else 'software:'+identifier)
            domains=tuple(sorted({normalize_key('domain:'+d).split(':',1)[1] for d in values(get('domains'))}))
            urls=tuple(sorted({normalize_key('url:'+u).split(':',1)[1] for u in values(get('urls'))}))
            artifact=get('artifact_sha256')
            if artifact:
                artifact=normalize_key('artifact:sha256:'+artifact).split(':',2)[2]
            hosting=get('hosting','dedicated') or 'dedicated'
            if hosting not in {'dedicated','shared','cdn','mirror'}:
                raise ValueError('unknown hosting kind')
            claimed=boolean(get('verified',False))
            listings.append(SoftwareListing(software_id,name.strip(),get('publisher') or 'UNKNOWN',get('version') or 'UNKNOWN',
                domains,urls,artifact,hosting,True,boolean(get('eligible',False)),boolean(get('approved',False)),
                claimed,bool(reviewed and claimed),boolean(get('official_source',False)),
                department=get('department'),os=get('os')))
        if len({r.software_id for r in listings})!=len(listings):
            raise ValueError('duplicate software IDs in import')
        return listings

    def records(self,listings,provenance):
        if not isinstance(provenance,FeedProvenance):
            raise ValueError('explicit provenance/license required')
        result=[]
        for item in listings:
            eid='whitelist:'+hashlib.sha256((provenance.source_reference+'\0'+provenance.scope+'\0'+item.software_id).encode()).hexdigest()[:32]
            keys=[item.software_id]
            edges=[]
            for domain in item.domains:
                key='domain:'+domain
                keys.append(key)
                relation='OFFICIAL_SOURCE_FOR' if item.verified and item.official_source and item.hosting=='dedicated' else 'DISTRIBUTES'
                edges.append((key,relation,item.software_id))
            for url in item.urls:
                key='url:'+url
                keys.append(key)
                relation='OFFICIAL_SOURCE_FOR' if item.verified and item.official_source and item.hosting!='mirror' else 'DISTRIBUTES'
                edges.append((key,relation,item.software_id))
            if item.artifact_sha256:
                key='artifact:sha256:'+item.artifact_sha256
                keys.append(key)
                edges.append((key,'VERSION_OF',item.software_id))
            if item.publisher!='UNKNOWN':
                edges.append((item.software_id,'PUBLISHED_BY','publisher:'+item.publisher))
            if item.version!='UNKNOWN':
                edges.append(('release:'+item.software_id.split(':',1)[1]+'@'+item.version,'VERSION_OF',item.software_id))
            if item.department:
                edges.append((item.software_id,'GOVERNED_BY','department:'+item.department))
            if item.os:
                edges.append((item.software_id,'APPLIES_TO','os:'+item.os))
            metadata=dict(listing=asdict(item),provenance=asdict(provenance))
            # Reviewed identity evidence is distinct from administrative approved/eligible flags.
            result.append(KnowledgeRecord(Evidence(eid,provenance.scope,encoded(dict(name=item.name,listed=True,eligible=item.eligible,approved=item.approved,verified=item.verified,technical_assessment='UNKNOWN')),'software-whitelist',provenance.retrieved_at,provenance.expires_at,item.verified),tuple(keys),(),tuple(edges),metadata))
        return result
