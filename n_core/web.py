"""Consultas web de lectura: sin claves, cookies, red privada ni ejecución de páginas."""
import http.client,ipaddress,json,socket,ssl
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import urlsplit,urljoin,urlencode,parse_qs,unquote
from n_core.router import Unavailable,Cancelled

class Page(HTMLParser):
 def __init__(self):super().__init__(convert_charrefs=True);self.skip=0;self.text=[];self.links=[];self.anchor=None
 def handle_starttag(self,tag,attrs):
  if tag in ('script','style','noscript'):self.skip+=1
  if tag=='a':
   row=dict(attrs);self.anchor=[row.get('href',''),''] if 'result' in row.get('class','') else None
 def handle_endtag(self,tag):
  if tag in ('script','style','noscript'):self.skip=max(0,self.skip-1)
  if tag=='a' and self.anchor:self.links.append(self.anchor);self.anchor=None
 def handle_data(self,data):
  if not self.skip:
   self.text.append(data)
   if self.anchor:self.anchor[1]+=data

def target(url):
 if not isinstance(url,str) or len(url)>2000 or any(c in url for c in '\r\n\0'):raise Unavailable('URL no válida.')
 try:row=urlsplit(url)
 except ValueError:raise Unavailable('URL no válida.') from None
 try:
     port=row.port
     if port is not None and port==0:
         raise Unavailable('Puerto web no válido.')
     port=port or (443 if row.scheme=='https' else 80)
 except ValueError:raise Unavailable('Puerto web no válido.') from None
 if row.scheme not in ('http','https') or not row.hostname or row.username is not None or row.password is not None or port!=(443 if row.scheme=='https' else 80):raise Unavailable('Solo páginas públicas HTTP/HTTPS, sin credenciales ni puertos especiales.')
 try:
  host=row.hostname.encode('idna').decode().rstrip('.')
 except UnicodeError:
  raise Unavailable('Hostname no válido.') from None
 try:addresses=socket.getaddrinfo(host,port,type=socket.SOCK_STREAM)
 except OSError:raise Unavailable('No pude resolver el sitio web.') from None
 ips=list(dict.fromkeys(item[4][0] for item in addresses))
 if not ips or any(not ipaddress.ip_address(ip).is_global for ip in ips):raise Unavailable('La consulta web no puede acceder a localhost, redes privadas ni servicios internos.')
 return row,host,port,ips[0]

def fetch(url,cancel):
 for _ in range(4):
  if cancel.is_set():raise Cancelled('Consulta web detenida.')
  row,host,port,ip=target(url)
  connection=http.client.HTTPSConnection(host,port,timeout=10,context=ssl.create_default_context()) if row.scheme=='https' else http.client.HTTPConnection(host,port,timeout=10)
  # Fijar la IP ya validada; TLS sigue comprobando el nombre original del sitio.
  connection._create_connection=lambda address,timeout=10,source_address=None,**kw:socket.create_connection((ip,port),timeout,source_address)
  try:
   connection.request('GET',row.path or '/' if not row.query else (row.path or '/')+'?'+row.query,headers={'User-Agent':'N/0.2 (read-only research)','Accept':'text/html,text/plain,application/json','Accept-Encoding':'identity'})
   response=connection.getresponse()
   if response.status in (301,302,303,307,308):
    location=response.getheader('Location')
    if not location:raise Unavailable('El sitio devolvió una redirección sin destino.')
    url=urljoin(url,location);continue
   if not 200<=response.status<300:raise Unavailable('El sitio respondió con HTTP '+str(response.status)+'.')
   content_type=response.getheader('Content-Type','').lower()
   if not any(t in content_type for t in ('text/','application/json','application/xml','application/xhtml','application/rss+xml')):raise Unavailable('La consulta web solo lee texto, HTML o JSON; no descarga ejecutables ni archivos binarios.')
   body=response.read(256001)
   if cancel.is_set():raise Cancelled('Consulta web detenida.')
   return url,body[:256000].decode('utf-8',errors='replace'),len(body)>256000,content_type
  except (OSError,http.client.HTTPException):raise Unavailable('No pude leer la página web; no se ejecutó contenido del sitio.') from None
  finally:connection.close()
 raise Unavailable('El sitio redirige demasiadas veces.')

class Web:
 def __init__(self,root,mode=lambda:'online',transport=None):self.root=root;self.mode=mode;self.transport=transport or fetch
 def enabled(self):
  path=self.root/'config/web_enabled'
  if path.is_symlink():return False
  if path.is_file():return path.read_text().strip()=='enabled'
  return self.mode()=='online'
 def read(self,url,cancel):
  if not self.enabled():raise Unavailable('La consulta web está desactivada en Ajustes; no se accedió a internet.')
  final,body,truncated,kind=self.transport(url,cancel);parser=Page()
  if 'html' in kind:parser.feed(body);text=' '.join(' '.join(parser.text).split())
  else:text=body
  return {'url':final,'text':text[:12000],'truncated':truncated or len(text)>12000,'untrusted_data':True}
 def search(self,query,cancel):
  if not self.enabled():raise Unavailable('La consulta web está desactivada en Ajustes.')
  if not isinstance(query,str) or not 1<=len(query.strip())<=300:raise Unavailable('La búsqueda admite entre 1 y 300 caracteres.')
  url='https://html.duckduckgo.com/html/?'+urlencode({'q':query.strip()})
  results=[];source='DuckDuckGo'
  try:
   final,body,truncated,kind=self.transport(url,cancel);parser=Page();parser.feed(body)
   for link,title in parser.links:
    link=urljoin(final,link);parsed=urlsplit(link)
    if 'duckduckgo.com' in (parsed.hostname or ''):link=parse_qs(parsed.query).get('uddg',[''])[0]
    if link.startswith(('https://','http://')) and title.strip():results.append({'title':' '.join(title.split())[:160],'url':link})
    if len(results)==6:break
  except Unavailable:pass
  if not results:
   source='Bing RSS'
   try:
    final,body,truncated,kind=self.transport('https://www.bing.com/search?'+urlencode({'format':'rss','q':query.strip()}),cancel)
    if '<!DOCTYPE' in body.upper() or '<!ENTITY' in body.upper():raise ValueError('XML no permitido')
    tree=ET.fromstring(body)
    for item in tree.findall('./channel/item'):
     link=item.findtext('link','');title=item.findtext('title','')
     if link.startswith(('https://','http://')) and title.strip():results.append({'title':' '.join(title.split())[:160],'url':link})
     if len(results)==6:break
   except (Unavailable,ET.ParseError,ValueError):pass
  return {'query':query,'results':results,'source':source if results else '', 'note':'' if results else 'Los buscadores no devolvieron resultados legibles o pidieron verificación. Puedes consultar una URL pública directamente.','untrusted_data':True}
