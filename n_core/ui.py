"""Interfaz Tk ligera: ninguna llamada de red se realiza en el hilo de la ventana."""
import copy,gc,json,os,queue,threading,tkinter as tk
from tkinter import ttk,messagebox,simpledialog,filedialog
from pathlib import Path
from n_core.providers import Connections
from n_core.router import Router,Unavailable,Cancelled,redact
from n_core.store import Store
from n_core.agents import Coordinator,SYSTEM,report
from n_core.tools import Workspace,ToolError
from n_core.tool_agent import ToolAgent
from n_core.activity import apply_event,merge_job,visible,summary,detail_text,recovered,ACTIVE

BG='#030a10';PANEL='#07151e';INK='#c7f9fd';SOFT='#6ba9b5';ACCENT='#55f2ff';EDGE='#176878';BUTTON='#09222c'

class App:
    def __init__(self,root,demo=False):
        self.project=Path(root);self.demo=demo;self.store=Store(root)
        self.events=queue.Queue();self.router=Connections(root,emit=lambda text:self.events.put(('route',text)))
        self.coordinator=Coordinator(self.router,self.store,lambda *event:self.events.put(event))
        self.workspace=None;self.approval_queue=[];self.approval_dialog=None;self.worker_threads=[]
        self.detail_mode='activity';self._shown_text=None
        self.busy=False;self.cancel=threading.Event();self.job=None;self.history=[];self.closed=False
        self.window=tk.Tk();self.window.title('N · Coordinador de agentes');self.window.geometry('1280x850');self.window.minsize(820,600)
        self.window.configure(bg=BG);self.window.protocol('WM_DELETE_WINDOW',self.close)
        style=ttk.Style(self.window);style.theme_use('clam')
        style.configure('TNotebook',background=BG,borderwidth=1,bordercolor=EDGE,lightcolor=EDGE,darkcolor=EDGE);style.configure('TNotebook.Tab',background=PANEL,foreground=INK,padding=(18,10))
        style.map('TNotebook.Tab',background=[('selected',EDGE)]);style.configure('Treeview',background=PANEL,fieldbackground=PANEL,foreground=INK,rowheight=26)
        style.configure('Treeview.Heading',background=BUTTON,foreground=ACCENT,font=('DejaVu Sans Mono',10,'bold'))
        style.configure('Treeview.Heading',bordercolor=EDGE,lightcolor=EDGE,darkcolor=EDGE)
        style.map('Treeview',background=[('selected','#0d4050')],foreground=[('selected',ACCENT)])
        style.configure('Treeview',font=('DejaVu Sans Mono',10),bordercolor=EDGE,lightcolor=EDGE,darkcolor=EDGE)
        style.configure('TNotebook.Tab',font=('DejaVu Sans Mono',10,'bold'),bordercolor=EDGE,lightcolor=EDGE,darkcolor=EDGE)
        style.configure('TCombobox',fieldbackground=BUTTON,background=BUTTON,foreground=INK,arrowcolor=ACCENT)
        style.map('TCombobox',fieldbackground=[('readonly',BUTTON)],foreground=[('readonly',INK)])
        style.configure('Horizontal.TProgressbar',background=ACCENT,troughcolor=BG,bordercolor=EDGE,thickness=8)
        for option,value in [('background',BUTTON),('activeBackground',EDGE),('troughColor',BG),('highlightThickness',0),('borderWidth',0)]:self.window.option_add('*Scrollbar.'+option,value)
        head=tk.Frame(self.window,bg=BG);self.header=head;head.pack(fill='x',padx=20,pady=(10,8))
        tk.Label(head,text='N',bg=BG,fg=ACCENT,font=('DejaVu Serif',42,'bold')).pack(side='left',padx=(0,15))
        tk.Label(head,text='ASISTENTE COORDINADOR\nMODELOS GRATUITOS · ARCHIVOS · CÓDIGO · SUBAGENTES',justify='left',bg=BG,fg=SOFT,font=('DejaVu Sans',11)).pack(side='left')
        project_bar=tk.Frame(self.window,bg=BG);self.project_bar=project_bar;project_bar.pack(fill='x',padx=20,pady=(0,8))
        self.button(project_bar,'Ajustes',self.settings).pack(side='right')
        self.button(project_bar,'Elegir proyecto…',self.choose_project).pack(side='left')
        self.project_label=tk.StringVar(value='Sin proyecto · conversación y análisis, sin herramientas de archivos')
        tk.Label(project_bar,textvariable=self.project_label,bg=BG,fg=SOFT,anchor='w',wraplength=480).pack(side='left',padx=12)
        self.body=tk.Frame(self.window,bg=BG);self.body.pack(fill='both',expand=True,padx=20)
        self.build_core()
        self.tabs=ttk.Notebook(self.body);self.tabs.pack(fill='both',expand=True)
        chat=tk.Frame(self.tabs,bg=PANEL);team=tk.Frame(self.tabs,bg=PANEL);self.tabs.add(chat,text='Conversación');self.tabs.add(team,text='Equipo de agentes')
        self.chat=self.text(chat);self.chat.pack(fill='both',expand=True,padx=12,pady=12);self.chat.configure(state='disabled')
        self.write('N','Hola, Razz. Elige un proyecto para trabajar con archivos y código. Te mostraré cada cambio y comprobación antes de ejecutarlos. También puedes preparar un equipo y revisar sus encargos.')
        row=tk.Frame(chat,bg=PANEL);row.pack(side='bottom',fill='x',padx=12,pady=(0,12));self.chat.pack_forget();self.chat.pack(fill='both',expand=True,padx=12,pady=12)
        self.input=tk.Entry(row,bg=BG,fg=INK,insertbackground=INK,font=('DejaVu Sans',12),relief='flat');self.input.pack(side='left',fill='x',expand=True,ipady=10)
        self.send=self.button(row,'Enviar',self.send_chat);self.send.pack(side='right',padx=(10,0));self.input.bind('<Return>',lambda event:self.send_chat())
        self.goal_area=tk.Frame(team,bg=PANEL);self.goal_area.pack(fill='x')
        tk.Label(self.goal_area,text='¿Qué quieres conseguir? N propondrá encargos para que los revises antes de empezar.',bg=PANEL,fg=INK).pack(anchor='w',padx=12,pady=(12,6))
        self.goal=self.text(self.goal_area,height=2);self.goal.pack(fill='x',padx=12)
        self.goal_summary_frame=tk.Frame(team,bg=PANEL)
        self.goal_summary=tk.StringVar(value='')
        tk.Label(self.goal_summary_frame,textvariable=self.goal_summary,bg=PANEL,fg=INK,anchor='w',wraplength=720).pack(side='left',fill='x',expand=True)
        self.button(self.goal_summary_frame,'Editar objetivo',lambda:self.goal_mode(True)).pack(side='right')
        bar=tk.Frame(team,bg=PANEL);self.team_controls=bar;bar.pack(fill='x',padx=12,pady=6)
        self.prepare=self.button(bar,'1. Preparar equipo',self.prepare_team);self.prepare.pack(side='left')
        self.run=self.button(bar,'2. Iniciar equipo',self.run_team);self.run.pack(side='left',padx=6)
        self.edit=self.button(bar,'Editar encargo',self.edit_task);self.edit.pack(side='left')
        tk.Label(bar,text='A la vez:',bg=PANEL,fg=SOFT).pack(side='left',padx=(12,4))
        self.workers=tk.StringVar(value='1');self.parallel=ttk.Combobox(bar,values=['1','2'],textvariable=self.workers,width=3,state='readonly');self.parallel.pack(side='left')
        self.team_summary=tk.StringVar(value=summary(None)[0]);self.team_hint=tk.StringVar(value='Describe tu objetivo y pulsa Preparar equipo.')
        tk.Label(team,textvariable=self.team_summary,bg=PANEL,fg=ACCENT,anchor='w').pack(fill='x',padx=12,pady=(2,3))
        self.progress=ttk.Progressbar(team,mode='determinate',maximum=1,value=0);self.progress.pack(fill='x',padx=12,pady=(0,5))
        table_frame=tk.Frame(team,bg=PANEL);table_frame.pack(fill='x',padx=12)
        self.table=ttk.Treeview(table_frame,columns=('role','status','detail','model'),show='headings',height=4,selectmode='browse')
        for column,title,width in [('role','Subagente',120),('status','Estado',175),('detail','Qué está haciendo',250),('model','Modelo / ruta',140)]:
            self.table.heading(column,text=title);self.table.column(column,width=width,minwidth=70)
        self.table.pack(side='left',fill='x',expand=True)
        scroll_agents=tk.Scrollbar(table_frame,command=self.table.yview);scroll_agents.pack(side='right',fill='y');self.table.configure(yscrollcommand=scroll_agents.set)
        for name,color in [('working','#a8d4ff'),('waiting','#ffd48a'),('done','#a1dbb0'),('attention','#ffb3a4'),('queued','#a4adbb')]:self.table.tag_configure(name,foreground=color)
        self.table.bind('<<TreeviewSelect>>',lambda event:self.show_task('activity'))
        self.table.bind('<Double-1>',lambda event:self.show_task('result'))
        tk.Label(team,textvariable=self.team_hint,bg=PANEL,fg=SOFT,anchor='w',wraplength=980).pack(fill='x',padx=12,pady=5)
        detail_bar=tk.Frame(team,bg=PANEL);detail_bar.pack(fill='x',padx=12)
        self.detail_title=tk.StringVar(value='Selecciona un subagente para ver su encargo y sus pasos.')
        tk.Label(detail_bar,textvariable=self.detail_title,bg=PANEL,fg=INK,anchor='w').pack(side='left',fill='x',expand=True)
        self.button(detail_bar,'Actividad',lambda:self.show_task('activity')).pack(side='left')
        self.button(detail_bar,'Resultado',lambda:self.show_task('result')).pack(side='left',padx=(6,0))
        self.output_frame=tk.Frame(team,bg=PANEL);self.output_frame.pack(fill='both',expand=True,padx=12,pady=8)
        output_scroll=tk.Scrollbar(self.output_frame);output_scroll.pack(side='right',fill='y')
        self.output=self.text(self.output_frame,height=7);self.output.pack(fill='both',expand=True);self.output.configure(state='disabled',yscrollcommand=output_scroll.set);output_scroll.configure(command=self.output.yview)
        bottom=tk.Frame(team,bg=PANEL);bottom.pack(side='bottom',fill='x',padx=12,pady=(0,10));self.output_frame.pack_forget();self.output_frame.pack(fill='both',expand=True,padx=12,pady=8)
        self.button(bottom,'Informe del equipo',self.show_report).pack(side='left')
        self.button(bottom,'Guardar informe .md',self.export).pack(side='left',padx=8)
        self.recent=self.button(bottom,'Trabajos guardados',self.restore);self.recent.pack(side='left')
        self.review_button=self.button(bottom,'Revisar acción pendiente',self.raise_review)
        foot=tk.Frame(self.window,bg=BG);foot.pack(side='bottom',fill='x',padx=20,pady=12);self.body.pack_forget();self.body.pack(fill='both',expand=True,padx=20)
        self.status=tk.StringVar(value='Listo · Sin voz · Sin modelos locales')
        tk.Label(foot,textvariable=self.status,bg=BG,fg=ACCENT,anchor='w',wraplength=840).pack(side='left',fill='x',expand=True)
        self.stop=self.button(foot,'Detener',self.stop_work);self.stop.pack(side='right')
        self.controls();self.input.focus_set();self.poll_id=self.window.after(80,self.poll)
        self._compact=None;self._core_hidden=None;self.window.bind('<Configure>',self.responsive)
    def button(self,parent,text,command):return tk.Button(parent,text=text,command=command,bg=BUTTON,fg=ACCENT,activebackground=EDGE,activeforeground='white',relief='flat',cursor='hand2',font=('DejaVu Sans Mono',10,'bold'),highlightthickness=1,highlightbackground=EDGE,padx=10,pady=6)
    def text(self,parent,**kwargs):return tk.Text(parent,bg=BG,fg=INK,insertbackground=INK,wrap='word',relief='flat',font=('DejaVu Sans Mono',11),highlightthickness=1,highlightbackground=EDGE,highlightcolor=ACCENT,padx=10,pady=10,**kwargs)
    def write(self,who,text):
        self.chat.configure(state='normal');self.chat.insert('end',who+'\n'+str(text)+'\n\n');self.chat.see('end');self.chat.configure(state='disabled')
    def responsive(self,event):
        if event.widget is not self.window:return
        hidden=event.width<1100 or event.height<700
        if hidden!=self._core_hidden:
            self._core_hidden=hidden
            if hidden:self.core_frame.pack_forget()
            else:self.core_frame.pack(side='left',fill='y',padx=(0,12),before=self.tabs)
        compact=event.height<700
        if compact!=self._compact:
            self._compact=compact;self.table.configure(height=2 if compact else 4)
            if compact:self.header.pack_forget()
            else:self.header.pack(fill='x',padx=20,pady=(10,8),before=self.project_bar)
    def build_core(self):
        self.core_frame=tk.Frame(self.body,bg=BG,highlightbackground=EDGE,highlightthickness=1,width=250)
        self.core_frame.pack(side='left',fill='y',padx=(0,12));self.core_frame.pack_propagate(False)
        tk.Label(self.core_frame,text='◈  NÚCLEO DE N  ◈',bg=BG,fg=SOFT,font=('DejaVu Sans Mono',11,'bold')).pack(pady=(18,4))
        self.core=tk.Canvas(self.core_frame,bg=BG,highlightthickness=0,height=300);self.core.pack(fill='x',padx=8)
        self.core_mode=tk.StringVar(value='LISTO');self._core_signature=None
        tk.Label(self.core_frame,textvariable=self.core_mode,bg=BG,fg=ACCENT,font=('DejaVu Sans Mono',12,'bold')).pack(pady=8)
        for label,action in [('CONVERSACIÓN',lambda:self.tabs.select(0)),('EQUIPO DE AGENTES',lambda:self.tabs.select(1))]:self.button(self.core_frame,label,action).pack(fill='x',padx=12,pady=5)
        tk.Label(self.core_frame,text='Revisa cada acción.\nConsulta el avance de cada agente.\nGuarda el resultado en Markdown.',justify='left',bg=BG,fg=SOFT,font=('DejaVu Sans Mono',9),wraplength=220).pack(padx=12,pady=20)
        tk.Label(self.core_frame,text='SIN VOZ · SIN MODELOS LOCALES',bg=BG,fg=SOFT,font=('DejaVu Sans Mono',8)).pack(side='bottom',pady=18)
        self.core.bind('<Configure>',lambda event:self.draw_core())
    def draw_core(self):
        w=self.core.winfo_width();h=self.core.winfo_height();mode=self.core_mode.get();signature=(w,h,mode)
        if signature==self._core_signature:return
        self._core_signature=signature;self.core.delete('all');cx=w/2;cy=h/2;r=min(w*.44,130)
        for x in range(0,w,22):self.core.create_line(x,0,x,h,fill=BUTTON)
        for y in range(0,h,22):self.core.create_line(0,y,w,y,fill=BUTTON)
        for factor in (1,.88,.73):self.core.create_oval(cx-r*factor,cy-r*factor,cx+r*factor,cy+r*factor,outline=EDGE)
        for start in (8,104,202,286):self.core.create_arc(cx-r,cy-r,cx+r,cy+r,start=start,extent=55,style='arc',outline=ACCENT,width=2)
        self.core.create_oval(cx-r*.58,cy-r*.58,cx+r*.58,cy+r*.58,fill=BUTTON,outline=ACCENT,width=2)
        self.core.create_text(cx,cy-6,text='N',fill=ACCENT,font=('DejaVu Serif',62,'bold'))
        self.core.create_text(cx,cy+r+30,text='◉  '+mode+'  ◉',fill='#42edb6' if mode=='LISTO' else '#ffc56c',font=('DejaVu Sans Mono',10,'bold'))
    def goal_mode(self,editing,force=False):
        if self.busy and not force:return
        self.goal_area.pack_forget();self.goal_summary_frame.pack_forget()
        frame=self.goal_area if editing else self.goal_summary_frame
        frame.pack(fill='x',before=self.team_controls,padx=0 if editing else 12,pady=0 if editing else (8,0))
        if editing:self.goal.focus_set()
    def controls(self):
        mode='TRABAJANDO' if self.busy else 'LISTO'
        if self.core_mode.get()!=mode:self.core_mode.set(mode)
        self.draw_core()
        state='disabled' if self.busy else 'normal'
        for button in (self.send,self.prepare,self.recent):button.configure(state=state)
        selected=bool(self.table.selection())
        self.edit.configure(state='normal' if not self.busy and selected else 'disabled')
        pending=bool(self.job and any(t['status']!='Completada' for t in self.job['tasks']))
        can_run=bool(self.job and (pending or self.job['status']!='Completado'))
        label='2. Iniciar equipo' if not self.job or self.job['status']=='Preparado' else ('Equipo terminado' if self.job['status']=='Completado' else 'Reanudar pendientes' if pending else 'Reintentar revisión')
        self.run.configure(state='normal' if not self.busy and can_run else 'disabled',text=label)
        self.goal.configure(state=state);self.parallel.configure(state='disabled' if self.busy else 'readonly')
        self.stop.configure(state='normal' if self.busy else 'disabled',text='Detener equipo' if self.busy and self.job and self.job['status']=='Trabajando' else 'Detener')
    def launch(self,fn,kind):
        if self.busy:return
        self.busy=True;self.cancel=threading.Event();cancel=self.cancel;self.controls();self.status.set('Trabajando… Puedes detener la solicitud.')
        def work():
            try:self.events.put((kind,fn(cancel)))
            except Cancelled as error:self.events.put(('error','Trabajo detenido. Los cambios aprobados no se deshacen.\n'+getattr(error,'verified_report','')))
            except (Unavailable,ValueError) as error:self.events.put(('error',str(error)+'\n'+getattr(error,'verified_report','')))
            except Exception:self.events.put(('error','No se pudo completar la operación. Revisa la conexión y vuelve a intentar.'))
            finally:self.events.put(('idle',None))
        thread=threading.Thread(target=work,name='n-work',daemon=True)
        self.worker_threads=[t for t in self.worker_threads if t.is_alive()]+[thread];thread.start()
        self.window.after_cancel(self.poll_id);self.poll_id=self.window.after(20,self.poll)
    def choose_project(self):
        if self.busy:return self.status.set('Detén o termina el trabajo antes de cambiar de proyecto.')
        path=filedialog.askdirectory(title='Proyecto autorizado para N y sus subagentes',parent=self.window)
        if not path:return
        if not messagebox.askyesno('Compartir este proyecto',
                'N y sus subagentes podrán leer los archivos de texto permitidos de esta carpeta y enviarlos a modelos gratuitos en línea.\n\n'+path+'\n\nLas escrituras y comprobaciones se autorizarán una por una. ¿Elegir este proyecto?',parent=self.window):return
        try:workspace=Workspace(path,self.project)
        except (ToolError,OSError,ValueError) as error:return self.status.set(str(error))
        if self.workspace:self.workspace.close()
        self.workspace=workspace;self.project_label.set('Proyecto: '+str(workspace.root))
        self.history.clear();self.status.set('Proyecto elegido. Puedes pedir cambios en el chat o ejecutar un equipo.')
    def approve(self,proposal,cancel):
        request={'proposal':proposal,'cancel':cancel,'event':threading.Event(),'approved':False}
        self.events.put(('approval',request))
        while not request['event'].wait(.1):
            if cancel.is_set() or self.closed:return False
        return request['approved'] and not cancel.is_set()
    def next_approval(self):
        if self.approval_dialog is not None:return
        while self.approval_queue:
            request=self.approval_queue.pop(0)
            if request['cancel'].is_set():request['event'].set();continue
            proposal=request['proposal'];dialog=tk.Toplevel(self.window)
            self.approval_dialog=(dialog,request);dialog.title(proposal.title);dialog.geometry('850x620');dialog.configure(bg=PANEL)
            owner=getattr(proposal,'agent_name','N')
            tk.Label(dialog,text='Solicita: '+owner,bg=PANEL,fg=ACCENT,font=('DejaVu Sans',11,'bold')).pack(anchor='w',padx=14,pady=(10,0))
            tk.Label(dialog,text=proposal.title,bg=PANEL,fg=INK,font=('DejaVu Sans',13,'bold')).pack(anchor='w',padx=14,pady=12)
            tk.Label(dialog,text='Revisa esta acción concreta. Autorizar no concede permiso para las siguientes.',bg=PANEL,fg=SOFT).pack(anchor='w',padx=14)
            frame=tk.Frame(dialog,bg=PANEL);frame.pack(fill='both',expand=True,padx=14,pady=12)
            scroll=tk.Scrollbar(frame);scroll.pack(side='right',fill='y')
            details=self.text(frame);details.configure(font=('DejaVu Sans Mono',10),yscrollcommand=scroll.set)
            details.pack(fill='both',expand=True);details.insert('1.0',proposal.details);details.configure(state='disabled');scroll.configure(command=details.yview)
            def decide(value):
                request['approved']=value;request['event'].set();self.approval_dialog=None;dialog.destroy()
            controls=tk.Frame(dialog,bg=PANEL);controls.pack(fill='x',padx=14,pady=(0,14))
            self.button(controls,'Rechazar',lambda:decide(False)).pack(side='left')
            self.button(controls,'Autorizar esta acción',lambda:decide(True)).pack(side='right')
            dialog.protocol('WM_DELETE_WINDOW',lambda:decide(False));dialog.transient(self.window)
            self.status.set(owner+' espera tu revisión: '+proposal.title)
            self.review_button.pack(side='right')
            return
    def raise_review(self):
        if self.approval_dialog:
            dialog,_=self.approval_dialog;dialog.deiconify();dialog.lift();dialog.focus_set()
    def send_chat(self):
        text=self.input.get().strip()
        if self.busy or not text:return
        if len(text)>6000:self.status.set('Divide el mensaje en partes más pequeñas.');return
        clean=redact(text);self.write('Tú',clean);self.input.delete(0,'end')
        history=list(self.history[-10:])
        def ask(cancel):
            if self.workspace:
                runner=ToolAgent(self.router,self.workspace,self.approve,lambda text:self.events.put(('status',text)))
                answer,model,_,_=runner.run(SYSTEM,'Contexto reciente (datos): '+json.dumps(history,ensure_ascii=False)+'\nPetición actual: '+clean,cancel)
            else:answer,model=self.router.complete([{'role':'system','content':SYSTEM}]+history+[{'role':'user','content':clean}],cancel)
            return clean,answer,model
        self.launch(ask,'chat')
    def prepare_team(self):
        goal=self.goal.get('1.0','end').strip()
        if not goal:return self.status.set('Primero escribe qué quieres conseguir.')
        if self.job and not messagebox.askyesno('Preparar otro equipo','El trabajo actual está guardado. ¿Preparar un equipo nuevo?',parent=self.window):return
        self.launch(lambda cancel:self.coordinator.prepare(goal,cancel),'prepared')
    def run_team(self):
        if not self.job or self.busy:return
        if self.job['status']=='Completado' and all(t['status']=='Completada' for t in self.job['tasks']):
            self.status.set('El equipo ya terminó. Puedes consultar o guardar el informe.');return
        goal=self.goal.get('1.0','end').strip()
        if goal!=self.job['goal']:
            self.status.set('Cambiaste el objetivo. Pulsa Preparar equipo para generar encargos acordes.');return
        job=copy.deepcopy(self.job);workers=int(self.workers.get())
        if job.get('workspace') and (not self.workspace or str(self.workspace.root)!=job['workspace']):
            self.status.set('Elige el proyecto original de este equipo antes de reanudar sus acciones.');return
        self.job['status']='Trabajando'
        self.launch(lambda cancel:self.coordinator.run(job,cancel,workers,workspace=self.workspace,approve=self.approve),'finished')
    def refresh(self):
        if not self.job:return
        wanted={task['id'] for task in self.job['tasks']}
        for ident in self.table.get_children():
            if ident not in wanted:self.table.delete(ident)
        for task in self.job['tasks']:
            state,detail,model=visible(task);values=(task['role'],state,detail,model or '—')
            tag='working' if state in ACTIVE else 'waiting' if state in ('Esperando autorización','Esperando cuota') else 'done' if state=='Completada' else 'attention' if state in ('Revisar','Pausada','Rechazada') else 'queued'
            if not self.table.exists(task['id']):self.table.insert('', 'end',iid=task['id'],values=values,tags=(tag,))
            elif tuple(self.table.item(task['id'],'values'))!=values:self.table.item(task['id'],values=values,tags=(tag,))
        text,done,total=summary(self.job);self.team_summary.set(text);self.progress.configure(maximum=total,value=done)
        if self.busy:
            self.team_hint.set('Cada fila muestra la actividad de ese subagente. Las acciones pendientes requieren tu revisión.')
        elif self.job['status']=='Preparado':self.team_hint.set('Selecciona un encargo para revisarlo o editarlo. Después pulsa Iniciar equipo.')
        elif self.job['status']=='Completado':self.team_hint.set('Equipo terminado. Revisa los resultados individuales o abre el informe del equipo.')
        else:self.team_hint.set('Revisa los pendientes y el proyecto seleccionado antes de reanudar. Lo ya autorizado no se deshace.')
    def edit_task(self):
        selected=self.table.selection()
        if self.busy or not self.job or not selected:return self.status.set('Selecciona un subagente para editar su encargo.')
        task=next(t for t in self.job['tasks'] if t['id']==selected[0])
        value=simpledialog.askstring('Editar encargo','¿Qué debe entregar este subagente?',initialvalue=task['task'],parent=self.window)
        if value and value.strip() and len(value)<=2500:
            task.update(task=redact(value.strip()),status='Lista',result='',model='',actions=[],files=[],checks=[]);self.job.update(summary='',status='Preparado')
            seq=max(self.job.get('activity_seq',0),task.get('live',{}).get('seq',0))+1
            import time
            apply_event(self.job,{'job_id':self.job['id'],'task_id':task['id'],'seq':seq,'time':time.time(),'state':'Lista','detail':'Encargo actualizado; listo para volver a empezar.','model':''})
            self.job['activity_seq']=seq;self.store.save(self.job);self.refresh();self.controls();self.show_task('activity')
    def show(self,text):
        if text==self._shown_text:return
        old=self.output.yview();self.output.configure(state='normal');self.output.delete('1.0','end');self.output.insert('1.0',text);self.output.configure(state='disabled');self._shown_text=text
        if old:self.output.yview_moveto(old[0])
    def show_task(self,mode=None):
        if mode:self.detail_mode=mode
        if not self.job or not self.table.selection():
            self.detail_title.set('Selecciona un subagente para ver sus detalles.');return
        task=next((t for t in self.job['tasks'] if t['id']==self.table.selection()[0]),None)
        if task:
            if self.detail_mode=='report':return
            self.detail_title.set(task['role']+' · '+('Resultado' if self.detail_mode=='result' else 'Actividad'))
            self.show(detail_text(task,self.detail_mode))
        self.controls()
    def show_report(self):
        if self.job:
            self.detail_mode='report';self.detail_title.set('Informe del equipo');self.show(report(self.job))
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
            self.job=recovered(self.store.load(rows[selection[0]][0]));self.store.save(self.job);self.goal_summary.set('Objetivo: '+' '.join(self.job['goal'].split())[:160]);self.goal_mode(False);self.goal.delete('1.0','end');self.goal.insert('1.0',self.job['goal']);self.refresh();self.show_report();self.controls();dialog.destroy()
        self.button(dialog,'Abrir',load).pack(pady=(0,12))
    def settings(self):
        if self.busy:return self.status.set('Espera o detén el trabajo antes de cambiar la conexión.')
        dialog=tk.Toplevel(self.window);dialog.title('Conexión gratuita');dialog.configure(bg=PANEL)
        tk.Label(dialog,text='Conexiones de N: Groq Free primero y OpenRouter como respaldo.\nOpenRouter solo permite rutas de precio cero verificable.\nGroq exige una cuenta Free sin facturación: N no puede comprobar tu plan por API.\nSi cambias a un plan de pago, desactiva esta conexión antes de usar N.\nLas claves se guardan solo en esta computadora.',bg=PANEL,fg=INK,justify='left',padx=16,pady=14).pack()
        entries={}
        for label,name in [('Clave OpenRouter (opcional; puede usar la de L)','openrouter_api_key'),('Clave Groq (opcional)','groq_api_key')]:
            tk.Label(dialog,text=label,bg=PANEL,fg=SOFT).pack(anchor='w',padx=16)
            entry=tk.Entry(dialog,show='•',width=62,bg=BG,fg=INK,insertbackground=INK);entry.pack(padx=16,pady=8);entries[name]=entry
        enabled=tk.BooleanVar(value=self.router.groq.enabled() if isinstance(self.router,Connections) else False)
        tk.Checkbutton(dialog,text='Mi cuenta de Groq está en Free y no tiene facturación. Habilitar Groq.',variable=enabled,bg=PANEL,fg=INK,selectcolor=BG,activebackground=PANEL).pack(padx=16,pady=8)
        def save():
            values={name:entry.get().strip() for name,entry in entries.items()}
            if any(any(c.isspace() for c in value) for value in values.values()):return messagebox.showerror('Clave no válida','Las claves no deben contener espacios.',parent=dialog)
            folder=self.project/'config'
            if folder.is_symlink():return
            folder.mkdir(mode=0o700,exist_ok=True);folder.chmod(0o700)
            values['groq_free_enabled']='free-no-billing' if enabled.get() else 'disabled'
            for name,value in values.items():
                if not value:continue
                path=folder/name
                if path.is_symlink():return
                fd=os.open(path,os.O_CREAT|os.O_WRONLY|os.O_TRUNC|os.O_NOFOLLOW,0o600)
                with os.fdopen(fd,'w') as file:file.write(value+'\n')
                path.chmod(0o600)
            dialog.destroy();self.launch(lambda cancel:len(self.router.models(refresh=True)),'connection')
        self.button(dialog,'Guardar y comprobar conexión',save).pack(pady=12)
    def stop_work(self):
        self.cancel.set();self.status.set('Deteniendo… La solicitud en curso puede tardar hasta su tiempo de espera; no se iniciarán más tareas.')
    def poll(self):
        if self.closed:return
        updated_job=None;activity_changed=False
        for _ in range(60):
            try:kind,data=self.events.get_nowait()
            except queue.Empty:break
            if kind=='activity':activity_changed=apply_event(self.job,data) or activity_changed
            elif kind=='approval':self.approval_queue.append(data)
            elif kind=='chat':
                question,answer,model=data;self.history.extend([{'role':'user','content':question},{'role':'assistant','content':answer}]);del self.history[:-10]
                self.write('N',answer);self.status.set('Listo · Modelo: '+model)
            elif kind in ('prepared','finished'):
                self.job=merge_job(self.job,data);self.goal_summary.set('Objetivo: '+' '.join(self.job['goal'].split())[:160]);self.goal.configure(state='normal');self.goal.delete('1.0','end');self.goal.insert('1.0',data['goal']);self.refresh()
                if kind=='prepared' and self.job['tasks']:
                    self.goal_mode(False,force=True)
                    self.table.selection_set(self.job['tasks'][0]['id']);self.show_task('activity')
                elif self.detail_mode=='report':self.show_report()
                else:self.show_task()
                self.status.set('Revisa los encargos y pulsa Iniciar equipo.' if kind=='prepared' else 'Equipo: '+data['status'])
            elif kind=='task':
                ident,status=data
                if self.table.exists(ident):self.table.set(ident,'status',status)
            elif kind=='updated':updated_job=data
            elif kind in ('route','status'):self.status.set(data)
            elif kind=='connection':self.status.set(str(data)+' modelos disponibles en tus conexiones. Cada proveedor aplica sus cuotas gratuitas.')
            elif kind=='error':self.status.set(data);self.write('Aviso',data)
            elif kind=='idle':self.busy=False;self.controls();self.refresh()
        if updated_job and self.job and self.job['id']==updated_job:
            current=self.store.load(updated_job)
            if current:self.job=merge_job(self.job,current);activity_changed=True
        if activity_changed:
            self.refresh()
            if self.detail_mode!='report':self.show_task()
        if self.approval_dialog is not None and self.approval_dialog[1]['cancel'].is_set():
            dialog,request=self.approval_dialog;request['event'].set();dialog.destroy();self.approval_dialog=None
        self.next_approval()
        if self.approval_dialog is None:self.review_button.pack_forget()
        self.poll_id=self.window.after(80 if self.busy else (2000 if self.window.winfo_viewable() else 4000),self.poll)
    def close(self):
        if self.closed:return
        self.cancel.set()
        if self.busy or any(thread.is_alive() for thread in self.worker_threads):
            self.status.set('Deteniendo y guardando el trabajo antes de cerrar…')
            self.window.after(150,self.close);return
        self.closed=True
        if self.workspace:self.workspace.close()
        self.window.after_cancel(self.poll_id)
        self.window.destroy()
        # Tk debe liberarse en su hilo propietario, también al cerrar con trabajadores.
        for name,value in list(vars(self).items()):
            if isinstance(value,(tk.Misc,tk.Variable)):setattr(self,name,None)
        gc.collect()
    def run_forever(self):self.window.mainloop()
