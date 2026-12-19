"""Interfaz Tk ligera: ninguna llamada de red se realiza en el hilo de la ventana."""
import copy,gc,json,os,queue,threading,time,tkinter as tk
from datetime import datetime
from tkinter import ttk,messagebox,simpledialog,filedialog
from pathlib import Path
from n_core.providers import Connections
from n_core.router import Router,Unavailable,Cancelled,redact
from n_core.store import Store
from n_core.guide import GUIDE,EXAMPLE
from n_core.improvement import Improvement
from n_core.self_review import SelfReview
from n_core.idle_review import IdleReview,IDLE_SECONDS
from n_core.continuity import pending_wait,due,cancel_wait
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
        self.detail_mode='activity';self._shown_text=None;self.help_window=None;self.restart_required=False;self.auto_start_improvement=False;self.self_improvement_id=None;self.auto_verify_improvement=False
        self.busy=False;self.cancel=threading.Event();self.job=None;self.history=[];self.closed=False
        self.review_schedule=IdleReview(root);self.last_activity=time.monotonic();self.background_review=False;self.background_cancel=threading.Event();self.background_thread=None;self.installing_review=False;self.relaunch=False;self.closing_requested=False;self.background_restart=False;self.foreground_queued=False
        self.window=tk.Tk();self.window.title('N · Coordinador de agentes');self.window.geometry('1280x850');self.window.minsize(820,600)
        self.window.configure(bg=BG);self.window.protocol('WM_DELETE_WINDOW',self.user_close)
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
        tk.Label(head,text='ASISTENTE COORDINADOR\nIA GRATUITA EN LÍNEA O LOCAL · ARCHIVOS · CÓDIGO',justify='left',bg=BG,fg=SOFT,font=('DejaVu Sans',11)).pack(side='left')
        project_bar=tk.Frame(self.window,bg=BG);self.project_bar=project_bar;project_bar.pack(fill='x',padx=20,pady=(0,8))
        self.button(project_bar,'Ajustes',self.settings).pack(side='right')
        self.help_button=self.button(project_bar,'Cómo usar N',self.show_help);self.help_button.pack(side='right',padx=(0,8))
        self.window.bind('<F1>',lambda event:self.show_help())
        self.button(project_bar,'Elegir proyecto…',self.choose_project).pack(side='left')
        self.project_label=tk.StringVar(value='Sin proyecto · conversación y análisis, sin herramientas de archivos')
        tk.Label(project_bar,textvariable=self.project_label,bg=BG,fg=SOFT,anchor='w',wraplength=480).pack(side='left',padx=12)
        self.body=tk.Frame(self.window,bg=BG);self.body.pack(fill='both',expand=True,padx=20)
        self.build_core()
        self.tabs=ttk.Notebook(self.body);self.tabs.pack(fill='both',expand=True)
        chat=tk.Frame(self.tabs,bg=PANEL);team=tk.Frame(self.tabs,bg=PANEL);self.tabs.add(chat,text='Conversación');self.tabs.add(team,text='Equipo de agentes')
        self.chat=self.text(chat);self.chat.pack(fill='both',expand=True,padx=12,pady=12);self.chat.configure(state='disabled')
        self.write('N','Hola, Razz. Elige un proyecto para trabajar con archivos y código. En Conversación revisarás los cambios antes de ejecutarlos. En Equipo de agentes puedes usar Autónomo para aplicar solo los archivos y pruebas de sus encargos. La guía está en Cómo usar N o F1.')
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
        self.autonomous=tk.BooleanVar(value=True)
        self.auto_control=tk.Checkbutton(team,text='Autónomo: aplicar cambios y pruebas de los archivos de este equipo',command=self.autonomy_changed,variable=self.autonomous,bg=PANEL,fg=INK,selectcolor=BG,activebackground=PANEL)
        self.auto_control.pack(anchor='w',padx=12,pady=(0,4))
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
        self.status=tk.StringVar(value='Listo · '+self.mode_description())
        tk.Label(foot,textvariable=self.status,bg=BG,fg=ACCENT,anchor='w',wraplength=840).pack(side='left',fill='x',expand=True)
        self.stop=self.button(foot,'Detener',self.stop_work);self.stop.pack(side='right')
        review_bar=tk.Frame(self.window,bg=BG);review_bar.pack(side='bottom',fill='x',padx=20,pady=(0,4))
        self.review_status=tk.StringVar(value='Automejora: en espera')
        tk.Label(review_bar,textvariable=self.review_status,bg=BG,fg=SOFT,anchor='w',wraplength=900).pack(side='left',fill='x',expand=True)
        self.review_stop=self.button(review_bar,'Pausar revisión',self.stop_background_review);self.review_stop.pack(side='right')
        self.controls();self.input.focus_set();self.poll_id=self.window.after(80,self.poll)
        self._compact=None;self._core_hidden=None;self.window.bind('<Configure>',self.responsive)
        self.window.bind_all('<KeyPress>',self.note_activity,add='+');self.window.bind_all('<ButtonPress>',self.note_activity,add='+');self.window.bind_all('<MouseWheel>',self.note_activity,add='+')
        restored=self.restore_desktop()
        if not self.demo and not restored:self.window.after_idle(self.resume_saved_wait)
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
        self.mode_label=tk.StringVar(value=self.mode_description())
        tk.Label(self.core_frame,textvariable=self.mode_label,bg=BG,fg=SOFT,font=('DejaVu Sans Mono',8),wraplength=220).pack(side='bottom',pady=18)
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
        self.review_stop.configure(state='normal' if self.background_review else 'disabled')
        state='disabled' if self.busy or self.restart_required else 'normal'
        for button in (self.send,self.prepare,self.recent):button.configure(state=state)
        selected=bool(self.table.selection())
        self.edit.configure(state='normal' if not self.busy and selected else 'disabled')
        pending=bool(self.job and any(t['status']!='Completada' for t in self.job['tasks']))
        can_run=bool(self.job and (pending or self.job['status']!='Completado'))
        label='2. Iniciar equipo' if not self.job or self.job['status']=='Preparado' else ('Equipo terminado' if self.job['status']=='Completado' else 'Reanudar pendientes' if pending else 'Reintentar revisión')
        self.run.configure(state='normal' if not self.busy and not self.restart_required and can_run else 'disabled',text=label)
        self.auto_control.configure(state=state)
        self.goal.configure(state=state);self.parallel.configure(state='disabled' if self.busy else 'readonly')
        waiting=pending_wait(self.job)
        self.stop.configure(state='normal' if self.busy or waiting else 'disabled',text='Cancelar espera' if waiting and not self.busy else 'Detener equipo' if self.busy and self.job and self.job['status']=='Trabajando' else 'Detener')
    def schedule_poll(self,delay):
        if self.closed:return
        if self.poll_id:
            try:self.window.after_cancel(self.poll_id)
            except tk.TclError:pass
        self.poll_id=self.window.after(delay,self.poll)
    def launch(self,fn,kind):
        if self.restart_required:return self.status.set('Cierra y vuelve a abrir N para activar la mejora aplicada.')
        if self.busy:return
        self.last_activity=time.monotonic();self.busy=True;self.cancel=threading.Event();cancel=self.cancel;self.controls();self.status.set('Trabajando… Puedes detener la solicitud.')
        def work():
            try:self.events.put((kind,fn(cancel)))
            except Cancelled as error:self.events.put(('error','Trabajo detenido. Los cambios aprobados no se deshacen.\n'+getattr(error,'verified_report','')))
            except (Unavailable,ValueError,ToolError) as error:self.events.put(('error',str(error)+'\n'+getattr(error,'verified_report','')))
            except Exception:self.events.put(('error','No se pudo completar la operación. Revisa la conexión y vuelve a intentar.'))
            finally:self.events.put(('idle',None))
        thread=threading.Thread(target=work,name='n-work',daemon=True)
        self.worker_threads=[t for t in self.worker_threads if t.is_alive()]+[thread];thread.start()
        self.schedule_poll(20)
    def choose_project(self):
        if self.busy:return self.status.set('Detén o termina el trabajo antes de cambiar de proyecto.')
        path=filedialog.askdirectory(title='Proyecto autorizado para N y sus subagentes',parent=self.window)
        if not path:return
        if not messagebox.askyesno('Compartir este proyecto',
                'N y sus subagentes podrán leer el texto permitido de esta carpeta con la IA elegida. En modo en línea ese texto puede enviarse a tus modelos gratuitos; en Local se procesa con Ollama.\n\n'+path+'\n\nEn el equipo autónomo se aplican solo los archivos y comprobaciones declarados en sus encargos. Desmarca Autónomo si prefieres revisar cada acción. En conversación las acciones requieren revisión individual. ¿Elegir este proyecto?',parent=self.window):return
        try:workspace=Workspace(path,self.project)
        except (ToolError,OSError,ValueError) as error:return self.status.set(str(error))
        self.cancel_waiting()
        if self.workspace:self.workspace.close()
        self.workspace=workspace;self.self_improvement_id=None;self.auto_start_improvement=False;self.auto_verify_improvement=False;self.project_label.set('Proyecto: '+str(workspace.root))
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
            owner_task=next((task for task in self.job.get('tasks',[]) if task['id']==getattr(proposal,'agent_id','')),None) if self.job else None
            if owner_task:owner=self.task_label(owner_task)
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
        if self.restart_required:return self.status.set('Cierra y vuelve a abrir N para activar la mejora aplicada.')
        text=self.input.get().strip()
        if self.busy or not text:return
        if len(text)>6000:self.status.set('Divide el mensaje en partes más pequeñas.');return
        clean=redact(text);self.write('Tú',clean);self.input.delete(0,'end')
        history=list(self.history[-10:])
        def ask(cancel):
            if self.workspace or isinstance(self.router,Connections) and self.router.web.enabled():
                runner=ToolAgent(self.router,self.workspace,self.approve,lambda text:self.events.put(('status',text)))
                answer,model,_,_=runner.run(SYSTEM,'Contexto reciente (datos): '+json.dumps(history,ensure_ascii=False)+'\nPetición actual: '+clean,cancel)
            else:answer,model=self.router.complete([{'role':'system','content':SYSTEM}]+history+[{'role':'user','content':clean}],cancel)
            return clean,answer,model
        self.launch(ask,'chat')
    def prepare_team(self):
        goal=self.goal.get('1.0','end').strip()
        if not goal:return self.status.set('Primero escribe qué quieres conseguir.')
        if self.job and not messagebox.askyesno('Preparar otro equipo','El trabajo actual está guardado. ¿Preparar un equipo nuevo?',parent=self.window):return
        self.cancel_waiting()
        self.launch(lambda cancel:self.coordinator.prepare(goal,cancel,focused=True) if self.self_improvement_id else self.coordinator.prepare(goal,cancel),'prepared')
    def run_team(self):
        self.foreground_queued=False
        if not self.job or self.busy:return
        if self.job['status']=='Completado' and all(t['status']=='Completada' for t in self.job['tasks']):
            self.status.set('El equipo ya terminó. Puedes consultar o guardar el informe.');return
        goal=self.goal.get('1.0','end').strip()
        if goal!=self.job['goal']:
            self.status.set('Cambiaste el objetivo. Pulsa Preparar equipo para generar encargos acordes.');return
        job=copy.deepcopy(self.job);job['autonomous']=bool(self.autonomous.get());workers=int(self.workers.get())
        if job.get('workspace') and (not self.workspace or str(self.workspace.root)!=job['workspace']):
            self.status.set('Elige el proyecto original de este equipo antes de reanudar sus acciones.');return
        self.job['status']='Trabajando'
        self.launch(lambda cancel:self.coordinator.run(job,cancel,workers,workspace=self.workspace,approve=self.approve),'finished')
    def task_label(self,task):
        role=task['role'];tasks=self.job.get('tasks',[]) if self.job else []
        if sum(row['role']==role for row in tasks)>1:
            index=next((n for n,row in enumerate(tasks,1) if row['id']==task['id']),1)
            return str(index)+'. '+(Path(task['files'][0]).name if task.get('files') else role)
        return role
    def refresh(self):
        if not self.job:return
        wanted={task['id'] for task in self.job['tasks']}
        for ident in self.table.get_children():
            if ident not in wanted:self.table.delete(ident)
        for task in self.job['tasks']:
            state,detail,model=visible(task);values=(self.task_label(task),state,detail,model or '—')
            tag='working' if state in ACTIVE else 'waiting' if state in ('Esperando autorización','Esperando cuota') else 'done' if state=='Completada' else 'attention' if state in ('Revisar','Pausada','Rechazada') else 'queued'
            if not self.table.exists(task['id']):self.table.insert('', 'end',iid=task['id'],values=values,tags=(tag,))
            elif tuple(self.table.item(task['id'],'values'))!=values:self.table.item(task['id'],values=values,tags=(tag,))
        text,done,total=summary(self.job);self.team_summary.set(text);self.progress.configure(maximum=total,value=done)
        if self.busy:
            self.team_hint.set('Autónomo: solo archivos y pruebas declarados. Puedes detener el equipo.' if self.job.get('autonomous') is True else 'Cada fila muestra la actividad de ese subagente. Las acciones pendientes requieren tu revisión.')
        elif self.job['status']=='Preparado':self.team_hint.set('Selecciona un encargo para revisarlo o editarlo. Después pulsa Iniciar equipo.')
        elif self.job['status']=='Completado':self.team_hint.set('Equipo terminado. Revisa los resultados individuales o abre el informe del equipo.')
        elif pending_wait(self.job):self.team_hint.set('N retomará los pendientes automáticamente el '+datetime.fromtimestamp(self.job['next_retry_at']).astimezone().strftime('%d/%m %H:%M')+'. Puedes cancelar la espera.')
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
            self.detail_title.set(self.task_label(task)+' · '+('Resultado' if self.detail_mode=='result' else 'Actividad'))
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
            self.cancel_waiting();self.job=recovered(self.store.load(rows[selection[0]][0]));self.autonomous.set(self.job.get('autonomous') is True);self.store.save(self.job);self.goal_summary.set('Objetivo: '+' '.join(self.job['goal'].split())[:160]);self.goal_mode(False);self.goal.delete('1.0','end');self.goal.insert('1.0',self.job['goal']);self.refresh();self.show_report();self.controls();dialog.destroy()
        self.button(dialog,'Abrir',load).pack(pady=(0,12))
    def show_help(self):
        if self.help_window is not None and self.help_window.winfo_exists():
            self.help_window.deiconify();self.help_window.lift();return self.help_window
        dialog=tk.Toplevel(self.window);self.help_window=dialog
        dialog.title('Cómo usar N');dialog.configure(bg=PANEL);dialog.geometry('760x640');dialog.minsize(520,400);dialog.transient(self.window)
        tk.Label(dialog,text='CÓMO USAR N · F1',bg=PANEL,fg=ACCENT,font=('DejaVu Sans Mono',14,'bold')).pack(anchor='w',padx=16,pady=(14,8))
        footer=tk.Frame(dialog,bg=PANEL);footer.pack(side='bottom',fill='x',padx=16,pady=(4,10))
        frame=tk.Frame(dialog,bg=PANEL);frame.pack(fill='both',expand=True,padx=16,pady=8)
        scroll=tk.Scrollbar(frame);scroll.pack(side='right',fill='y')
        text=self.text(frame);text.pack(fill='both',expand=True);text.insert('1.0',GUIDE);text.configure(state='disabled',yscrollcommand=scroll.set);scroll.configure(command=text.yview)
        buttons=tk.Frame(footer,bg=PANEL);buttons.pack(fill='x',pady=(0,6))
        hint=tk.StringVar(value='La guía funciona sin conexión. Copiar el ejemplo no ejecuta tareas.')
        tk.Label(footer,textvariable=hint,bg=PANEL,fg=SOFT,wraplength=460).pack(fill='x',pady=6)
        def close():
            self.help_window=None;dialog.destroy()
        def copy_example():
            dialog.clipboard_clear();dialog.clipboard_append(EXAMPLE);hint.set('Ejemplo copiado. Pégalo en el objetivo cuando quieras preparar un equipo.')
        def team():
            self.tabs.select(1);close();self.window.lift()
        self.button(buttons,'Copiar ejemplo',copy_example).pack(side='left')
        self.button(buttons,'Ir al equipo',team).pack(side='left',padx=8)
        self.button(buttons,'Cerrar',close).pack(side='right')
        self.button(footer,'Mejorar N y ver aprendizaje',self.improvement_panel).pack(anchor='w',pady=(4,0))
        dialog.protocol('WM_DELETE_WINDOW',close);dialog.bind('<Escape>',lambda event:close())
        return dialog
    def note_activity(self,event=None):
        self.last_activity=time.monotonic()
        if self.installing_review:self.background_cancel.set()
        if self.background_restart and self.restart_required:
            self.restart_required=False;self.controls()
    def review_draft(self):
        goal=self.goal.get('1.0','end').strip()
        return bool(self.input.get().strip() or goal and (not self.job or goal!=self.job['goal']))
    def review_idle(self):
        return not (self.busy or self.foreground_queued or self.review_draft() or self.approval_dialog or self.approval_queue or any(isinstance(w,tk.Toplevel) for w in self.window.winfo_children())) and time.monotonic()-self.last_activity>=IDLE_SECONDS
    def start_background_worker(self,activate=False):
        if self.background_review:return
        self.background_review=True;self.installing_review=activate;self.background_cancel=threading.Event();token=self.background_cancel
        self.review_status.set('Automejora: instalando con respaldo' if activate else 'Automejora: preparando en una copia, puedes seguir trabajando')
        def emit(kind,data):self.events.put(('background_progress',(kind,data)))
        def work():
            try:
                router=self.router.background(emit=lambda text:emit('route',text))
                engine=SelfReview(self.project,router,emit,low_priority=True)
                result=self.review_schedule.execute(engine,token,defer_apply=not activate)
                self.events.put(('background_review',result))
            except Exception as error:
                self.review_schedule.finish(error=error);self.events.put(('background_review',{'review':None,'error':str(error),'error_type':type(error).__name__}))
            finally:self.events.put(('background_idle',None))
        self.background_thread=threading.Thread(target=work,name='n-maintenance',daemon=True);self.background_thread.start();self.controls()
        self.schedule_poll(20)
    def stop_background_review(self):
        if self.background_review:self.background_cancel.set();self.review_status.set('Automejora: pausando; tu conversación y tareas continúan')
    def tick_background_review(self):
        if self.demo or self.closed or self.closing_requested or self.background_review:return
        if self.background_restart:
            if self.review_idle():
                self.restart_required=True;self.window.after_idle(self.restart_after_review)
            return
        if self.restart_required or not self.review_schedule.enabled:return
        if not self.review_idle():return
        if self.job and self.job.get('status') in ('Trabajando','Preparado','Esperando cuota'):return
        ready=self.review_schedule.state.get('ready_id')
        if not ready and self.review_schedule.clock()<self.review_schedule.state['next_at']:return
        try:mode=self.router.mode()
        except Unavailable:return
        if mode!='online':return
        if ready:
            self.review_schedule.state['cycle_id']=ready;self.start_background_worker(activate=True);return
        if self.review_schedule.due(time.monotonic()-self.last_activity,True,mode) and self.review_schedule.claim():self.start_background_worker()
    def set_background_review(self,value):
        self.review_schedule.set_enabled(value)
        if not value and self.background_review:self.background_cancel.set()
    def save_desktop(self):
        if self.job:self.store.save(self.job)
        self.review_schedule.save_desktop({'input':self.input.get()[:6000],'goal':self.goal.get('1.0','end').strip()[:6000],'chat':self.chat.get('1.0','end')[-100000:],'history':[{'role':row.get('role','user'),'content':str(row.get('content',''))[:10000]} for row in self.history[-10:] if isinstance(row,dict)],'job_id':self.job.get('id') if self.job else None,'workspace':str(self.workspace.root) if self.workspace else None,'workspace_identity':[os.fstat(self.workspace.fd).st_dev,os.fstat(self.workspace.fd).st_ino] if self.workspace else None,'tab':self.tabs.index(self.tabs.select())})
    def restore_desktop(self):
        snapshot=self.review_schedule.take_desktop()
        if not snapshot:return False
        # Los textos se restauran incluso si la carpeta o el trabajo ya no existen.
        self.input.insert(0,str(snapshot.get('input',''))[:6000]);self.goal.delete('1.0','end');self.goal.insert('1.0',str(snapshot.get('goal',''))[:6000])
        history=snapshot.get('history',[]);self.history=history[-10:] if isinstance(history,list) else []
        if isinstance(snapshot.get('chat'),str):
            self.chat.configure(state='normal');self.chat.delete('1.0','end');self.chat.insert('1.0',snapshot['chat'][-100000:]);self.chat.configure(state='disabled')
        if snapshot.get('job_id'):
            job=self.store.load(snapshot['job_id'])
            if job:self.job=recovered(job)
        if snapshot.get('workspace'):
            try:
                workspace=Workspace(snapshot['workspace'],self.project);info=os.fstat(workspace.fd)
                if snapshot.get('workspace_identity')!=[info.st_dev,info.st_ino]:workspace.close();raise ToolError('La carpeta del proyecto cambió.')
                self.workspace=workspace;self.project_label.set('Proyecto: '+str(workspace.root))
            except (ToolError,OSError):self.status.set('Textos recuperados. Vuelve a elegir el proyecto antes de continuar.')
        self.tabs.select(1 if snapshot.get('tab')==1 else 0);self.refresh();self.controls();return True
    def restart_after_review(self):
        if self.closing_requested or self.closed:return
        if self.background_restart and not self.review_idle():self.restart_required=False;self.controls();return
        if self.busy or any(t.is_alive() for t in self.worker_threads) or self.background_thread and self.background_thread.is_alive():self.window.after(100,self.restart_after_review);return
        self.save_desktop();self.relaunch=True;self.close()
    def user_close(self):
        self.closing_requested=True;self.relaunch=False;self.close()
    def improvement_panel(self):
        if self.busy:return self.status.set('Termina o detén el trabajo antes de preparar una mejora de N.')
        manager=Improvement(self.project);session=manager.find(self.workspace.root if self.workspace else None)
        dialog=tk.Toplevel(self.window);dialog.title('Mejorar N');dialog.configure(bg=PANEL)
        tk.Label(dialog,text='MEJORAR N CON PRUEBAS',bg=PANEL,fg=ACCENT,font=('DejaVu Sans Mono',13,'bold')).pack(anchor='w',padx=16,pady=12)
        automatic=tk.BooleanVar(value=self.review_schedule.enabled)
        tk.Checkbutton(dialog,text='Revisarme automáticamente cuando esté libre',variable=automatic,command=lambda:self.set_background_review(automatic.get()),bg=PANEL,fg=INK,selectcolor=BG,activebackground=PANEL).pack(anchor='w',padx=16,pady=4)
        tk.Label(dialog,text='Tras 5 minutos sin actividad en N; un ciclo nuevo cada 24 horas.\nPuedes conversar y trabajar mientras prepara la mejora. Instalación y reinicio esperan al reposo.',justify='left',bg=PANEL,fg=SOFT).pack(anchor='w',padx=16,pady=(0,8))
        facts=self.store.lesson_summary()
        tk.Label(dialog,text='Aprendizaje verificado: '+str(facts['verified_jobs'])+' trabajos, '+str(facts['checks'])+' comprobaciones aprobadas.\nN conserva métricas de los resultados y las usa como contexto en ese proyecto.\nNo entrena el modelo ni cambia sus permisos.\n\nLas mejoras de código se preparan en una copia sin claves ni datos privados.\nAntes de aplicarlas, N ejecuta las pruebas originales y las de la copia\nen aislamiento. Podrás revisar los cambios y aplicarlos con respaldo.'+('\n\nPatrones aprendidos:\n'+'\n'.join('• '+line for line in facts.get('lessons',[])) if facts.get('lessons') else ''),justify='left',bg=PANEL,fg=INK,wraplength=650).pack(anchor='w',padx=16,pady=8)
        def autonomous_review(resume=None):
            if self.busy:return
            draft=self.goal.get('1.0','end').strip()
            if draft:self.store.export('# Borrador antes de la revisión autónoma\n\n'+draft)
            if self.job:self.store.save(self.job)
            self.cancel_waiting();self.self_improvement_id=None;self.auto_start_improvement=False;self.auto_verify_improvement=False
            dialog.destroy()
            if self.help_window is not None:self.help_window.destroy();self.help_window=None
            engine=SelfReview(self.project,self.router,lambda *event:self.events.put(event))
            self.launch(lambda token:engine.run(resume or engine.create(apply=True),token),'self_review')
        self.button(dialog,'Detectar y completar una mejora con respaldo',autonomous_review).pack(anchor='w',padx=16,pady=8)
        tk.Label(dialog,text='Un ciclo por pulsación: N elige un fallo, demuestra que existe y lo corrige.\nAplica solo si la prueba protegida y las originales aprueban; guarda respaldo.\nSe limita a texto, actividad y métricas, sin tocar permisos ni conexiones.',justify='left',bg=PANEL,fg=SOFT).pack(anchor='w',padx=16,pady=(0,8))
        pending=SelfReview(self.project,self.router).pending()
        if pending:self.button(dialog,'Reanudar revisión autónoma pendiente',lambda:autonomous_review(pending['id'])).pack(anchor='w',padx=16,pady=4)
        tk.Label(dialog,text='¿Qué quieres que mejore? Una mejora pequeña por vez reduce consumo y errores.',bg=PANEL,fg=SOFT).pack(anchor='w',padx=16,pady=(8,0))
        request=self.text(dialog,height=3,width=70);request.pack(fill='x',padx=16,pady=8)
        request.insert('1.0','Encuentra y corrige un caso límite real en un módulo pequeño de N; añade una prueba que lo reproduzca. Si no encuentras un fallo fundamentado, informa el pendiente sin inventar una mejora.')
        def create():
            if self.busy:return
            requested=request.get('1.0','end').strip()
            if not requested or len(requested)>2500:return self.status.set('Describe una mejora concreta en menos de 2500 caracteres.')
            try:
                made=manager.create()
                draft=self.goal.get('1.0','end').strip()
                if draft:self.store.export('# Borrador anterior a la mejora de N\n\n'+draft)
                self.cancel_waiting()
                if self.job:self.store.save(self.job)
                workspace=Workspace(made['workspace'],self.project)
                if self.workspace:self.workspace.close()
                self.workspace=workspace;self.project_label.set('Mejora de N en copia: '+made['workspace']);self.job=None;self.table.delete(*self.table.get_children());self.history.clear()
                modules=', '.join(str(path.relative_to(Path(made['workspace']))) for path in sorted((Path(made['workspace'])/'n_core').glob('*.py')))
                goal='AUTOMEJORA PEQUEÑA DE N. Petición: '+requested+'\nPrepara un solo encargo, máximo dos archivos: un módulo y una prueba nueva. Lee el código antes de cambiarlo; usa read_symbol para funciones si basta. Conserva interfaces, límites, autorizaciones, credenciales, permisos y selección explícita local/en línea. No modifiques pruebas existentes ni debilites comprobaciones. No instales dependencias. Se verificarán las pruebas originales como referencia protegida y las de la copia antes de revisar y aplicar. Módulos disponibles: '+modules
                self.goal.configure(state='normal');self.goal.delete('1.0','end');self.goal.insert('1.0',goal);self.goal_mode(True);self.controls();self.tabs.select(1);dialog.destroy()
                if self.help_window is not None:self.help_window.destroy();self.help_window=None
                self.workers.set('1');self.self_improvement_id=made['id'];self.auto_start_improvement=bool(self.autonomous.get());self.status.set('Copia lista; preparando la mejora. El trabajo anterior está guardado.');self.prepare_team()
            except (ToolError,OSError,ValueError) as error:self.status.set(str(error))
        self.button(dialog,'Preparar mejora de N en copia',create).pack(anchor='w',padx=16,pady=8)
        if session:
            tk.Label(dialog,text='Copia elegida: '+session['workspace'],wraplength=650,bg=PANEL,fg=SOFT).pack(padx=16,pady=8)
            def verify():
                dialog.destroy();self.launch(lambda cancel:manager.verify(session['id'],cancel),'improvement_verified')
            self.button(dialog,'Verificar y revisar cambios',verify).pack(anchor='w',padx=16,pady=(0,14))
    def review_improvement(self,result):
        dialog=tk.Toplevel(self.window);dialog.title('Mejora verificada de N');dialog.configure(bg=PANEL);dialog.geometry('850x650')
        tk.Label(dialog,text='Pruebas originales y de la copia aprobadas. Revisa el cambio antes de aplicarlo.',bg=PANEL,fg=ACCENT).pack(anchor='w',padx=14,pady=12)
        text=self.text(dialog);text.pack(fill='both',expand=True,padx=14,pady=8);text.insert('1.0',result['diff']);text.configure(state='disabled')
        def apply():
            dialog.destroy();manager=Improvement(self.project);self.launch(lambda cancel:manager.apply(result['id'],cancel),'improvement_applied')
        self.button(dialog,'Aplicar mejora verificada con respaldo',apply).pack(pady=12)
    def mode_description(self):
        if not isinstance(self.router,Connections):return 'Sin voz · IA de prueba'
        try:return 'IA LOCAL · CPU · 2 HILOS' if self.router.mode()=='local' else 'IA EN LÍNEA · GRATUITA'
        except Unavailable:return 'Selecciona IA en Ajustes'
    def settings(self):
        if self.busy:return self.status.set('Espera o detén el trabajo antes de cambiar la conexión.')
        dialog=tk.Toplevel(self.window);dialog.title('IA local o en línea');dialog.configure(bg=PANEL);dialog.minsize(610,360)
        tk.Label(dialog,text='ELIGE CÓMO TRABAJA N',bg=PANEL,fg=ACCENT,font=('DejaVu Sans Mono',13,'bold')).pack(anchor='w',padx=16,pady=(14,8))
        try:current=self.router.mode() if isinstance(self.router,Connections) else 'online'
        except Unavailable:current='online'
        mode=tk.StringVar(value='Local (Ollama)' if current=='local' else 'En línea (gratuita)')
        picker=ttk.Combobox(dialog,values=['En línea (gratuita)','Local (Ollama)'],textvariable=mode,state='readonly',width=32);picker.pack(anchor='w',padx=16,pady=6)
        online=tk.Frame(dialog,bg=PANEL);local=tk.Frame(dialog,bg=PANEL)
        tk.Label(online,text='Groq Free primero y OpenRouter de precio cero como respaldo.\nGroq debe seguir en Free sin facturación; N no puede comprobar tu plan por API.\nSi cambias a un plan de pago, desactívalo antes de usar N.\nLas claves se guardan solo en esta computadora.',bg=PANEL,fg=INK,justify='left').pack(anchor='w',pady=10)
        entries={}
        for label,name in [('Clave OpenRouter (opcional; puede usar la de L)','openrouter_api_key'),('Clave Groq (opcional)','groq_api_key')]:
            tk.Label(online,text=label,bg=PANEL,fg=SOFT).pack(anchor='w')
            entry=tk.Entry(online,show='•',width=62,bg=BG,fg=INK,insertbackground=INK);entry.pack(fill='x',pady=6);entries[name]=entry
        enabled=tk.BooleanVar(value=self.router.groq.enabled() if isinstance(self.router,Connections) else False)
        tk.Checkbutton(online,text='Mi cuenta de Groq está en Free sin facturación. Habilitar Groq.',variable=enabled,bg=PANEL,fg=INK,selectcolor=BG,activebackground=PANEL).pack(anchor='w',pady=8)
        tk.Label(local,text='Usa Ollama en esta computadora, sin enviar las solicitudes a los servicios en línea.\nSolo modelos ya instalados: N no descarga ni inicia Ollama.\nLa IA local consume RAM y CPU: dos hilos, sin GPU y una respuesta a la vez.\nEl modelo se libera tras 30 segundos sin solicitudes. Para tareas grandes\ny bajo consumo de esta máquina, conserva la opción en línea.',bg=PANEL,fg=INK,justify='left').pack(anchor='w',pady=10)
        auto='Automático: el instalado más pequeño'
        chosen=self.router.ollama.selected() if isinstance(self.router,Connections) else ''
        model=tk.StringVar(value=chosen or auto)
        local_picker=ttk.Combobox(local,values=[auto]+([chosen] if chosen else []),textvariable=model,state='readonly',width=48);local_picker.pack(anchor='w',pady=6)
        tk.Label(local,text='Capacidad local',bg=PANEL,fg=SOFT).pack(anchor='w',pady=(8,0))
        try:long_context=isinstance(self.router,Connections) and self.router.ollama.context_size()==8192
        except Unavailable:long_context=False
        capacity=tk.StringVar(value='Tareas largas (más RAM)' if long_context else 'Ligera (menos RAM)')
        ttk.Combobox(local,values=['Ligera (menos RAM)','Tareas largas (más RAM)'],textvariable=capacity,state='readonly',width=48).pack(anchor='w',pady=6)
        catalog_hint=tk.StringVar(value='Consulta los instalados para elegir otro. Consultar no carga el modelo.')
        tk.Label(local,textvariable=catalog_hint,bg=PANEL,fg=SOFT,wraplength=580,justify='left').pack(anchor='w',pady=6)
        catalog_button=self.button(local,'Ver modelos instalados',lambda:None);catalog_button.pack(anchor='w')
        def catalog():
            if not isinstance(self.router,Connections):return
            catalog_button.configure(state='disabled');catalog_hint.set('Consultando Ollama local…')
            def work():
                try:names=self.router.ollama.models(refresh=True);error=''
                except Unavailable as failure:names=[];error=str(failure)
                self.events.put(('local_catalog',(dialog,local_picker,catalog_hint,catalog_button,auto,names,error)))
            thread=threading.Thread(target=work,name='n-local-catalog',daemon=True);self.worker_threads.append(thread);thread.start()
        catalog_button.configure(command=catalog)
        web_enabled=tk.BooleanVar(value=self.router.web.enabled() if isinstance(self.router,Connections) else False)
        web_option=tk.Checkbutton(dialog,text='Permitir consultas web: envía consultas y URLs a sitios públicos.',variable=web_enabled,bg=PANEL,fg=INK,selectcolor=BG,activebackground=PANEL)
        web_option.pack(padx=16,pady=4)
        def switch(event=None):
            if event is not None:web_enabled.set(mode.get()!='Local (Ollama)')
            online.pack_forget();local.pack_forget()
            (local if mode.get()=='Local (Ollama)' else online).pack(fill='x',padx=16,before=save_button)
        def save():
            local_mode=mode.get()=='Local (Ollama)'
            values={} if local_mode else {name:entry.get().strip() for name,entry in entries.items()}
            if any(any(c.isspace() for c in value) for value in values.values()):return messagebox.showerror('Clave no válida','Las claves no deben contener espacios.',parent=dialog)
            folder=self.project/'config'
            if folder.is_symlink():return
            folder.mkdir(mode=0o700,exist_ok=True);folder.chmod(0o700)
            values['ai_mode']='local' if local_mode else 'online'
            values['web_enabled']='enabled' if web_enabled.get() else 'disabled'
            if local_mode:
                values['ollama_model']='' if model.get()==auto else model.get()
                values['ollama_context']='8192' if capacity.get().startswith('Tareas largas') else '4096'
            else:values['groq_free_enabled']='free-no-billing' if enabled.get() else 'disabled'
            # Validar todos los destinos antes de aplicar cambios; no borrar claves vacías.
            if any((folder/name).is_symlink() for name in values):return
            for name,value in values.items():
                if not value and name not in ('ollama_model',):continue
                path=folder/name;fd=os.open(path,os.O_CREAT|os.O_WRONLY|os.O_TRUNC|os.O_NOFOLLOW,0o600)
                with os.fdopen(fd,'w') as file:file.write(value+'\n')
                path.chmod(0o600)
            self.mode_label.set(self.mode_description());dialog.destroy();self.launch(lambda cancel:len(self.router.models(refresh=True)),'connection')
        save_button=self.button(dialog,'Guardar y comprobar conexión',save);save_button.pack(padx=16,pady=14)
        picker.bind('<<ComboboxSelected>>',switch);switch()
    def cancel_waiting(self):
        if self.job and cancel_wait(self.job):
            self.store.save(self.job);self.controls();self.refresh();self.status.set('Espera automática cancelada. Los cambios aplicados se conservan.');return True
        return False
    def autonomy_changed(self):
        if not self.autonomous.get():self.cancel_waiting()
        if self.job:self.job['autonomous']=bool(self.autonomous.get());self.store.save(self.job)
    def resume_saved_wait(self):
        if self.closed or self.busy or self.job or self.goal.get('1.0','end').strip():return
        for ident,_ in self.store.recent():
            job=self.store.load(ident)
            if not pending_wait(job):continue
            try:
                workspace=Workspace(job['workspace'],self.project)
                info=os.fstat(workspace.fd)
                if job.get('workspace_identity')!=[info.st_dev,info.st_ino]:workspace.close();continue
            except (ToolError,OSError,ValueError):continue
            self.workspace=workspace;self.job=recovered(job);self.autonomous.set(True);self.workers.set(str(max(1,min(2,job.get('workers',1)))))
            self.project_label.set('Proyecto en espera: '+str(workspace.root));self.goal.insert('1.0',job['goal']);self.goal_summary.set('Objetivo: '+' '.join(job['goal'].split())[:160]);self.goal_mode(False);self.refresh();self.controls();self.tabs.select(1)
            session=Improvement(self.project).find(workspace.root)
            if session:self.self_improvement_id=session['id']
            self.status.set('Trabajo autónomo recuperado en espera. Puedes cancelar la espera.');return
    def maybe_continue(self):
        if self.closed or self.busy or self.restart_required or not self.autonomous.get() or not pending_wait(self.job):return
        if self.goal.get('1.0','end').strip()!=self.job['goal']:return
        try:mode=self.router.mode() if isinstance(self.router,Connections) else self.job.get('ai_mode','online')
        except Unavailable:return
        if mode!=self.job.get('ai_mode'):
            hint='Cambiaste la IA. La espera conserva el modo original; pulsa Reanudar pendientes si quieres continuar con el modo nuevo.'
            if self.team_hint.get()!=hint:self.team_hint.set(hint)
            return
        if not due(self.job,self.workspace,mode):return
        # Consumir la espera antes de encolar, sin consultas ni otro temporizador periódico.
        self.job.pop('next_retry_at',None);self.job['status']='Pausado';self.job['deferred_resumes']=self.job.get('deferred_resumes',0)+1;self.store.save(self.job)
        self.status.set('La espera terminó; N retomará los pendientes con el mismo modo y proyecto.')
        self.foreground_queued=True;self.window.after_idle(self.run_team)
    def stop_work(self):
        if not self.busy and self.cancel_waiting():return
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
                if kind=='finished' and self.self_improvement_id and self.job['status']=='Completado' and self.job.get('autonomous') is True:self.auto_verify_improvement=True
                self.status.set('Revisa los encargos y pulsa Iniciar equipo.' if kind=='prepared' else 'Equipo: '+data['status'])
            elif kind=='auto_job':
                self.job=data;self.goal.configure(state='normal');self.goal.delete('1.0','end');self.goal.insert('1.0',data['goal']);self.goal_summary.set('Objetivo: '+data['goal'][:160]);self.tabs.select(1);self.refresh()
            elif kind=='background_progress':
                kind_bg,progress=data
                if kind_bg in ('route','status'):self.review_status.set('Automejora: '+str(progress).splitlines()[0][:150])
                elif kind_bg=='activity':self.review_status.set('Automejora: '+progress['state']+' · '+progress['detail'][:110])
            elif kind=='background_review':
                review=data.get('review') or {};description='Revisión automática: '+('Pausado' if data.get('error') else review.get('status','Pausado'))
                if review.get('finding'):description+='\nN detectó: '+review['finding']['problem']
                if data.get('error'):description+='\n'+data['error']
                if review.get('application'):
                    self.background_restart=True;description+='\nAplicada con respaldo; se activará cuando vuelvas a dejar N libre.'
                elif review.get('phase')=='apply':description+='\nPruebas aprobadas. La instalación esperará a que N esté libre.'
                self.write('Automejora de fondo',description);self.review_status.set(description.splitlines()[0])
            elif kind=='background_idle':
                self.background_review=False;self.installing_review=False;self.controls()
            elif kind=='self_review':
                if data.get('job'):
                    self.job=data['job']
                    if self.workspace:self.workspace.close()
                    self.workspace=Workspace(data['workspace'],self.project);self.project_label.set('Revisión autónoma: '+data['workspace']);self.refresh()
                description='Revisión autónoma: '+data['status']
                if data.get('finding'):description+='\nN detectó: '+data['finding']['problem']
                if data.get('application'):
                    self.restart_required=True;description+='\nAplicada con respaldo en '+data['application']['backup']+'. Cierra y vuelve a abrir N para activarla.'
                if data.get('reason'):description+='\n'+data['reason']
                if data['status'] not in ('Completado','Sin mejora'):description+='\nPuedes reanudarla desde Mejorar N.'
                self.write('Automejora',description);self.status.set('Automejora aplicada con respaldo. Cierra y vuelve a abrir N para activarla.' if data.get('application') else description.splitlines()[0]);self.controls()
            elif kind=='task':
                ident,status=data
                if self.table.exists(ident):self.table.set(ident,'status',status)
            elif kind=='updated':updated_job=data
            elif kind in ('route','status'):self.status.set(data)
            elif kind=='improvement_verified':self.review_improvement(data);self.status.set('Mejora verificada. Revisa el cambio antes de aplicarlo.')
            elif kind=='improvement_applied':self.restart_required=True;self.status.set('Mejora aplicada con respaldo en '+data['backup']+'. Cierra y vuelve a abrir N para activarla.');self.controls()
            elif kind=='connection':self.mode_label.set(self.mode_description());self.status.set(self.mode_description()+' · '+str(data)+' modelos disponibles.')
            elif kind=='local_catalog':
                dialog,picker,hint,button,auto,names,error=data
                if dialog.winfo_exists():
                    picker.configure(values=[auto]+names);hint.set(error or 'Instalados: '+', '.join(names));button.configure(state='normal')
            elif kind=='error':self.status.set(str(data).splitlines()[0][:230]+' · Detalles en Conversación.');self.write('Aviso',data)
            elif kind=='idle':
                self.last_activity=time.monotonic();self.busy=False
                self.controls();self.refresh()
                if self.auto_start_improvement:
                    self.auto_start_improvement=False
                    if not self.cancel.is_set() and self.job and self.job['status']=='Preparado':self.window.after_idle(self.run_team)
                elif self.auto_verify_improvement:
                    self.auto_verify_improvement=False
                    if not self.cancel.is_set() and self.self_improvement_id:
                        ident=self.self_improvement_id;self.window.after_idle(lambda ident=ident:self.launch(lambda token:Improvement(self.project).verify(ident,token),'improvement_verified'))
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
        self.maybe_continue()
        self.tick_background_review()
        self.schedule_poll(80 if self.busy or self.background_review else (2000 if self.window.winfo_viewable() else 4000))
    def close(self):
        if self.closed:return
        self.cancel.set();self.background_cancel.set()
        if self.busy or any(thread.is_alive() for thread in self.worker_threads) or self.background_thread and self.background_thread.is_alive():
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
