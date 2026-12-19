#!/usr/bin/env python3
"""N: agente coordinador sin voz, con IA gratuita en línea o local. Ejecuta python3 main.py."""
import argparse,fcntl,os,signal
from pathlib import Path

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--demo',action='store_true',help='Abrir la interfaz sin enviar consultas automáticamente')
    args=parser.parse_args();root=Path(__file__).resolve().parent
    directory=root/'data'
    if directory.is_symlink():raise SystemExit('Carpeta de datos no válida.')
    directory.mkdir(mode=0o700,exist_ok=True);directory.chmod(0o700)
    fd=os.open(directory/'instance.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:print('N ya está abierto.');return 0
        from n_core.ui import App
        app=App(root,demo=args.demo)
        def close_requested(*_args):
            if not app.closed:app.window.after(0,app.close)
        signal.signal(signal.SIGTERM,close_requested)
        signal.signal(signal.SIGINT,close_requested)
        app.run_forever()
    return 0
if __name__=='__main__':raise SystemExit(main())
