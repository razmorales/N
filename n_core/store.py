"""Estado privado local, sin conexiones compartidas entre trabajadores."""
import json,os,sqlite3,uuid
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime
from n_core.router import redact
from n_core.learning import patterns,LESSONS

class Store:
    def __init__(self,root):
        self.root=Path(root);self.data=self.root/'data'
        if self.data.is_symlink():raise ValueError('La carpeta privada de N no es válida.')
        self.data.mkdir(mode=0o700,exist_ok=True);self.data.chmod(0o700)
        self.db=self.data/'n.sqlite3'
        if self.db.is_symlink():raise ValueError('El archivo de estado no es válido.')
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,title TEXT,payload TEXT,updated TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS lessons(job_id TEXT PRIMARY KEY,workspace TEXT,facts TEXT,updated TEXT)')
        self.db.chmod(0o600)
    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.db,timeout=10)
        try:
            with db:yield db
        finally:db.close()
    def save(self,job):
        raw=redact(json.dumps(job,ensure_ascii=False))
        with self.connect() as db:
            db.execute('INSERT OR REPLACE INTO jobs VALUES(?,?,?,?)',(job['id'],redact(job['goal'])[:150],raw,datetime.now().isoformat()))
    def load(self,job_id):
        with self.connect() as db:row=db.execute('SELECT payload FROM jobs WHERE id=?',(job_id,)).fetchone()
        return json.loads(row[0]) if row else None
    def recent(self):
        with self.connect() as db:return db.execute('SELECT id,title FROM jobs ORDER BY updated DESC LIMIT 30').fetchall()
    def export(self,text):
        folder=self.root/'planes'
        if folder.is_symlink():raise ValueError('La carpeta de planes no es válida.')
        folder.mkdir(mode=0o700,exist_ok=True)
        path=folder/(datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6]+'.md')
        with path.open('x',encoding='utf-8') as file:file.write(redact(text))
        path.chmod(0o600);return path

    def remember(self,job,verified=False):
        if verified is not True or job.get('status')!='Completado' or not job.get('workspace'):return
        tasks=job.get('tasks',[])
        if not tasks or not all(t.get('status')=='Completada' and t.get('checks') for t in tasks):return
        facts={'tasks':len(tasks),'files':sum(len(t.get('files',[])) for t in tasks),'checks':sum(len(t.get('checks',[])) for t in tasks),
               'failed_checks':sum(a['action']=='run' and a['result'].get('status')=='completed' and a['result'].get('exit_code')!=0 for t in tasks for a in t.get('actions',[])),
               'repair_passes':sum(t.get('repair_passes',0) for t in tasks),'patterns':patterns(tasks)}
        with self.connect() as db:
            db.execute('INSERT OR REPLACE INTO lessons VALUES(?,?,?,?)',(job['id'],job['workspace'],json.dumps(facts),datetime.now().isoformat()))
            db.execute('DELETE FROM lessons WHERE job_id NOT IN (SELECT job_id FROM lessons ORDER BY updated DESC LIMIT 30)')
    def lesson_summary(self,workspace=None):
        with self.connect() as db:
            rows=db.execute('SELECT facts FROM lessons'+(' WHERE workspace=?' if workspace else '')+' ORDER BY updated DESC LIMIT 10',(workspace,) if workspace else ()).fetchall()
        facts=[json.loads(row[0]) for row in rows]
        ids=sorted({ident for row in facts for ident in row.get('patterns',[]) if ident in LESSONS})
        return {'verified_jobs':len(facts),**{key:sum(row.get(key,0) for row in facts) for key in ('tasks','files','checks','failed_checks','repair_passes')},'lessons':[LESSONS[ident] for ident in ids]}
