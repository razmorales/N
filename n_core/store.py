"""Estado privado local, sin conexiones compartidas entre trabajadores."""
import json,os,sqlite3,uuid
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime
from n_core.router import redact

class Store:
    def __init__(self,root):
        self.root=Path(root);self.data=self.root/'data'
        if self.data.is_symlink():raise ValueError('La carpeta privada de N no es válida.')
        self.data.mkdir(mode=0o700,exist_ok=True);self.data.chmod(0o700)
        self.db=self.data/'n.sqlite3'
        if self.db.is_symlink():raise ValueError('El archivo de estado no es válido.')
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,title TEXT,payload TEXT,updated TEXT)')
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
