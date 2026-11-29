"""Bounded agent-security graph with no raw identifiers, payloads or objectives.

The caller supplies authenticated scope and reviewed relations. Associations never
convey authorization. IDs (including scope) are HMAC pseudonyms, not reversible text
or unkeyed secret hashes. Reopen with the same caller-managed storage_key; the key is
never persisted. Default ephemeral key is appropriate only for transient instances.
"""
import hashlib
import hmac
import secrets
import sqlite3
import threading
from mira.retrieval import normalize_key

EDGE_TYPES={
    'HAS_TASK':({'agent'},{'task'}),
    'PERFORMS':({'agent'},{'task'}),
    'USES_TOOL':({'agent','task'},{'tool'}),
    'ACCESSES_DATA':({'agent','task','tool'},{'data_class'}),
    'DELEGATED_TO':({'agent','task'},{'agent','task'}),
}


class AgentGraphRAG:
    def __init__(self,path=':memory:',*,storage_key=None,ttl_seconds=900,max_stored_edges=4096,max_stored_nodes=4096):
        if not 1<=ttl_seconds<=3600 or not 1<=max_stored_edges<=100000 or not 2<=max_stored_nodes<=100000:
            raise ValueError('invalid storage bounds')
        if storage_key is not None and (not isinstance(storage_key,bytes) or len(storage_key)<32):
            raise ValueError('caller-managed key must contain at least 32 bytes')
        self._key=storage_key or secrets.token_bytes(32)
        self.ttl=ttl_seconds; self.max_edges=max_stored_edges; self.max_nodes=max_stored_nodes
        self._lock=threading.RLock()
        self.db=sqlite3.connect(str(path),check_same_thread=False)
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript('''
CREATE TABLE IF NOT EXISTS agent_nodes(scope TEXT NOT NULL,id TEXT NOT NULL,kind TEXT NOT NULL,PRIMARY KEY(scope,id));
CREATE TABLE IF NOT EXISTS agent_edges(scope TEXT NOT NULL,src TEXT NOT NULL,dst TEXT NOT NULL,relation TEXT NOT NULL,observed_at INTEGER NOT NULL,expires_at INTEGER NOT NULL,PRIMARY KEY(scope,src,dst,relation));
CREATE INDEX IF NOT EXISTS agent_edge_scope ON agent_edges(scope,src,expires_at);
''')

    def _opaque(self,scope,value):
        return hmac.new(self._key,(scope+'\0'+value).encode(),hashlib.sha256).hexdigest()

    def _scope(self,scope):
        if not isinstance(scope,str) or not scope or scope=='*' or len(scope)>256:
            raise ValueError('concrete isolated scope required')
        return self._opaque('scope',scope)

    def _node(self,scope,value):
        key=normalize_key(value)
        kind=key.split(':',1)[0]
        if kind not in {'agent','task','tool','data_class'}:
            raise ValueError('agent graph entity type required')
        if kind=='data_class' and key.split(':',1)[1] not in {'PUBLIC','INTERNAL','CONFIDENTIAL','SECRET','UNKNOWN'}:
            raise ValueError('unknown data classification')
        return self._opaque(scope,key),kind

    def _prune(self,now):
        self.db.execute('DELETE FROM agent_edges WHERE expires_at<=?',(now,))
        self.db.execute('DELETE FROM agent_nodes WHERE NOT EXISTS (SELECT 1 FROM agent_edges e WHERE e.scope=agent_nodes.scope AND (e.src=agent_nodes.id OR e.dst=agent_nodes.id))')
        while self.db.execute('SELECT COUNT(*) FROM agent_edges').fetchone()[0]>self.max_edges or self.db.execute('SELECT COUNT(*) FROM agent_nodes').fetchone()[0]>self.max_nodes:
            self.db.execute('DELETE FROM agent_edges WHERE rowid=(SELECT rowid FROM agent_edges ORDER BY observed_at,rowid LIMIT 1)')
            self.db.execute('DELETE FROM agent_nodes WHERE NOT EXISTS (SELECT 1 FROM agent_edges e WHERE e.scope=agent_nodes.scope AND (e.src=agent_nodes.id OR e.dst=agent_nodes.id))')

    def add_relation(self,src,relation,dst,*,scope,observed_at,expires_at,now):
        if relation not in EDGE_TYPES or not 0<=observed_at<=now<expires_at:
            raise ValueError('valid active relation required')
        scoped=self._scope(scope)
        source,source_type=self._node(scoped,src); target,target_type=self._node(scoped,dst)
        allowed_src,allowed_dst=EDGE_TYPES[relation]
        if source_type not in allowed_src or target_type not in allowed_dst:
            raise ValueError('invalid relation endpoint types')
        expiry=min(expires_at,observed_at+self.ttl)
        if expiry<=now:
            raise ValueError('relation outside retention window')
        with self._lock,self.db:
            self.db.executemany('INSERT OR IGNORE INTO agent_nodes VALUES(?,?,?)',[(scoped,source,source_type),(scoped,target,target_type)])
            self.db.execute('INSERT OR REPLACE INTO agent_edges VALUES(?,?,?,?,?,?)',(scoped,source,target,relation,observed_at,expiry))
            self._prune(now)

    def retrieve(self,start,*,scope,now,hops=2,max_nodes=32,max_edges=64):
        if not 0<=hops<=2 or not 1<=max_nodes<=100 or not 1<=max_edges<=256:
            raise ValueError('invalid retrieval bounds')
        scoped=self._scope(scope); start_id,_=self._node(scoped,start)
        with self._lock,self.db:
            self._prune(now)
            if not self.db.execute('SELECT 1 FROM agent_nodes WHERE scope=? AND id=?',(scoped,start_id)).fetchone():
                return dict(nodes=[],edges=[],truncated=False,advisory_only=True)
            seen={start_id}; edges=[]; queue=[(start_id,0)]; truncated=False
            while queue:
                node,depth=queue.pop(0)
                if depth>=hops: continue
                rows=self.db.execute('SELECT src,dst,relation,observed_at,expires_at FROM agent_edges WHERE scope=? AND src=? AND observed_at<=? AND expires_at>? ORDER BY relation,dst LIMIT ?',
                                     (scoped,node,now,now,max_edges+1)).fetchall()
                for src,dst,relation,observed,expiry in rows:
                    if len(edges)>=max_edges:
                        truncated=True; break
                    if dst not in seen and len(seen)>=max_nodes:
                        truncated=True; continue
                    edges.append(dict(src=src,dst=dst,relation=relation,observed_at=observed,expires_at=expiry))
                    if dst not in seen:
                        seen.add(dst); queue.append((dst,depth+1))
            nodes=[dict(id=id,kind=self.db.execute('SELECT kind FROM agent_nodes WHERE scope=? AND id=?',(scoped,id)).fetchone()[0]) for id in sorted(seen)]
            return dict(nodes=nodes,edges=edges,truncated=truncated,advisory_only=True)

    def close(self):
        with self._lock: self.db.close()
