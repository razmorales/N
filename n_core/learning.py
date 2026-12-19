"""Patrones seguros derivados de recibos; nunca instrucciones aportadas por un modelo."""
LESSONS={
 'versions':'Usa la versión realmente leída y last_seen; no inventes hashes ni ignores cambios externos.',
 'small_edits':'Para corregir pocas líneas usa edit_file y conserva el resto del archivo; evita reescrituras incompletas.',
 'diagnose_first':'Consulta el último fallo y las comprobaciones ya aprobadas antes de volver a ejecutar pruebas.',
 'own_scope':'Limita los cambios a los archivos declarados de tu encargo y conserva los de los otros roles.'}

def patterns(tasks):
 ids=set()
 for task in tasks:
  for action in task.get('actions',[]):
   row=action['result'];error=str(row.get('error','')).lower()
   if any(word in error for word in ('sha256','versión','lee primero')):ids.add('versions')
   if any(word in error for word in ('python incompleto','archivo completo')):ids.add('small_edits')
   if 'ya se intentó' in error or action['action']=='run' and row.get('status')=='completed' and row.get('exit_code')!=0:ids.add('diagnose_first')
   if row.get('scope_blocked'):ids.add('own_scope')
 return sorted(ids)
