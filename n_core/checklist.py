"""Entregables verificables. Son criterios de cierre, nunca permisos de ejecución."""
import json
from n_core.tools import Workspace,ToolError
from n_core.context import clip

def requirements(row):
    files=row.get('files',[]);checks=row.get('checks',[])
    if not isinstance(files,list) or len(files)>6 or not isinstance(checks,list) or len(checks)>2:raise ValueError('El encargo admite hasta seis archivos y dos comprobaciones concretas.')
    normalized=[]
    try:
        for path in files:
            parts=Workspace.parts(path)
            if not parts:raise ToolError('Falta el nombre de archivo.')
            name='/'.join(parts)
            if name not in normalized:normalized.append(name)
    except ToolError as error:raise ValueError('Entregable no válido: '+str(error)) from None
    for argv in checks:
        if not isinstance(argv,list) or not 2<=len(argv)<=24 or any(not isinstance(x,str) or len(x)>1000 or '\x00' in x for x in argv) or argv[0]!='python3':
            raise ValueError('Las comprobaciones del encargo deben ser argumentos de python3; no conceden autorización para ejecutarlos.')
    return {'files':normalized,'checks':[list(argv) for argv in checks]}

def command_key(item):
    argv=item.get('argv')
    return json.dumps(argv,ensure_ascii=False) if argv else item.get('target_key',item.get('path'))

def pending(requirement,workspace,receipts):
    """Comparar cada comando y los archivos exactos de su copia aprobada."""
    versions=workspace.versions(requirement['files'])
    missing=[path for path,digest in versions.items() if digest=='missing']
    last={command_key(item):item['result'] for item in receipts if item['action']=='run' and item['result'].get('executed') is not False}
    checks=[];passed=[]
    for argv in requirement['checks']:
        result=last.get(json.dumps(argv,ensure_ascii=False),{})
        if result.get('status')!='completed' or result.get('exit_code')!=0:reason='No hay una ejecución satisfactoria de este comando.'
        elif any(result.get('checked_files',{}).get(path)!=digest for path,digest in versions.items()):reason='Los archivos actuales no son los de la comprobación aprobada; vuelve a ejecutar tras las últimas ediciones.'
        else:
            passed.append(argv);continue
        row={'argv':argv,'pending':reason}
        if result.get('output') and result.get('exit_code')!=0:row.update(exit_code=result.get('exit_code'),last_output=clip(result['output'],1200))
        checks.append(row)
    return {'missing_files':missing,'pending_checks':checks,'passed_checks':passed}

def complete(state):return not state['missing_files'] and not state['pending_checks']
