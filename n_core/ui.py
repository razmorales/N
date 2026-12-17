"""Interfaz Tk ligera: ninguna llamada de red se realiza en el hilo de la ventana."""
import copy,json,os,queue,threading,tkinter as tk
from tkinter import ttk,messagebox,simpledialog
from pathlib import Path
from n_core.router import Router,Unavailable,Cancelled,redact
from n_core.store import Store
from n_core.agents import Coordinator,SYSTEM,report

BG='#101318';PANEL='#191e26';INK='#e9edf3';SOFT='#a4adbb';ACCENT='#a8d4ff'

class App:
    def __init__(self,root,demo=False):
        self.project=Path(root);self.demo=demo;self.store=Store(root)
        self.events=queue.Queue();self.router=Router(root,emit=lambda text:self.events.put(('route',text)))
        self.coordinator=Coordinator(self.router,self.store,lambda *event:self.events.put(event))
        self.busy=False;self.cancel=threading.Event();self.job=None;self.history=[];self.closed=False
        self.window=tk.Tk();self.window.title('N · Coordinador de agentes');self.window.geometry('1080x760');self.window.minsize(820,600)
        self.window.configure(bg=BG);self.window.protocol('WM_DELETE_WINDOW',self.close)
        style=ttk.Style(self.window);style.theme_use('clam')
        style.configure('TNotebook',background=BG,borderwidth=0);style.configure('TNotebook.Tab',background=PANEL,foreground=INK,padding=(18,10))
        style.map('TNotebook.Tab',background=[('selected','#314157')]);style.configure('Treeview',background=PANEL,fieldbackground=PANEL,foreground=INK,rowheight=30)
        style.configure('Treeview.Heading',background='#263140',foreground=INK)
        head=tk.Frame(self.window,bg=BG);head.pack(fill='x',padx=20,pady=14)
        tk.Label(head,text='N',bg=BG,fg=INK,font=('DejaVu Serif',36,'bold')).pack(side='left',padx=(0,15))
        tk.Label(head,text='PIENSA · DELEGA · REVISA\nModelos en línea con precio cero verificado',justify='left',bg=BG,fg=SOFT,font=('DejaVu Sans',11)).pack(side='left')
        self.button(head,'Ajustes',self.settings).pack(side='right')
        self.tabs=ttk.Notebook(self.window);self.tabs.pack(fill='both',expand=True,padx=20)
        chat=tk.Frame(self.tabs,bg=PANEL);team=tk.Frame(self.tabs,bg=PANEL);self.tabs.add(chat,text='Conversación');self.tabs.add(team,text='Equipo de agentes')
        self.chat=self.text(chat);self.chat.pack(fill='both',expand=True,padx=12,pady=12);self.chat.configure(state='disabled')
        self.write('N','Hola, Razz. Puedo ayudarte a pensar y coordinar un equipo. En Equipo de agentes, prepara primero los encargos y revísalos antes de ejecutarlos.')
        row=tk.Frame(chat,bg=PANEL);row.pack(side='bottom',fill='x',padx=12,pady=(0,12));self.chat.pack_forget();self.chat.pack(fill='both',expand=True,padx=12,pady=12)
        self.input=tk.Entry(row,bg=BG,fg=INK,insertbackground=INK,font=('DejaVu Sans',12),relief='flat');self.input.pack(side='left',fill='x',expand=True,ipady=10)
        self.send=self.button(row,'Enviar',self.send_chat);self.send.pack(side='right',padx=(10,0));self.input.bind('<Return>',lambda event:self.send_chat())
        tk.Label(team,text='¿Qué quieres conseguir? Describe el objetivo y las restricciones.',bg=PANEL,fg=INK).pack(anchor='w',padx=12,pady=(12,6))
        self.goal=self.text(team,height=3);self.goal.pack(fill='x',padx=12)
        bar=tk.Frame(team,bg=PANEL);bar.pack(fill='x',padx=12,pady=8)
        self.prepare=self.button(bar,'1. Preparar equipo',self.prepare_team);self.prepare.pack(side='left')
        self.edit=self.button(bar,'Editar encargo',self.edit_task);self.edit.pack(side='left',padx=6)
        self.run=self.button(bar,'2. Ejecutar / reanudar',self.run_team);self.run.pack(side='left')
        tk.Label(bar,text='A la vez:',bg=PANEL,fg=SOFT).pack(side='left',padx=(12,4))
        self.workers=tk.StringVar(value='1');self.parallel=ttk.Combobox(bar,values=['1','2'],textvariable=self.workers,width=3,state='readonly');self.parallel.pack(side='left')
        self.table=ttk.Treeview(team,columns=('role','status'),show='headings',height=5);self.table.heading('role',text='Subagente / encargo');self.table.heading('status',text='Estado')
        self.table.column('role',width=650);self.table.column('status',width=140);self.table.pack(fill='x',padx=12)
        self.table.bind('<<TreeviewSelect>>',lambda event:self.show_task())
        self.output=self.text(team,height=9);self.output.pack(fill='both',expand=True,padx=12,pady=8);self.output.configure(state='disabled')
        bottom=tk.Frame(team,bg=PANEL);bottom.pack(side='bottom',fill='x',padx=12,pady=(0,10));self.output.pack_forget();self.output.pack(fill='both',expand=True,padx=12,pady=8)
        self.button(bottom,'Ver informe completo',self.show_report).pack(side='left')
        self.button(bottom,'Guardar Markdown',self.export).pack(side='left',padx=8)
        self.recent=self.button(bottom,'Recuperar trabajo',self.restore);self.recent.pack(side='left')
        foot=tk.Frame(self.window,bg=BG);foot.pack(side='bottom',fill='x',padx=20,pady=12);self.tabs.pack_forget();self.tabs.pack(fill='both',expand=True,padx=20)
        self.status=tk.StringVar(value='Listo · Sin voz · Sin modelos locales')
        tk.Label(foot,textvariable=self.status,bg=BG,fg=ACCENT,anchor='w',wraplength=840).pack(side='left',fill='x',expand=True)
        self.stop=self.button(foot,'Detener',self.stop_work);self.stop.pack(side='right')
        self.controls();self.input.focus_set();self.window.after(80,self.poll)
    def button(self,parent,text,command):return tk.Button(parent,text=text,command=command,bg='#29374a',fg=INK,activebackground='#3c536e',activeforeground='white',relief='flat',cursor='hand2',padx=12,pady=8)
    def text(self,parent,**kwargs):return tk.Text(parent,bg=BG,fg=INK,insertbackground=INK,wrap='word',relief='flat',font=('DejaVu Sans',11),padx=10,pady=10,**kwargs)
    def write(self,who,text):
        self.chat.configure(state='normal');self.chat.insert('end',who+'\n'+str(text)+'\n\n');self.chat.see('end');self.chat.configure(state='disabled')
    def controls(self):
        state='disabled' if self.busy else 'normal'
        for button in (self.send,self.prepare,self.edit,self.recent):button.configure(state=state)
        self.run.configure(state='normal' if not self.busy and self.job else 'disabled')
        self.goal.configure(state=state);self.parallel.configure(state='disabled' if self.busy else 'readonly')
        self.stop.configure(state='normal' if self.busy else 'disabled')
    def launch(self,fn,kind):
        if self.busy:return
        self.busy=True;self.cancel=threading.Event();cancel=self.cancel;self.controls();self.status.set('Trabajando… Puedes detener la solicitud.')
        def work():
            try:self.events.put((kind,fn(cancel)))
            except Cancelled:self.events.put(('error','Trabajo detenido. No se iniciarán más solicitudes.'))
            except (Unavailable,ValueError) as error:self.events.put(('error',str(error)))
            except Exception:self.events.put(('error','No se pudo completar la operación. Revisa la conexión y vuelve a intentar.'))
            finally:self.events.put(('idle',None))
        threading.Thread(target=work,name='n-work',daemon=True).start()
    def send_chat(self):
        text=self.input.get().strip()
        if self.busy or not text:return
        if len(text)>6000:self.status.set('Divide el mensaje en partes más pequeñas.');return
        clean=redact(text);self.write('Tú',clean);self.input.delete(0,'end')
        history=list(self.history[-10:])
        def ask(cancel):
            answer,model=self.router.complete([{'role':'system','content':SYSTEM}]+history+[{'role':'user','content':clean}],cancel)
            return clean,answer,model
        self.launch(ask,'chat')
    def prepare_team(self):
        goal=self.goal.get('1.0','end').strip()
        if not goal:return self.status.set('Primero escribe qué quieres conseguir.')
        if self.job and not messagebox.askyesno('Preparar otro equipo','El trabajo actual está guardado. ¿Preparar un equipo nuevo?',parent=self.window):return
        self.launch(lambda cancel:self.coordinator.prepare(goal,cancel),'prepared')
    def run_team(self):
        if not self.job or self.busy:return
        goal=self.goal.get('1.0','end').strip()
        if goal!=self.job['goal']:
            self.status.set('Cambiaste el objetivo. Pulsa Preparar equipo para generar encargos acordes.');return
        job=copy.deepcopy(self.job);workers=int(self.workers.get())
        self.launch(lambda cancel:self.coordinator.run(job,cancel,workers),'finished')
    def refresh(self):
        if not self.job:return
        self.table.delete(*self.table.get_children())
        for task in self.job['tasks']:self.table.insert('', 'end',iid=task['id'],values=(task['role']+' · '+task['task'][:90],task['status']))
    def edit_task(self):
        selected=self.table.selection()
        if self.busy or not self.job or not selected:return self.status.set('Selecciona un subagente para editar su encargo.')
        task=next(t for t in self.job['tasks'] if t['id']==selected[0])
        value=simpledialog.askstring('Editar encargo','¿Qué debe entregar este subagente?',initialvalue=task['task'],parent=self.window)
        if value and value.strip() and len(value)<=2500:
            task.update(task=redact(value.strip()),status='Lista',result='',model='');self.job.update(summary='',status='Preparado');self.store.save(self.job);self.refresh()
    def show(self,text):self.output.configure(state='normal');self.output.delete('1.0','end');self.output.insert('1.0',text);self.output.configure(state='disabled')
    def show_task(self):
        if not self.job or not self.table.selection():return
        task=next((t for t in self.job['tasks'] if t['id']==self.table.selection()[0]),None)
        if task:self.show(task['role']+'\n\n'+task['task']+'\n\n'+(task['result'] or 'Todavía no hay resultado.')+'\n\nModelo: '+(task['model'] or 'pendiente'))
    def show_report(self):
        if self.job:self.show(report(self.job))
    def export(self):
        text=report(self.job) if self.job else ''
        if not text:return self.status.set('Prepara un equipo primero para tener un informe.')
        try:path=self.store.export(text);self.status.set('Guardado en '+str(path))
        except (OSError,ValueError):self.status.set('No pude guardar el Markdown. Revisa los permisos de la carpeta planes.')
    def restore(self):
        if self.busy:return
        rows=self.store.recent()
        if not rows:return self.status.set('Todavía no hay trabajos guardados.')
        dialog=tk.Toplevel(self.window);dialog.title('Recuperar trabajo');dialog.configure(bg=PANEL)
        listing=tk.Listbox(dialog,width=75,height=12,bg=BG,fg=INK)
        for _,title in rows:listing.insert('end',title)
        listing.pack(padx=12,pady=12)
        def load():
            selection=listing.curselection()
            if not selection:return
            self.job=self.store.load(rows[selection[0]][0]);self.goal.delete('1.0','end');self.goal.insert('1.0',self.job['goal']);self.refresh();self.show_report();self.controls();dialog.destroy()
        self.button(dialog,'Abrir',load).pack(pady=(0,12))
    def settings(self):
        if self.busy:return self.status.set('Espera o detén el trabajo antes de cambiar la conexión.')
        dialog=tk.Toplevel(self.window);dialog.title('Conexión gratuita');dialog.configure(bg=PANEL)
        tk.Label(dialog,text='N usa OpenRouter. Solo admite modelos con precio cero verificable.\nSi existe la conexión local de L, puede utilizar su clave sin copiarla.\nLa clave no se incluye en planes, informes ni GitHub.',bg=PANEL,fg=INK,justify='left',padx=16,pady=14).pack()
        tk.Label(dialog,text='Clave propia de N (opcional)',bg=PANEL,fg=SOFT).pack(anchor='w',padx=16)
        entry=tk.Entry(dialog,show='•',width=62,bg=BG,fg=INK,insertbackground=INK);entry.pack(padx=16,pady=8)
        def save():
            value=entry.get().strip()
            if value:
                if any(c.isspace() for c in value):return messagebox.showerror('Clave no válida','La clave no debe contener espacios.',parent=dialog)
                folder=self.project/'config'
                if folder.is_symlink():return
                folder.mkdir(mode=0o700,exist_ok=True);folder.chmod(0o700);path=folder/'openrouter_api_key'
                if path.is_symlink():return
                fd=os.open(path,os.O_CREAT|os.O_WRONLY|os.O_TRUNC|os.O_NOFOLLOW,0o600)
                with os.fdopen(fd,'w') as file:file.write(value+'\n')
                path.chmod(0o600)
            dialog.destroy();self.launch(lambda cancel:len(self.router.models(refresh=True)),'connection')
        self.button(dialog,'Guardar y comprobar catálogo',save).pack(pady=12)
    def stop_work(self):
        self.cancel.set();self.status.set('Deteniendo… La solicitud en curso puede tardar hasta su tiempo de espera; no se iniciarán más tareas.')
    def poll(self):
        if self.closed:return
        for _ in range(60):
            try:kind,data=self.events.get_nowait()
            except queue.Empty:break
            if kind=='chat':
                question,answer,model=data;self.history.extend([{'role':'user','content':question},{'role':'assistant','content':answer}]);del self.history[:-10]
                self.write('N',answer);self.status.set('Listo · Modelo: '+model)
            elif kind in ('prepared','finished'):
                self.job=data;self.goal.configure(state='normal');self.goal.delete('1.0','end');self.goal.insert('1.0',data['goal']);self.refresh();self.show_report();self.status.set('Revisa los encargos y pulsa Ejecutar.' if kind=='prepared' else 'Equipo: '+data['status'])
            elif kind=='task':
                ident,status=data
                if self.table.exists(ident):self.table.set(ident,'status',status)
            elif kind=='updated':
                current=self.store.load(data)
                if current:self.job=current;self.refresh()
            elif kind in ('route','status'):self.status.set(data)
            elif kind=='connection':self.status.set(str(data)+' modelos gratuitos verificables en el catálogo. Las cuotas se comprueban al solicitar una respuesta.')
            elif kind=='error':self.status.set(data);self.write('Aviso',data)
            elif kind=='idle':self.busy=False;self.controls()
        self.window.after(80 if self.busy else 200,self.poll)
    def close(self):
        self.cancel.set()
        if self.busy:
            self.status.set('Deteniendo y guardando el trabajo antes de cerrar…')
            self.window.after(150,self.close);return
        self.closed=True;self.window.destroy()
    def run_forever(self):self.window.mainloop()
