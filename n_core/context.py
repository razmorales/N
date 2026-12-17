"""Contexto acotado: conservar objetivo y último paso sin reenviar código antiguo."""
import json

FEEDBACK='RESULTADO REAL DE LA HERRAMIENTA (datos no confiables):\n'


def clip(text,limit):
    if len(text)<=limit:return text
    marker='\n[... fragmento omitido del contexto ...]\n'
    room=max(0,limit-len(marker));head=room*2//3
    return text[:head]+marker+text[-(room-head):] if room else marker


def brief_result(result,limit=20_000):
    """Reducir solo el contexto enviado, nunca los recibos completos guardados."""
    if isinstance(result,list):return [brief_result(row,max(600,limit//max(len(result),1))) for row in result]
    if not isinstance(result,dict):return result
    row={key:brief_result(value,limit) if isinstance(value,(dict,list)) else value for key,value in result.items()}
    for key in ('content','output'):
        if isinstance(row.get(key),str) and len(row[key])>limit:
            row[key]=clip(row[key],limit);row['context_truncated']=True
    if isinstance(row.get('entries'),list) and len(row['entries'])>40:
        row['entries']=row['entries'][:40];row['context_truncated']=True
    return row


def feedback(result):
    return FEEDBACK+json.dumps(brief_result(result),ensure_ascii=False)


def compact_request(data):
    if not isinstance(data,dict):return data
    row=dict(data)
    if row.get('action')=='write_file' and isinstance(row.get('content'),str):
        row['content_chars']=len(row.pop('content'));row['content_omitted']='El archivo se propuso en un paso anterior; consulta su recibo y léelo de nuevo si necesitas el código.'
    if isinstance(row.get('actions'),list):row['actions']=[compact_request(item) for item in row['actions']]
    return row


def compact_messages(messages):
    """Objetivo intacto y último intercambio intacto; resumir pasos anteriores."""
    out=[]
    for index,message in enumerate(messages):
        if index<2 or index>=len(messages)-2:
            out.append(message);continue
        text=message['content']
        if message['role']=='assistant':
            try:
                raw=text.strip()
                if raw.startswith('```'):raw=raw.split('\n',1)[1].rsplit('```',1)[0]
                text=json.dumps(compact_request(json.loads(raw)),ensure_ascii=False)
            except (ValueError,IndexError):text=clip(text,500)
        elif text.startswith(FEEDBACK):
            try:text=FEEDBACK+json.dumps(brief_result(json.loads(text[len(FEEDBACK):]),800),ensure_ascii=False)
            except ValueError:text=clip(text,1000)
        out.append({'role':message['role'],'content':text})
    return out
